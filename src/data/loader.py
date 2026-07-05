import pandas as pd

from src.data import store
from src.data.delta_client import funding_symbol, mark_symbol

OHLC_DTYPES = {"open": "float64", "high": "float64", "low": "float64", "close": "float64", "volume": "float64"}


def _to_utc_index(df):
    df = df.copy()
    df.index = pd.to_datetime(df["time"], unit="s", utc=True)
    df.index.name = "timestamp"
    df = df.drop(columns="time")
    return df


def load_candles(symbol, timeframe, start=None, end=None, price_type="mark", raw_dir=store.RAW_DIR, join_funding=False):
    if price_type not in ("mark", "last"):
        raise ValueError("price_type must be 'mark' or 'last'")

    api_symbol = mark_symbol(symbol) if price_type == "mark" else symbol
    raw = store.read_candles(api_symbol, timeframe, raw_dir=raw_dir, start=start, end=end)
    if raw.empty:
        empty = pd.DataFrame(columns=list(OHLC_DTYPES.keys()))
        empty.index = pd.DatetimeIndex([], tz="UTC", name="timestamp")
        return empty.astype(OHLC_DTYPES)

    df = _to_utc_index(raw)
    for col, dtype in OHLC_DTYPES.items():
        df[col] = df[col].astype(dtype)

    assert df.index.is_monotonic_increasing, f"{symbol}/{timeframe} index not sorted"
    assert not df.index.duplicated().any(), f"{symbol}/{timeframe} has duplicate timestamps"

    if join_funding:
        funding_raw = store.read_candles(funding_symbol(symbol), "1h", raw_dir=raw_dir, start=start, end=end)
        if not funding_raw.empty:
            funding_df = _to_utc_index(funding_raw)[["close"]].rename(columns={"close": "funding_rate"})
            df = df.join(funding_df.reindex(df.index, method="ffill"))
        else:
            df["funding_rate"] = pd.NA

    return df
