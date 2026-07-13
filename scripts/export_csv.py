"""Export raw OHLCV candles to CSV for pattern discovery.

Loads via src.data.loader (UTC DatetimeIndex, mark price by default) and writes
one CSV per (symbol, timeframe) to data/csv_exports/. Raw OHLC only -- no
indicators, no fee/slippage columns (this is for pattern discovery, not backtesting).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data import loader
from src.data.delta_client import RESOLUTION_SECONDS

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m"]
# "last" = actual traded price (carries real volume, needed for pattern discovery).
# "mark" is the loader default but its candles have NO volume, so it's unsuitable here.
PRICE_TYPE = "last"
COLUMNS = ["open", "high", "low", "close", "volume"]
OUT_DIR = Path("data/csv_exports")


def count_gaps(index, timeframe):
    step = RESOLUTION_SECONDS[timeframe]
    deltas = index.to_series().diff().dt.total_seconds().dropna()
    over = deltas[deltas > step]
    n_gaps = int(len(over))
    missing = int(((over // step) - 1).sum())
    return n_gaps, missing


def export_series(symbol, timeframe):
    df = loader.load_candles(symbol, timeframe, price_type=PRICE_TYPE)
    if df.empty:
        raise SystemExit(f"{symbol}/{timeframe}: no data loaded")

    out = df[COLUMNS].copy()
    out.index.name = "timestamp"  # UTC DatetimeIndex from the loader
    out = out.reset_index()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{symbol}_{timeframe}.csv"
    out.to_csv(path, index=False)

    n_gaps, missing = count_gaps(df.index, timeframe)
    return path, out, n_gaps, missing


def main():
    print(f"{'file':<28}{'rows':>10}  {'first (UTC)':<21}  {'last (UTC)':<21}{'gaps':>6}{'missing':>9}")
    print("-" * 101)
    for symbol in SYMBOLS:
        for timeframe in TIMEFRAMES:
            path, out, n_gaps, missing = export_series(symbol, timeframe)
            first = out["timestamp"].iloc[0]
            last = out["timestamp"].iloc[-1]
            print(f"{path.name:<28}{len(out):>10}  {str(first):<21}  {str(last):<21}{n_gaps:>6}{missing:>9}")
    print(f"\nWrote {len(SYMBOLS) * len(TIMEFRAMES)} files to {OUT_DIR}/ (price_type={PRICE_TYPE})")


if __name__ == "__main__":
    main()
