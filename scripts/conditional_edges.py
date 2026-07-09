import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

MIN_SAMPLE = 30
STRATEGIES = ["dynamic_rr_btc15m", "smart_money_concepts_luxalgo"]


def load(strategy):
    df = pd.read_parquet(f"reports/trades_{strategy}.parquet")
    df["month_of_year"] = pd.to_datetime(df["entry_ts"]).dt.month_name()
    return df


def slice_metrics(df):
    n = len(df)
    if n == 0:
        return {"count": 0, "win_rate": None, "expectancy_net": None, "insufficient": True}
    wins = (df["pnl_net_all"] > 0).sum()
    return {
        "count": int(n),
        "win_rate": round(float(wins / n * 100), 1),
        "expectancy_net": round(float(df["pnl_net_all"].mean()), 2),
        "insufficient": n < MIN_SAMPLE,
    }


def cut_table(df, column):
    rows = []
    is_df = df[~df["is_oos_flag"]]
    oos_df = df[df["is_oos_flag"]]
    for value in sorted(df[column].dropna().unique(), key=str):
        is_slice = is_df[is_df[column] == value]
        oos_slice = oos_df[oos_df[column] == value]
        rows.append({
            "value": str(value),
            "is": slice_metrics(is_slice),
            "oos": slice_metrics(oos_slice),
        })
    return rows


def pairwise(df, col_a, val_a, col_b, val_b, split_col=None, split_val=None):
    d = df
    if split_col is not None:
        d = d[d[split_col] == split_val]
    a = d[d[col_a] == val_a]
    b = d[d[col_b] == val_b]
    both = d[(d[col_a] == val_a) & (d[col_b] == val_b)]
    return {
        "A": f"{col_a}={val_a}", "B": f"{col_b}={val_b}",
        "P(win|A)": slice_metrics(a), "P(win|B)": slice_metrics(b), "P(win|A&B)": slice_metrics(both),
    }


def run():
    output = {}
    for strategy in STRATEGIES:
        df = load(strategy)
        is_df = df[~df["is_oos_flag"]]
        oos_df = df[df["is_oos_flag"]]

        baseline = {"is": slice_metrics(is_df), "oos": slice_metrics(oos_df)}
        cuts = {
            "session": cut_table(df, "session"),
            "weekday": cut_table(df, "weekday"),
            "month_of_year": cut_table(df, "month_of_year"),
            "month_start_flag": cut_table(df, "month_start_flag"),
            "month_end_flag": cut_table(df, "month_end_flag"),
            "event_day_flag": cut_table(df, "event_day_flag"),
        }
        output[strategy] = {"baseline": baseline, "cuts": cuts, "total_rows": len(df)}

    Path("reports/conditional_edges_raw.json").write_text(json.dumps(output, indent=2, default=str))
    print("Wrote reports/conditional_edges_raw.json")

    for strategy in STRATEGIES:
        print(f"\n=== {strategy} ===")
        print("baseline", output[strategy]["baseline"])
        for cut_name, rows in output[strategy]["cuts"].items():
            print(f"-- {cut_name} --")
            for r in rows:
                print(f"  {r['value']:20s} IS={r['is']} OOS={r['oos']}")


if __name__ == "__main__":
    run()
