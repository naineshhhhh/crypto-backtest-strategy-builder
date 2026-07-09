import numpy as np
import pandas as pd
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
INITIAL_CAPITAL = 1000.0
MIN_SAMPLE = 30

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h"]

STRATEGIES = [
    ("dynamic_rr_btc15m", "Sydney,Tokyo"),
    ("smart_money_concepts_luxalgo", "London,NewYork"),
]


def load_session_trades(strategy, session):
    df = pd.read_parquet(REPORTS_DIR / f"trades_{strategy}_fixed_scaled.parquet")
    sub = df[df["session"] == session].copy()
    return sub.sort_values("entry_ts").reset_index(drop=True)


def continuous_drawdown_per_trade(trades):
    equity = INITIAL_CAPITAL + trades["pnl_net_all"].cumsum().to_numpy()
    running_max = np.maximum.accumulate(equity)
    return equity - running_max


def split_metrics(sliced):
    n = len(sliced)
    if n == 0:
        return None
    net = sliced["pnl_net_all"].to_numpy()
    pct_return = (sliced["pnl_net_all"] / sliced["equity_at_entry"] * 100).to_numpy()
    dd = sliced["_drawdown"].to_numpy()
    wins = net[net > 0]
    losses = net[net < 0]
    profit_factor = (float(wins.sum() / abs(losses.sum())) if len(losses) > 0 and losses.sum() != 0
                      else float("inf") if len(wins) > 0 else None)
    return {
        "trades": n,
        "total_net_pnl": round(float(net.sum()), 2),
        "avg_profit_per_trade": round(float(net.mean()), 2),
        "avg_pct_return_per_trade": round(float(pct_return.mean()), 4),
        "win_rate_pct": round(float((net > 0).sum() / n * 100), 2),
        "profit_factor": round(profit_factor, 4) if profit_factor not in (None, float("inf")) else profit_factor,
        "max_drawdown": round(float(dd.min()), 2),
        "insufficient_sample": n < MIN_SAMPLE,
    }


def build_strategy_combos(strategy, session):
    trades = load_session_trades(strategy, session)
    rows = []
    for symbol in SYMBOLS:
        for timeframe in TIMEFRAMES:
            combo_trades = trades[(trades["symbol"] == symbol) & (trades["timeframe"] == timeframe)].copy()
            combo_trades = combo_trades.sort_values("entry_ts").reset_index(drop=True)
            if combo_trades.empty:
                continue
            combo_trades["_drawdown"] = continuous_drawdown_per_trade(combo_trades)

            is_slice = combo_trades[~combo_trades["is_oos_flag"]]
            oos_slice = combo_trades[combo_trades["is_oos_flag"]]

            is_m = split_metrics(is_slice)
            oos_m = split_metrics(oos_slice)

            combo = f"{symbol}_{timeframe}"
            if is_m is not None:
                rows.append({"strategy": strategy, "combo": combo, "is_oos": "IS", **is_m})
            if oos_m is not None:
                rows.append({"strategy": strategy, "combo": combo, "is_oos": "OOS", **oos_m})
    return rows


def rank_combos(rows):
    df = pd.DataFrame(rows)
    oos = df[df["is_oos"] == "OOS"][["combo", "avg_pct_return_per_trade"]].rename(
        columns={"avg_pct_return_per_trade": "_oos_pct_return"})
    df = df.merge(oos, on="combo", how="left")
    df["_oos_pct_return"] = df["_oos_pct_return"].fillna(-np.inf)
    df = df.sort_values(["_oos_pct_return", "combo", "is_oos"], ascending=[False, True, True])
    df["oos_pct_return_rank"] = df["combo"].map(
        {c: i + 1 for i, c in enumerate(df.drop_duplicates("combo")["combo"])}
    )
    return df.drop(columns=["_oos_pct_return"])


def print_table(df, strategy):
    print(f"\n{strategy}")
    print("-" * len(strategy))
    header = (f"{'Rank':>4} {'Combo':<12} {'IS/OOS':<6} {'Trades':>7} {'Net P&L $':>11} "
              f"{'Avg/Trd $':>10} {'Avg %ret':>9} {'Win %':>7} {'PF':>7} {'MaxDD $':>10} {'Flag':>20}")
    print(header)
    print("-" * len(header))
    for _, r in df.iterrows():
        flag = "INSUFFICIENT_SAMPLE" if r["insufficient_sample"] else ""
        pf = "inf" if r["profit_factor"] == float("inf") else f"{r['profit_factor']:.2f}"
        print(f"{r['oos_pct_return_rank']:>4d} {r['combo']:<12} {r['is_oos']:<6} {r['trades']:>7d} "
              f"{r['total_net_pnl']:>11.2f} {r['avg_profit_per_trade']:>10.2f} "
              f"{r['avg_pct_return_per_trade']:>9.4f} {r['win_rate_pct']:>6.2f}% {pf:>7} "
              f"{r['max_drawdown']:>10.2f} {flag:>20}")


def main():
    all_rows = []
    for strategy, session in STRATEGIES:
        rows = build_strategy_combos(strategy, session)
        ranked = rank_combos(rows)
        print_table(ranked, strategy)
        all_rows.append(ranked)

    combined = pd.concat(all_rows, ignore_index=True)
    out_cols = [
        "strategy", "oos_pct_return_rank", "combo", "is_oos", "trades", "total_net_pnl",
        "avg_profit_per_trade", "avg_pct_return_per_trade", "win_rate_pct",
        "profit_factor", "max_drawdown", "insufficient_sample",
    ]
    combined = combined[out_cols]
    out_path = REPORTS_DIR / "combo_breakdown.csv"
    combined.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
