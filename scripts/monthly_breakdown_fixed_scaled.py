import pandas as pd
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
INITIAL_CAPITAL = 1000.0

STRATEGIES = [
    ("dynamic_rr_btc15m", "Sydney,Tokyo"),
    ("smart_money_concepts_luxalgo", "London,NewYork"),
]


def build_monthly(strategy: str, session: str) -> pd.DataFrame:
    df = pd.read_parquet(REPORTS_DIR / f"trades_{strategy}_fixed_scaled.parquet")
    sub = df[df["session"] == session].copy()
    sub = sub.sort_values("entry_ts")

    grouped = sub.groupby(["month", "is_oos_flag"], sort=False).agg(
        trade_count=("pnl_net_all", "size"),
        total_net_profit=("pnl_net_all", "sum"),
        wins=("pnl_net_all", lambda s: (s > 0).sum()),
    ).reset_index()

    grouped = grouped.sort_values(["month", "is_oos_flag"]).reset_index(drop=True)

    grouped["is_oos"] = grouped["is_oos_flag"].map({False: "IS", True: "OOS"})
    grouped["avg_profit_per_trade"] = grouped["total_net_profit"] / grouped["trade_count"]
    grouped["win_rate_pct"] = grouped["wins"] / grouped["trade_count"] * 100
    grouped["cumulative_net_profit"] = grouped["total_net_profit"].cumsum()
    grouped["capital_at_month_end"] = INITIAL_CAPITAL + grouped["cumulative_net_profit"]
    grouped["strategy"] = strategy

    out = grouped[[
        "strategy", "month", "is_oos", "trade_count", "total_net_profit",
        "avg_profit_per_trade", "win_rate_pct", "cumulative_net_profit",
        "capital_at_month_end",
    ]].rename(columns={"month": "year_month"})

    round_cols = [
        "total_net_profit", "avg_profit_per_trade", "win_rate_pct",
        "cumulative_net_profit", "capital_at_month_end",
    ]
    out[round_cols] = out[round_cols].round(2)

    return out


def print_table(df: pd.DataFrame, strategy: str) -> None:
    print(f"\n{strategy}")
    print("-" * len(strategy))
    header = (f"{'Month':<9} {'IS/OOS':<6} {'Trades':>7} {'Net P&L $':>12} "
              f"{'Avg/Trade $':>12} {'Win %':>7} {'Cum P&L $':>13} {'Capital $':>13}")
    print(header)
    print("-" * len(header))
    for _, r in df.iterrows():
        print(
            f"{r['year_month']:<9} {r['is_oos']:<6} {r['trade_count']:>7d} "
            f"{r['total_net_profit']:>12.2f} {r['avg_profit_per_trade']:>12.2f} "
            f"{r['win_rate_pct']:>6.1f}% {r['cumulative_net_profit']:>13.2f} "
            f"{r['capital_at_month_end']:>13.2f}"
        )


def main() -> None:
    all_frames = []
    for strategy, session in STRATEGIES:
        monthly = build_monthly(strategy, session)
        all_frames.append(monthly)
        print_table(monthly, strategy)

    combined = pd.concat(all_frames, ignore_index=True)
    out_path = REPORTS_DIR / "monthly_breakdown_fixed_scaled.csv"
    combined.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
