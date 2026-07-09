import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

MIN_SAMPLE = 30

CASES = [
    ("dynamic_rr_btc15m", "Sydney,Tokyo"),
    ("smart_money_concepts_luxalgo", "London,NewYork"),
]


def metrics(df):
    n = len(df)
    if n == 0:
        return {"count": 0, "expectancy_net": None, "win_rate": None,
                "profit_factor": None, "max_dd": None, "avg_duration_hours": None}
    net = df["pnl_net_all"].to_numpy()
    wins = net[net > 0]
    losses = net[net < 0]
    profit_factor = (float(wins.sum() / abs(losses.sum())) if len(losses) > 0 and losses.sum() != 0
                      else float("inf"))
    equity = 1000.0 + np.cumsum(net)
    running_max = np.maximum.accumulate(equity)
    max_dd = float((equity - running_max).min())
    duration = (df["exit_ts"] - df["entry_ts"]).dt.total_seconds() / 3600.0
    return {
        "count": n,
        "expectancy_net": round(float(net.mean()), 2),
        "win_rate": round(float(len(wins) / n * 100), 1),
        "profit_factor": round(profit_factor, 2) if profit_factor != float("inf") else float("inf"),
        "max_dd": round(max_dd, 1),
        "avg_duration_hours": round(float(duration.mean()), 1),
    }


def run():
    for strategy, session in CASES:
        before = pd.read_parquet(f"reports/trades_{strategy}_before_cap.parquet")
        after = pd.read_parquet(f"reports/trades_{strategy}_capped.parquet")

        print(f"\n=== {strategy} | session={session} ===")
        for label, df in [("BEFORE", before), ("AFTER", after)]:
            sliced = df[df["session"] == session]
            is_df = sliced[~sliced["is_oos_flag"]]
            oos_df = sliced[sliced["is_oos_flag"]]
            print(label, "IS", metrics(is_df))
            print(label, "OOS", metrics(oos_df))

        print("total trades before (all sessions):", len(before), "after:", len(after))


if __name__ == "__main__":
    run()
