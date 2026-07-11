import pandas as pd
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
MIN_SAMPLE = 30


def build():
    df = pd.read_csv(REPORTS_DIR / "all_strategies_trade_history.csv")
    df["outcome"] = df["pnl_net_all"].apply(lambda v: "win" if v > 0 else "loss")

    rows = []
    for (strategy, exit_type), grp in df.groupby(["strategy", "exit_type"], sort=False):
        n = len(grp)
        wins = grp[grp["outcome"] == "win"]
        losses = grp[grp["outcome"] == "loss"]
        win_pct = len(wins) / n * 100
        avg_win_pnl = wins["pnl_net_all"].mean() if len(wins) else 0.0
        avg_loss_pnl = losses["pnl_net_all"].mean() if len(losses) else 0.0
        net_pnl = grp["pnl_net_all"].sum()
        rows.append({
            "strategy": strategy,
            "exit_type": exit_type,
            "trade_count": n,
            "win_pct": round(win_pct, 2),
            "avg_pnl_on_wins": round(avg_win_pnl, 2),
            "avg_pnl_on_losses": round(avg_loss_pnl, 2),
            "net_pnl_contribution": round(net_pnl, 2),
            "insufficient_sample": n < MIN_SAMPLE,
        })

    out = pd.DataFrame(rows)
    strategy_totals = df.groupby("strategy")["pnl_net_all"].sum().to_dict()
    out["pct_of_strategy_total_pnl"] = out.apply(
        lambda r: round(r["net_pnl_contribution"] / strategy_totals[r["strategy"]] * 100, 1)
        if strategy_totals[r["strategy"]] != 0 else None,
        axis=1,
    )
    out = out.sort_values(["strategy", "trade_count"], ascending=[True, False]).reset_index(drop=True)
    return out


def print_table(out):
    header = (f"{'Strategy':<28} {'ExitType':<14} {'N':>7} {'Win%':>7} {'AvgWin$':>9} "
              f"{'AvgLoss$':>9} {'NetPnL$':>10} {'%ofTotal':>9} {'Flag':>20}")
    print(header)
    print("-" * len(header))
    for _, r in out.iterrows():
        flag = "INSUFFICIENT_SAMPLE" if r["insufficient_sample"] else ""
        pct = f"{r['pct_of_strategy_total_pnl']:.1f}%" if r["pct_of_strategy_total_pnl"] is not None else "NA"
        print(f"{r['strategy']:<28} {r['exit_type']:<14} {r['trade_count']:>7d} "
              f"{r['win_pct']:>6.2f}% {r['avg_pnl_on_wins']:>9.2f} {r['avg_pnl_on_losses']:>9.2f} "
              f"{r['net_pnl_contribution']:>10.2f} {pct:>9} {flag:>20}")


def main():
    out = build()
    print_table(out)
    out_path = REPORTS_DIR / "exit_type_outcome_matrix.csv"
    out.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path} ({len(out)} rows)")


if __name__ == "__main__":
    main()
