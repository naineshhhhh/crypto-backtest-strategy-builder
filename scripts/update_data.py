import argparse
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data import delta_client, store

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("update_data")

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h", "4h", "1d"]
FUNDING_RESOLUTION = "1h"
YEARS_BACK = 3
CONSECUTIVE_EMPTY_LIMIT = 3
GAPS_LOG = Path("data/raw/_gaps.log")


def backfill_series(api_symbol, resolution):
    now_ts = int(time.time())
    floor_ts = now_ts - YEARS_BACK * 365 * 86400
    window = delta_client.RESOLUTION_SECONDS[resolution] * delta_client.MAX_CANDLES_PER_REQUEST

    cursor_end = now_ts
    total_rows = 0
    consecutive_empty = 0

    while cursor_end > floor_ts:
        cursor_start = max(cursor_end - window, floor_ts)
        rows = delta_client.fetch_candles(api_symbol, resolution, cursor_start, cursor_end)
        time.sleep(delta_client.REQUEST_PAUSE_SECONDS)
        if not rows:
            consecutive_empty += 1
            cursor_end = cursor_start
            if consecutive_empty >= CONSECUTIVE_EMPTY_LIMIT:
                log.info("%s/%s: %d consecutive empty windows, stopping backward walk", api_symbol, resolution, consecutive_empty)
                break
            continue
        consecutive_empty = 0
        added = store.write_candles(rows, api_symbol, resolution)
        total_rows += added
        log.info("%s/%s: fetched %d rows (window %s -> %s), %d new", api_symbol, resolution, len(rows), cursor_start, cursor_end, added)
        cursor_end = cursor_start

    log.info("%s/%s: backfill complete, %d new rows written", api_symbol, resolution, total_rows)
    return total_rows


def update_series(api_symbol, resolution):
    now_ts = int(time.time())
    last_ts = store.last_timestamp(api_symbol, resolution)
    if last_ts is None:
        log.info("%s/%s: no existing data, falling back to full backfill", api_symbol, resolution)
        return backfill_series(api_symbol, resolution)

    step = delta_client.RESOLUTION_SECONDS[resolution]
    start = last_ts + step
    if start >= now_ts:
        log.info("%s/%s: already up to date (last=%d)", api_symbol, resolution, last_ts)
        return 0

    rows = delta_client.fetch_candles_paginated(api_symbol, resolution, start, now_ts)
    added = store.write_candles(rows, api_symbol, resolution)
    log.info("%s/%s: incremental update fetched %d rows, %d new", api_symbol, resolution, len(rows), added)
    return added


def log_gaps(api_symbol, resolution):
    df = store.read_candles(api_symbol, resolution)
    gaps = store.detect_gaps(df, resolution)
    if not gaps:
        return 0
    GAPS_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(GAPS_LOG, "a") as f:
        run_time = datetime.now(timezone.utc).isoformat()
        for gap in gaps:
            f.write(f"{run_time}\t{api_symbol}\t{resolution}\tafter={gap['after']}\tbefore={gap['before']}\tmissing={gap['missing_candles']}\n")
    log.warning("%s/%s: %d gap(s) detected, logged to %s", api_symbol, resolution, len(gaps), GAPS_LOG)
    return len(gaps)


def coverage_row(api_symbol, resolution):
    df = store.read_candles(api_symbol, resolution)
    if df.empty:
        return {"symbol": api_symbol, "timeframe": resolution, "first": None, "last": None, "rows": 0, "gaps": 0}
    gaps = store.detect_gaps(df, resolution)
    first = datetime.fromtimestamp(int(df["time"].min()), tz=timezone.utc).date().isoformat()
    last = datetime.fromtimestamp(int(df["time"].max()), tz=timezone.utc).date().isoformat()
    return {"symbol": api_symbol, "timeframe": resolution, "first": first, "last": last, "rows": len(df), "gaps": len(gaps)}


def all_series(symbols=None, timeframes=None):
    # symbols/timeframes are optional filters over the user-facing symbol and
    # timeframe. A matched (symbol, timeframe) pair pulls in BOTH price types
    # (last + mark); funding (1h) is included only when the timeframe filter
    # admits 1h. None => no filter (default: every symbol x timeframe).
    symbols = symbols or SYMBOLS
    timeframes = timeframes or TIMEFRAMES
    series = []
    for symbol in symbols:
        for tf in timeframes:
            series.append((symbol, tf))
            series.append((delta_client.mark_symbol(symbol), tf))
        if FUNDING_RESOLUTION in timeframes:
            series.append((delta_client.funding_symbol(symbol), FUNDING_RESOLUTION))
    return series


def print_coverage_report(symbols=None, timeframes=None):
    rows = [coverage_row(sym, tf) for sym, tf in all_series(symbols, timeframes)]
    header = f"{'symbol':<16}{'timeframe':<10}{'first':<12}{'last':<12}{'rows':>10}{'gaps':>8}"
    print(header)
    print("-" * len(header))
    for r in rows:
        print(f"{r['symbol']:<16}{r['timeframe']:<10}{str(r['first']):<12}{str(r['last']):<12}{r['rows']:>10}{r['gaps']:>8}")


def run(mode, symbols=None, timeframes=None):
    fn = backfill_series if mode == "backfill" else update_series
    for api_symbol, resolution in all_series(symbols, timeframes):
        fn(api_symbol, resolution)
        log_gaps(api_symbol, resolution)
    print_coverage_report(symbols, timeframes)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--backfill", action="store_true")
    group.add_argument("--update", action="store_true")
    parser.add_argument("--symbol", nargs="+", choices=SYMBOLS, metavar="SYMBOL",
                        help="restrict to these symbol(s); default all")
    parser.add_argument("--timeframe", nargs="+", choices=TIMEFRAMES, metavar="TF",
                        help="restrict to these timeframe(s); default all")
    args = parser.parse_args()
    run("backfill" if args.backfill else "update", symbols=args.symbol, timeframes=args.timeframe)


if __name__ == "__main__":
    main()
