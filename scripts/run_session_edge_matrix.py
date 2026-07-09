import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from src.strategies.strategy_session_edge import SessionEdgeStrategy

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h"]
MIN_SAMPLE = 30
INITIAL_CAPITAL = 1000.0
EQUITY_DIR = Path("reports/equity_curves_session_edge")
RESULTS_PATH = Path("reports/matrix_session_edge_results.json")


def compute_metrics(trades):
    n = len(trades)
    if n == 0:
        return {"count": 0, "expectancy_net": None, "expectancy_gross": None,
                "return_pct_net": 0.0, "win_rate": None, "profit_factor": None,
                "max_dd": 0.0, "insufficient": True}
    net = np.array([t["pnl_net_all"] for t in trades])
    gross = np.array([t["pnl_gross"] for t in trades])
    wins = net[net > 0]
    losses = net[net < 0]
    profit_factor = (float(wins.sum() / abs(losses.sum())) if len(losses) > 0 and losses.sum() != 0
                      else float("inf"))
    equity = INITIAL_CAPITAL + np.cumsum(net)
    running_max = np.maximum.accumulate(equity)
    drawdown = equity - running_max
    return {
        "count": n,
        "expectancy_net": float(net.mean()),
        "expectancy_gross": float(gross.mean()),
        "return_pct_net": float(net.sum() / INITIAL_CAPITAL * 100),
        "win_rate": float(len(wins) / n * 100),
        "profit_factor": profit_factor,
        "max_dd": float(drawdown.min()),
        "insufficient": n < MIN_SAMPLE,
    }


def exit_type_breakdown(trades):
    n = len(trades)
    if n == 0:
        return {}
    counts = {}
    for t in trades:
        counts[t["exit_type"]] = counts.get(t["exit_type"], 0) + 1
    return {k: round(v / n * 100, 1) for k, v in counts.items()}


def classify(is_metrics, oos_metrics):
    if is_metrics["insufficient"]:
        return "IS_INSUFFICIENT_SAMPLE"
    if is_metrics["expectancy_net"] is None or is_metrics["expectancy_net"] <= 0:
        return "NOT_PROFITABLE_IS"
    if oos_metrics["insufficient"]:
        return "OOS_INSUFFICIENT_SAMPLE"
    if oos_metrics["expectancy_net"] is not None and oos_metrics["expectancy_net"] <= 0:
        return "OVERFIT"
    return "CONSISTENT"


def make_equity_curve(trades, prefix):
    if not trades:
        return
    net = [t["pnl_net_all"] for t in trades]
    equity = INITIAL_CAPITAL + np.cumsum(net)
    ts = [t["exit_ts"] for t in trades]
    is_oos = [t["is_oos_flag"] for t in trades]
    split_idx = next((i for i, f in enumerate(is_oos) if f), len(ts))

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(ts, equity, color="tab:blue")
    if split_idx < len(ts):
        ax.axvline(ts[split_idx], color="gray", linestyle="--", linewidth=1)
    ax.set_title(prefix.name)
    ax.set_ylabel("Equity ($)")
    fig.tight_layout()
    fig.savefig(str(prefix) + ".png", dpi=100)
    plt.close(fig)

    fig2 = go.Figure(data=go.Scatter(x=ts, y=list(equity), mode="lines"))
    fig2.update_layout(title=prefix.name, yaxis_title="Equity ($)")
    fig2.write_html(str(prefix) + ".html", include_plotlyjs="cdn")


def run():
    sessions_config = load_sessions_config()
    events = load_events_config()
    EQUITY_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    for symbol in SYMBOLS:
        for timeframe in TIMEFRAMES:
            t0 = time.time()
            bars = load_candles(symbol, timeframe, price_type="mark")
            if bars.empty:
                continue
            strategy = SessionEdgeStrategy()
            engine = BacktestEngine(
                strategy=strategy, bars=bars, symbol=symbol, timeframe=timeframe,
                sessions_config=sessions_config, events=events,
            )
            trades = engine.run()

            is_trades = [t for t in trades if not t["is_oos_flag"]]
            oos_trades = [t for t in trades if t["is_oos_flag"]]
            is_metrics = compute_metrics(is_trades)
            oos_metrics = compute_metrics(oos_trades)
            label = classify(is_metrics, oos_metrics)

            result = {
                "strategy": "session_edge", "symbol": symbol, "timeframe": timeframe,
                "total_trades": len(trades), "is": is_metrics, "oos": oos_metrics,
                "exit_breakdown": exit_type_breakdown(trades), "label": label,
                "elapsed_s": round(time.time() - t0, 2),
            }
            results.append(result)
            print(f"{symbol:8s} {timeframe:4s} trades={len(trades):5d} IS={is_metrics['count']:4d} "
                  f"OOS={oos_metrics['count']:4d} label={label:26s} {result['elapsed_s']:.2f}s")

            prefix = EQUITY_DIR / f"session_edge_{symbol}_{timeframe}"
            make_equity_curve(trades, prefix)

    RESULTS_PATH.write_text(json.dumps(results, indent=2))
    print(f"\nWrote {len(results)} results to {RESULTS_PATH}")


if __name__ == "__main__":
    run()
