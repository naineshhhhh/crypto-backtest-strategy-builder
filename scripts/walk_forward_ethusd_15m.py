import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

MIN_SAMPLE = 30
TRAIN_MONTHS = 6
TEST_MONTHS = 2

STRATEGY = "dynamic_rr_btc15m"
SYMBOL = "ETHUSD"
TIMEFRAME = "15m"


def load_combo():
    df = pd.read_parquet(f"reports/trades_{STRATEGY}_fixed_scaled.parquet")
    sub = df[(df["symbol"] == SYMBOL) & (df["timeframe"] == TIMEFRAME)].copy()
    sub = sub.sort_values("entry_ts").reset_index(drop=True)
    sub["risk_dollar"] = sub["qty"] * (sub["entry_px"] - sub["stop"]).abs()
    sub = sub[sub["risk_dollar"] > 0].copy()
    sub["r_multiple"] = sub["pnl_net_all"] / sub["risk_dollar"]
    return sub


def build_windows(data_start, data_end):
    train_end = data_start + pd.DateOffset(months=TRAIN_MONTHS)
    windows = []
    cursor = train_end
    while cursor < data_end:
        window_end = min(cursor + pd.DateOffset(months=TEST_MONTHS), data_end)
        windows.append((cursor, window_end))
        cursor = cursor + pd.DateOffset(months=TEST_MONTHS)
    return windows


def r_metrics(sliced):
    n = len(sliced)
    if n == 0:
        return {"n": 0, "win_rate": None, "avg_win_r": None, "avg_loss_r": None,
                "realized_rr": None, "expectancy_r": None, "total_pnl": None,
                "insufficient": True}
    wins = sliced[sliced["pnl_net_all"] > 0]
    losses = sliced[sliced["pnl_net_all"] <= 0]
    win_rate = len(wins) / n * 100
    avg_win_r = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    avg_loss_r = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = avg_win_r / abs(avg_loss_r) if avg_loss_r != 0 else float("inf")
    expectancy_r = float(sliced["r_multiple"].mean())
    return {"n": n, "win_rate": win_rate, "avg_win_r": avg_win_r,
            "avg_loss_r": avg_loss_r, "realized_rr": rr,
            "expectancy_r": expectancy_r, "total_pnl": float(sliced["pnl_net_all"].sum()),
            "insufficient": n < MIN_SAMPLE}


def window_slice(trades, start, end, is_last):
    if is_last:
        return trades[(trades["entry_ts"] >= start) & (trades["entry_ts"] <= end)]
    return trades[(trades["entry_ts"] >= start) & (trades["entry_ts"] < end)]


def fnum(v, fmt):
    return format(v, fmt) if v is not None else "NA"


def write_csv(csv_rows, windows, trades):
    n_windows = len(csv_rows)
    n_sufficient = sum(1 for r in csv_rows if r["sufficient_sample"])
    n_positive = sum(1 for r in csv_rows if r["expectancy_r"] is not None and r["expectancy_r"] > 0)
    n_positive_sufficient = sum(1 for r in csv_rows
                                if r["sufficient_sample"] and r["expectancy_r"] is not None
                                and r["expectancy_r"] > 0)
    contribs = [r["_sum_r"] for r in csv_rows]
    total_sum_r = sum(contribs)
    total_n = sum(r["n"] for r in csv_rows)
    aggregate_expectancy_r = (total_sum_r / total_n) if total_n else 0.0
    tail_window_share = (max(contribs) / total_sum_r) if total_sum_r != 0 else None

    fields = ["row_type", "window_start", "window_end", "n", "win_rate_pct",
              "realized_rr", "expectancy_r", "sufficient_sample",
              "n_windows", "n_positive", "n_positive_sufficient", "n_sufficient",
              "aggregate_expectancy_r", "tail_window_share"]
    out_path = Path("reports/walk_forward_ethusd_15m.csv")
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in csv_rows:
            w.writerow({"row_type": "window", "window_start": r["window_start"],
                        "window_end": r["window_end"], "n": r["n"],
                        "win_rate_pct": r["win_rate_pct"], "realized_rr": r["realized_rr"],
                        "expectancy_r": r["expectancy_r"],
                        "sufficient_sample": r["sufficient_sample"]})
        w.writerow({"row_type": "summary",
                    "window_start": windows[0][0].date().isoformat() if windows else "",
                    "window_end": windows[-1][1].date().isoformat() if windows else "",
                    "n": total_n,
                    "aggregate_expectancy_r": round(aggregate_expectancy_r, 4),
                    "n_windows": n_windows, "n_positive": n_positive,
                    "n_positive_sufficient": n_positive_sufficient,
                    "n_sufficient": n_sufficient,
                    "tail_window_share": (round(tail_window_share, 4)
                                          if tail_window_share is not None else None)})
    print(f"wrote {out_path}  (n_windows={n_windows}, n_sufficient={n_sufficient}, "
          f"n_positive_sufficient={n_positive_sufficient}, "
          f"tail_window_share={tail_window_share:.1%})")


def main():
    trades = load_combo()
    data_start = trades["entry_ts"].min()
    data_end = trades["entry_ts"].max()
    windows = build_windows(data_start, data_end)

    print(f"=== {STRATEGY} | {SYMBOL} {TIMEFRAME} | all sessions (not pooled with other combos) ===")
    print(f"data span: {data_start} -> {data_end}")
    print(f"total trades in combo: {len(trades)}  "
          f"(6mo burn-in train, rolling {TEST_MONTHS}mo test windows)")
    print(f"{'window (test)':<26} {'n':>5} {'win%':>7} {'avgWinR':>8} {'avgLossR':>9} "
          f"{'R:R':>7} {'expR':>8} {'pnl$':>10}  flag")

    agg_rows = []
    csv_rows = []
    for idx, (start, end) in enumerate(windows):
        is_last = idx == len(windows) - 1
        sl = window_slice(trades, start, end, is_last)
        m = r_metrics(sl)
        agg_rows.append(sl)
        sum_r = float(sl["r_multiple"].sum()) if m["n"] else 0.0
        csv_rows.append({
            "window_start": start.date().isoformat(),
            "window_end": end.date().isoformat(),
            "n": m["n"],
            "win_rate_pct": round(m["win_rate"], 2) if m["win_rate"] is not None else None,
            "realized_rr": ("inf" if m["realized_rr"] == float("inf")
                            else (round(m["realized_rr"], 4) if m["realized_rr"] is not None else None)),
            "expectancy_r": round(m["expectancy_r"], 4) if m["expectancy_r"] is not None else None,
            "sufficient_sample": (not m["insufficient"]),
            "_sum_r": sum_r,
        })
        flag = "INSUFFICIENT_SAMPLE" if m["insufficient"] else (
            "POS" if (m["expectancy_r"] is not None and m["expectancy_r"] > 0) else "NEG")
        rr = m["realized_rr"]
        rr_s = "inf" if rr == float("inf") else fnum(rr, ".2f")
        print(f"{str(start.date())+' -> '+str(end.date()):<26} {m['n']:>5} "
              f"{fnum(m['win_rate'], '.1f'):>7} {fnum(m['avg_win_r'], '.3f'):>8} "
              f"{fnum(m['avg_loss_r'], '.3f'):>9} {rr_s:>7} "
              f"{fnum(m['expectancy_r'], '.4f'):>8} {fnum(m['total_pnl'], '.2f'):>10}  {flag}")

    write_csv(csv_rows, windows, trades)
    print("-" * 92)
    full = r_metrics(trades)
    rr = full["realized_rr"]
    rr_s = "inf" if rr == float("inf") else f"{rr:.2f}"
    print(f"{'AGGREGATE (all windows)':<26} {full['n']:>5} {full['win_rate']:>7.1f} "
          f"{full['avg_win_r']:>8.3f} {full['avg_loss_r']:>9.3f} {rr_s:>7} "
          f"{full['expectancy_r']:>8.4f} {full['total_pnl']:>10.2f}")

    tested = pd.concat(agg_rows) if agg_rows else trades.iloc[0:0]
    tw = r_metrics(tested)
    valid = [1 for w_idx, (s, e) in enumerate(windows)
             if not r_metrics(window_slice(trades, s, e, w_idx == len(windows) - 1))["insufficient"]]
    pos = [1 for w_idx, (s, e) in enumerate(windows)
           if (lambda mm: mm["n"] >= MIN_SAMPLE and mm["expectancy_r"] is not None and mm["expectancy_r"] > 0)(
               r_metrics(window_slice(trades, s, e, w_idx == len(windows) - 1)))]
    print(f"windows: {len(windows)} total, {len(valid)} with n>={MIN_SAMPLE}, "
          f"{len(pos)} of those with positive expectancy(R)")
    rr_t = tw["realized_rr"]
    rr_ts = "inf" if rr_t == float("inf") else f"{rr_t:.2f}"
    print(f"pooled TEST windows only (excl 6mo burn-in): n={tw['n']}  win%={tw['win_rate']:.1f}  "
          f"R:R={rr_ts}  expR={tw['expectancy_r']:.4f}")


if __name__ == "__main__":
    main()
