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

OUTPUT_COLUMNS = [
    "strategy", "symbol", "timeframe", "is_oos",
    "entry_timestamp", "exit_timestamp",
    "direction", "entry_price", "exit_price",
    "pnl_gross", "pnl_net_fees", "pnl_net_all",
    "exit_type", "session",
]


def rename_trades(trades_df):
    out = trades_df.copy()
    out["is_oos"] = out["is_oos_flag"].map({False: "IS", True: "OOS"})
    out = out.rename(columns={
        "entry_ts": "entry_timestamp",
        "exit_ts": "exit_timestamp",
        "entry_px": "entry_price",
        "exit_px": "exit_price",
    })
    return out[OUTPUT_COLUMNS]


def run_fresh(strat_name, factory, sessions_config, events):
    all_trades = []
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
                sizing_mode="fixed_scaled", max_concurrent_positions=1,
            )
            trades = engine.run()
            all_trades.extend(trades)
            print(f"{strat_name:32s} {symbol:8s} {timeframe:4s} trades={len(trades):5d} "
                  f"{time.time() - t0:.2f}s")
    return pd.DataFrame(all_trades)


def main():
    sessions_config = load_sessions_config()
    events = load_events_config()

    frames = []
    for strat_name, factory in STRATEGY_FACTORIES.items():
        if strat_name in ALREADY_CORRECTED:
            df = pd.read_parquet(ALREADY_CORRECTED[strat_name])
            print(f"{strat_name:32s} reused existing fixed_scaled parquet, trades={len(df)}")
        else:
            df = run_fresh(strat_name, factory, sessions_config, events)
        frames.append(rename_trades(df))

    combined = pd.concat(frames, ignore_index=True)
    out_path = REPORTS_DIR / "all_strategies_trade_history.csv"
    combined.to_csv(out_path, index=False)
    print(f"\nSaved: {out_path} ({len(combined)} rows)")
    print(combined.groupby("strategy").size())


if __name__ == "__main__":
    main()
