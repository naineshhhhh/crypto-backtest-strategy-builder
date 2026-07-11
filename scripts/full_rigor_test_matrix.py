import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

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

REPORTS_DIR = Path("reports")
SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h", "4h", "1d"]
MIN_SAMPLE = 30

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

ALREADY_CORRECTED = {
    "dynamic_rr_btc15m": REPORTS_DIR / "trades_dynamic_rr_btc15m_fixed_scaled.parquet",
    "smart_money_concepts_luxalgo": REPORTS_DIR / "trades_smart_money_concepts_luxalgo_fixed_scaled.parquet",
}


def add_r_multiple(df):
    df = df.copy()
    df["risk_dollar"] = df["qty"] * (df["entry_px"] - df["stop"]).abs()
    before = len(df)
    df = df[df["risk_dollar"] > 0].copy()
    dropped = before - len(df)
    df["r_multiple"] = df["pnl_net_all"] / df["risk_dollar"]
    return df, dropped


def get_strategy_trades(strat_name, factory, sessions_config, events):
    if strat_name in ALREADY_CORRECTED:
        df = pd.read_parquet(ALREADY_CORRECTED[strat_name])
        print(f"{strat_name:32s} reused parquet trades={len(df)}", flush=True)
        return df
    frames = []
    for symbol in SYMBOLS:
        for timeframe in TIMEFRAMES:
            t0 = time.time()
            bars = load_candles(symbol, timeframe, price_type="mark")
            if bars.empty:
                continue
            engine = BacktestEngine(
                strategy=factory(), bars=bars, symbol=symbol, timeframe=timeframe,
                sessions_config=sessions_config, events=events,
                sizing_mode="fixed_scaled", max_concurrent_positions=1,
            )
            trades = engine.run()
            frames.append(pd.DataFrame(trades))
            print(f"{strat_name:32s} {symbol:8s} {timeframe:4s} trades={len(trades):5d} "
                  f"{time.time() - t0:.2f}s", flush=True)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def rigor(sub):
    n = len(sub)
    wins = sub[sub["pnl_net_all"] > 0]
    losses = sub[sub["pnl_net_all"] <= 0]
    win_rate = len(wins) / n * 100 if n else 0.0
    avg_win_r = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    avg_loss_r = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = avg_win_r / abs(avg_loss_r) if avg_loss_r != 0 else float("inf")
    breakeven_wr = 1 / (1 + rr) * 100 if rr != float("inf") else 0.0
    expectancy_r = float(sub["r_multiple"].mean()) if n else 0.0
    return {
        "n": n,
        "win_rate_pct": round(win_rate, 2),
        "avg_win_r": round(avg_win_r, 4),
        "avg_loss_r": round(avg_loss_r, 4),
        "realized_rr": (float("inf") if rr == float("inf") else round(rr, 4)),
        "breakeven_wr_pct": round(breakeven_wr, 2),
        "expectancy_r": round(expectancy_r, 4),
        "insufficient_sample": n < MIN_SAMPLE,
    }


def main():
    sessions_config = load_sessions_config()
    events = load_events_config()

    out_rows = []
    for strat_name, factory in STRATEGY_FACTORIES.items():
        raw = get_strategy_trades(strat_name, factory, sessions_config, events)
        if raw.empty:
            continue
        rdf, dropped = add_r_multiple(raw)
        if dropped:
            print(f"  {strat_name}: dropped {dropped} trades with risk_dollar<=0", flush=True)
        for symbol in SYMBOLS:
            for timeframe in TIMEFRAMES:
                combo = rdf[(rdf["symbol"] == symbol) & (rdf["timeframe"] == timeframe)]
                if len(combo) == 0:
                    continue
                for sample, mask in [
                    ("ALL", pd.Series(True, index=combo.index)),
                    ("IS", ~combo["is_oos_flag"]),
                    ("OOS", combo["is_oos_flag"]),
                ]:
                    sub = combo[mask]
                    if len(sub) == 0:
                        continue
                    m = rigor(sub)
                    out_rows.append({
                        "strategy": strat_name, "symbol": symbol, "timeframe": timeframe,
                        "sample": sample, **m,
                    })

    out = pd.DataFrame(out_rows, columns=[
        "strategy", "symbol", "timeframe", "sample", "n", "win_rate_pct",
        "avg_win_r", "avg_loss_r", "realized_rr", "breakeven_wr_pct",
        "expectancy_r", "insufficient_sample",
    ])
    out_path = REPORTS_DIR / "full_rigor_test_matrix.csv"
    out.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path} ({len(out)} rows)", flush=True)
    print(out[out["sample"] == "ALL"].groupby("strategy").size(), flush=True)


if __name__ == "__main__":
    main()
