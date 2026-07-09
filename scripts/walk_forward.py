import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

MIN_SAMPLE = 30
TRAIN_MONTHS = 6
TEST_MONTHS = 2

CASES = [
    ("dynamic_rr_btc15m", "Sydney,Tokyo"),
    ("smart_money_concepts_luxalgo", "London,NewYork"),
]


def load_session_trades(strategy, session):
    df = pd.read_parquet(f"reports/trades_{strategy}_fixed_scaled.parquet")
    sub = df[df["session"] == session].copy()
    return sub.sort_values("entry_ts").reset_index(drop=True)


def build_windows(data_start, data_end):
    train_end = data_start + pd.DateOffset(months=TRAIN_MONTHS)
    windows = []
    cursor = train_end
    while cursor < data_end:
        window_end = min(cursor + pd.DateOffset(months=TEST_MONTHS), data_end)
        windows.append((cursor, window_end))
        cursor = cursor + pd.DateOffset(months=TEST_MONTHS)
    return windows


def window_metrics(trades, start, end, is_last):
    if is_last:
        sliced = trades[(trades["entry_ts"] >= start) & (trades["entry_ts"] <= end)]
    else:
        sliced = trades[(trades["entry_ts"] >= start) & (trades["entry_ts"] < end)]
    n = len(sliced)
    if n == 0:
        return {
            "start": start, "end": end, "n": 0, "expectancy": None,
            "total_pnl": None, "win_rate": None, "net_positive": None,
            "insufficient": True,
        }
    net = sliced["pnl_net_all"].to_numpy()
    expectancy = float(net.mean())
    total_pnl = float(net.sum())
    win_rate = float((net > 0).sum() / n * 100)
    return {
        "start": start, "end": end, "n": n, "expectancy": expectancy,
        "total_pnl": total_pnl, "win_rate": win_rate,
        "net_positive": total_pnl > 0, "insufficient": n < MIN_SAMPLE,
    }


def run_strategy(strategy, session):
    trades = load_session_trades(strategy, session)
    data_start = trades["entry_ts"].min()
    data_end = trades["entry_ts"].max()
    windows = build_windows(data_start, data_end)

    rows = []
    for idx, (start, end) in enumerate(windows):
        is_last = idx == len(windows) - 1
        m = window_metrics(trades, start, end, is_last)
        rows.append(m)
    return data_start, data_end, rows


def main():
    for strategy, session in CASES:
        data_start, data_end, rows = run_strategy(strategy, session)
        print(f"\n=== {strategy} | session={session} ===")
        print(f"data span: {data_start} -> {data_end}")
        for r in rows:
            label = "INSUFFICIENT_SAMPLE" if r["insufficient"] else ("POS" if r["net_positive"] else "NEG")
            exp = f"{r['expectancy']:.2f}" if r["expectancy"] is not None else "NA"
            pnl = f"{r['total_pnl']:.2f}" if r["total_pnl"] is not None else "NA"
            wr = f"{r['win_rate']:.1f}" if r["win_rate"] is not None else "NA"
            print(f"{r['start'].date()} -> {r['end'].date()}  n={r['n']:4d}  exp={exp:>10s}  "
                  f"pnl={pnl:>10s}  win%={wr:>6s}  {label}")


if __name__ == "__main__":
    main()
