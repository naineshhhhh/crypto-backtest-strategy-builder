import numpy as np
import pandas as pd
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
INITIAL_CAPITAL = 1000.0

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


def split_metrics(trades, drawdown, mask):
    sliced = trades[mask]
    dd_sliced = drawdown[mask]
    n = len(sliced)
    net = sliced["pnl_net_all"].to_numpy()
    pct_return = (sliced["pnl_net_all"] / sliced["equity_at_entry"] * 100).to_numpy()
    wins = net[net > 0]
    losses = net[net < 0]
    win_rate = float((net > 0).sum() / n * 100) if n else None
    profit_factor = (float(wins.sum() / abs(losses.sum())) if len(losses) > 0 and losses.sum() != 0
                      else float("inf") if len(wins) > 0 else None)
    return {
        "trades": n,
        "total_net_pnl": float(net.sum()) if n else None,
        "avg_profit_per_trade": float(net.mean()) if n else None,
        "avg_pct_return_per_trade": float(pct_return.mean()) if n else None,
        "win_rate_pct": win_rate,
        "profit_factor": profit_factor,
        "max_drawdown": float(dd_sliced.min()) if n else None,
        "max_single_win": float(net.max()) if n else None,
        "max_single_loss": float(net.min()) if n else None,
    }


def build_rows(strategy, session):
    trades = load_session_trades(strategy, session)
    drawdown = continuous_drawdown_per_trade(trades)
    is_mask = ~trades["is_oos_flag"].to_numpy()
    oos_mask = trades["is_oos_flag"].to_numpy()

    is_metrics = split_metrics(trades, drawdown, is_mask)
    oos_metrics = split_metrics(trades, drawdown, oos_mask)

    rows = []
    for metric in is_metrics:
        rows.append({
            "strategy": strategy,
            "metric": metric,
            "IS": is_metrics[metric],
            "OOS": oos_metrics[metric],
        })
    return rows


def print_table(rows, strategy):
    print(f"\n{strategy}")
    print("-" * len(strategy))
    header = f"{'Metric':<26} {'IS':>14} {'OOS':>14}"
    print(header)
    print("-" * len(header))
    for r in rows:
        is_v = r["IS"]
        oos_v = r["OOS"]
        is_s = f"{is_v:.2f}" if isinstance(is_v, float) else str(is_v)
        oos_s = f"{oos_v:.2f}" if isinstance(oos_v, float) else str(oos_v)
        print(f"{r['metric']:<26} {is_s:>14} {oos_s:>14}")


def main():
    all_rows = []
    for strategy, session in STRATEGIES:
        rows = build_rows(strategy, session)
        all_rows.extend(rows)
        print_table(rows, strategy)

    out = pd.DataFrame(all_rows)

    def fmt(row, col):
        v = row[col]
        if row["metric"] == "trades":
            return str(int(v))
        return round(v, 4) if isinstance(v, float) else v

    for col in ["IS", "OOS"]:
        out[col] = out.apply(lambda row, c=col: fmt(row, c), axis=1)

    out_path = REPORTS_DIR / "is_oos_summary.csv"
    out.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
