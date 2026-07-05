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
from src.strategies.strategy_01_btc_bot import BtcBotRafaelZioni
from src.strategies.strategy_02_macd_custom import MacdCustomChrisMoody
from src.strategies.strategy_03_megalodon import MegalodonFibOscillator
from src.strategies.strategy_04_smc_luxalgo import SmartMoneyConceptsSwing
from src.strategies.strategy_05_supertrend import Supertrend
from src.strategies.strategy_06_dynamic_rr import DynamicRRSignalGenerator
from src.strategies.strategy_07_squeeze_momentum import SqueezeMomentumLazyBear
from src.strategies.strategy_08_williams_vixfix import WilliamsVixFix

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h", "4h", "1d"]
MIN_SAMPLE = 30
INITIAL_CAPITAL = 1000.0
EQUITY_DIR = Path("reports/equity_curves")
RESULTS_PATH = Path("reports/matrix_T1_results.json")

STRATEGY_FACTORIES = {
    "btc_bot_rafaelzioni": BtcBotRafaelZioni,
    "macd_custom_chrismoody": MacdCustomChrisMoody,
    "megalodon": MegalodonFibOscillator,
    "smart_money_concepts_luxalgo": SmartMoneyConceptsSwing,
    "supertrend": Supertrend,
    "dynamic_rr_btc15m": DynamicRRSignalGenerator,
    "squeeze_momentum_lazybear": SqueezeMomentumLazyBear,
    "williams_vix_fix": WilliamsVixFix,
}


def compute_metrics(trades):
    n = len(trades)
    if n == 0:
        return {
            "count": 0, "expectancy_net": None, "expectancy_gross": None,
            "return_pct_net": 0.0, "win_rate": None, "profit_factor": None,
            "max_dd": 0.0, "insufficient": True,
        }
    net = np.array([t["pnl_net_all"] for t in trades])
    gross = np.array([t["pnl_gross"] for t in trades])
    expectancy_net = float(net.mean())
    expectancy_gross = float(gross.mean())
    total_net = float(net.sum())
    return_pct_net = total_net / INITIAL_CAPITAL * 100
    wins = net[net > 0]
    losses = net[net < 0]
    win_rate = float(len(wins) / n * 100)
    if len(losses) > 0 and losses.sum() != 0:
        profit_factor = float(wins.sum() / abs(losses.sum())) if len(wins) > 0 else 0.0
    else:
        profit_factor = float("inf")
    equity = INITIAL_CAPITAL + np.cumsum(net)
    running_max = np.maximum.accumulate(equity)
    drawdown = equity - running_max
    max_dd = float(drawdown.min())
    return {
        "count": n, "expectancy_net": expectancy_net, "expectancy_gross": expectancy_gross,
        "return_pct_net": return_pct_net, "win_rate": win_rate, "profit_factor": profit_factor,
        "max_dd": max_dd, "insufficient": n < MIN_SAMPLE,
    }


def exit_type_breakdown(trades):
    n = len(trades)
    if n == 0:
        return {}
    counts = {}
    for t in trades:
        counts[t["exit_type"]] = counts.get(t["exit_type"], 0) + 1
    return {k: round(v / n * 100, 1) for k, v in counts.items()}


def classify_overfit(is_metrics, oos_metrics):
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

    results = []
    EQUITY_DIR.mkdir(parents=True, exist_ok=True)

    for strat_name, factory in STRATEGY_FACTORIES.items():
        for symbol in SYMBOLS:
            for timeframe in TIMEFRAMES:
                t0 = time.time()
                bars = load_candles(symbol, timeframe, price_type="mark")
                if bars.empty:
                    continue

                strategy = factory()
                engine = BacktestEngine(
                    strategy=strategy, bars=bars, symbol=symbol, timeframe=timeframe,
                    sessions_config=sessions_config, events=events,
                )
                trades = engine.run()

                is_trades = [t for t in trades if not t["is_oos_flag"]]
                oos_trades = [t for t in trades if t["is_oos_flag"]]

                is_metrics = compute_metrics(is_trades)
                oos_metrics = compute_metrics(oos_trades)
                overfit_label = classify_overfit(is_metrics, oos_metrics)

                result = {
                    "strategy": strat_name, "symbol": symbol, "timeframe": timeframe,
                    "total_trades": len(trades),
                    "is": is_metrics, "oos": oos_metrics,
                    "exit_breakdown": exit_type_breakdown(trades),
                    "label": overfit_label,
                    "elapsed_s": round(time.time() - t0, 2),
                }
                results.append(result)
                print(f"{strat_name:32s} {symbol:8s} {timeframe:4s} trades={len(trades):5d} "
                      f"IS={is_metrics['count']:4d} OOS={oos_metrics['count']:4d} "
                      f"label={overfit_label:26s} {result['elapsed_s']:.2f}s")

                prefix = EQUITY_DIR / f"{strat_name}_{symbol}_{timeframe}"
                make_equity_curve(trades, prefix)

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nWrote {len(results)} results to {RESULTS_PATH}")


if __name__ == "__main__":
    run()
