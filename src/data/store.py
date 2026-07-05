from pathlib import Path

import pandas as pd

from src.data.delta_client import RESOLUTION_SECONDS, safe_dirname

RAW_DIR = Path("data/raw")


def _partition_dir(symbol, timeframe, raw_dir=RAW_DIR):
    return Path(raw_dir) / safe_dirname(symbol) / timeframe


def _month_key(unix_time):
    ts = pd.Timestamp(unix_time, unit="s", tz="UTC")
    return f"{ts.year:04d}-{ts.month:02d}"


def rows_to_frame(rows):
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "volume"])
    df = df.drop_duplicates(subset="time", keep="last").sort_values("time").reset_index(drop=True)
    return df


def write_candles(rows, symbol, timeframe, raw_dir=RAW_DIR):
    if not rows:
        return 0
    df = rows_to_frame(rows)
    df["_month"] = df["time"].apply(_month_key)
    part_dir = _partition_dir(symbol, timeframe, raw_dir)
    part_dir.mkdir(parents=True, exist_ok=True)

    rows_added = 0
    for month, month_df in df.groupby("_month"):
        month_df = month_df.drop(columns="_month")
        file_path = part_dir / f"{month}.parquet"
        if file_path.exists():
            existing = pd.read_parquet(file_path)
            before = len(existing)
            combined = pd.concat([existing, month_df], ignore_index=True)
            combined = combined.drop_duplicates(subset="time", keep="last").sort_values("time").reset_index(drop=True)
            rows_added += len(combined) - before
            combined.to_parquet(file_path, index=False)
        else:
            month_df.to_parquet(file_path, index=False)
            rows_added += len(month_df)
    return rows_added


def read_candles(symbol, timeframe, raw_dir=RAW_DIR, start=None, end=None):
    part_dir = _partition_dir(symbol, timeframe, raw_dir)
    if not part_dir.exists():
        return pd.DataFrame(columns=["time", "open", "high", "low", "close", "volume"])
    files = sorted(part_dir.glob("*.parquet"))
    if not files:
        return pd.DataFrame(columns=["time", "open", "high", "low", "close", "volume"])
    frames = [pd.read_parquet(f) for f in files]
    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates(subset="time", keep="last").sort_values("time").reset_index(drop=True)
    if start is not None:
        df = df[df["time"] >= start]
    if end is not None:
        df = df[df["time"] <= end]
    return df.reset_index(drop=True)


def last_timestamp(symbol, timeframe, raw_dir=RAW_DIR):
    df = read_candles(symbol, timeframe, raw_dir=raw_dir)
    if df.empty:
        return None
    return int(df["time"].max())


def detect_gaps(df, resolution):
    step = RESOLUTION_SECONDS[resolution]
    gaps = []
    if len(df) < 2:
        return gaps
    times = df["time"].to_numpy()
    for prev, cur in zip(times[:-1], times[1:]):
        diff = cur - prev
        if diff > step:
            missing = diff // step - 1
            gaps.append({"after": int(prev), "before": int(cur), "missing_candles": int(missing)})
    return gaps
