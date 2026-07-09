import pandas as pd
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
PROJECT_MIN_SAMPLE = 30
THIN_MONTH_THRESHOLD = 10

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h"]

STRATEGIES = [
    ("dynamic_rr_btc15m", "Sydney,Tokyo"),
    ("smart_money_concepts_luxalgo", "London,NewYork"),
]

PRIORITY_COMBOS = {
    ("dynamic_rr_btc15m", "BTCUSD", "5m"),
    ("smart_money_concepts_luxalgo", "BTCUSD", "15m"),
}


def load_session_trades(strategy, session):
    df = pd.read_parquet(REPORTS_DIR / f"trades_{strategy}_fixed_scaled.parquet")
    sub = df[df["session"] == session].copy()
    return sub.sort_values("entry_ts").reset_index(drop=True)


def build_combo_monthly(strategy, session_trades, symbol, timeframe):
    combo_trades = session_trades[
        (session_trades["symbol"] == symbol) & (session_trades["timeframe"] == timeframe)
    ].copy()
    if combo_trades.empty:
        return None
    combo_trades = combo_trades.sort_values("entry_ts")

    grouped = combo_trades.groupby(["month", "is_oos_flag"], sort=False).agg(
        trades=("pnl_net_all", "size"),
        total_net_profit=("pnl_net_all", "sum"),
        wins=("pnl_net_all", lambda s: (s > 0).sum()),
        avg_pct_return_per_trade=("pnl_net_all", lambda s: (
            s / combo_trades.loc[s.index, "equity_at_entry"] * 100
        ).mean()),
    ).reset_index()

    grouped = grouped.sort_values(["month", "is_oos_flag"]).reset_index(drop=True)

    grouped["is_oos"] = grouped["is_oos_flag"].map({False: "IS", True: "OOS"})
    grouped["avg_profit_per_trade"] = grouped["total_net_profit"] / grouped["trades"]
    grouped["win_rate_pct"] = grouped["wins"] / grouped["trades"] * 100
    grouped["cumulative_net_profit"] = grouped["total_net_profit"].cumsum()
    grouped["thin_month_flag"] = grouped["trades"] < THIN_MONTH_THRESHOLD
    grouped["below_project_min_sample"] = grouped["trades"] < PROJECT_MIN_SAMPLE
    grouped["strategy"] = strategy
    grouped["combo"] = f"{symbol}_{timeframe}"

    out = grouped[[
        "strategy", "combo", "month", "is_oos", "trades", "total_net_profit",
        "avg_profit_per_trade", "avg_pct_return_per_trade", "win_rate_pct",
        "cumulative_net_profit", "thin_month_flag", "below_project_min_sample",
    ]].rename(columns={"month": "year_month"})

    round_cols = [
        "total_net_profit", "avg_profit_per_trade", "avg_pct_return_per_trade",
        "win_rate_pct", "cumulative_net_profit",
    ]
    out[round_cols] = out[round_cols].round(4)
    return out


def print_table(df, strategy, combo):
    title = f"{strategy} | {combo}"
    print(f"\n{title}")
    print("-" * len(title))
    header = (f"{'Month':<9} {'IS/OOS':<6} {'Trades':>7} {'Net P&L $':>11} {'Avg/Trd $':>10} "
              f"{'Avg %ret':>9} {'Win %':>7} {'Cum P&L $':>11} {'Flag':>12}")
    print(header)
    print("-" * len(header))
    for _, r in df.iterrows():
        flag = "THIN_MONTH" if r["thin_month_flag"] else ""
        print(f"{r['year_month']:<9} {r['is_oos']:<6} {r['trades']:>7d} "
              f"{r['total_net_profit']:>11.2f} {r['avg_profit_per_trade']:>10.2f} "
              f"{r['avg_pct_return_per_trade']:>9.4f} {r['win_rate_pct']:>6.2f}% "
              f"{r['cumulative_net_profit']:>11.2f} {flag:>12}")


def main():
    all_frames = []
    for strategy, session in STRATEGIES:
        session_trades = load_session_trades(strategy, session)
        for symbol in SYMBOLS:
            for timeframe in TIMEFRAMES:
                monthly = build_combo_monthly(strategy, session_trades, symbol, timeframe)
                if monthly is None:
                    continue
                all_frames.append(monthly)
                if (strategy, symbol, timeframe) in PRIORITY_COMBOS:
                    print_table(monthly, strategy, f"{symbol}_{timeframe}")

    combined = pd.concat(all_frames, ignore_index=True)
    out_path = REPORTS_DIR / "combo_monthly_breakdown.csv"
    combined.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path} ({len(combined)} rows)")


if __name__ == "__main__":
    main()
