import pandas as pd
from pathlib import Path

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"
SESSION = "Sydney,Tokyo"
STRATEGY = "dynamic_rr_btc15m"
TOY_CAPITAL = 100.0
TOY_RISK = 5.0

TARGET_COMBOS = [
    ("ETHUSD", "15m"),
    ("SOLUSD", "1h"),
    ("ETHUSD", "1h"),
]


def load_combo(symbol, timeframe):
    df = pd.read_parquet(REPORTS_DIR / f"trades_{STRATEGY}_fixed_scaled.parquet")
    sub = df[(df["session"] == SESSION) & (df["symbol"] == symbol) & (df["timeframe"] == timeframe)].copy()
    sub = sub.sort_values("entry_ts").reset_index(drop=True)
    sub["risk_dollar"] = sub["qty"] * (sub["entry_px"] - sub["stop"]).abs()
    sub["r_multiple"] = sub["pnl_net_all"] / sub["risk_dollar"]
    return sub


def rigor_metrics(trades):
    n = len(trades)
    wins = trades[trades["pnl_net_all"] > 0]
    losses = trades[trades["pnl_net_all"] <= 0]
    win_rate = len(wins) / n * 100
    avg_win_r = wins["r_multiple"].mean() if len(wins) else 0.0
    avg_loss_r = losses["r_multiple"].mean() if len(losses) else 0.0
    rr = avg_win_r / abs(avg_loss_r) if avg_loss_r != 0 else float("inf")
    breakeven_wr = 1 / (1 + rr) * 100
    expectancy_r = trades["r_multiple"].mean()

    balance = TOY_CAPITAL
    for r in trades["r_multiple"]:
        balance += TOY_RISK * r
    net_result = balance - TOY_CAPITAL

    return {
        "n": n,
        "win_rate_pct": round(win_rate, 2),
        "avg_win_r": round(avg_win_r, 3),
        "avg_loss_r": round(avg_loss_r, 3),
        "realized_rr": round(rr, 3),
        "breakeven_wr_pct": round(breakeven_wr, 2),
        "expectancy_r": round(expectancy_r, 4),
        "toy_final_balance": round(balance, 2),
        "toy_net_result": round(net_result, 2),
    }


def print_row(label, m):
    print(f"{label:<18} n={m['n']:>4d}  win%={m['win_rate_pct']:>6.2f}  "
          f"avgWinR={m['avg_win_r']:>7.3f}  avgLossR={m['avg_loss_r']:>7.3f}  "
          f"RR={m['realized_rr']:>6.3f}  breakevenWR%={m['breakeven_wr_pct']:>6.2f}  "
          f"expR={m['expectancy_r']:>7.4f}  toyBalance$={m['toy_final_balance']:>8.2f}  "
          f"toyNet$={m['toy_net_result']:>8.2f}")


def main():
    for symbol, timeframe in TARGET_COMBOS:
        trades = load_combo(symbol, timeframe)
        print(f"\n=== {STRATEGY} | {symbol}_{timeframe} ===")
        combined = rigor_metrics(trades)
        print_row("ALL", combined)
        for label, mask in [("IS", ~trades["is_oos_flag"]), ("OOS", trades["is_oos_flag"])]:
            sliced = trades[mask]
            if len(sliced) == 0:
                continue
            m = rigor_metrics(sliced)
            print_row(label, m)


if __name__ == "__main__":
    main()
