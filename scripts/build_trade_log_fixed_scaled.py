import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from src.strategies.strategy_04_smc_luxalgo import SmartMoneyConceptsSwing
from src.strategies.strategy_06_dynamic_rr import DynamicRRSignalGenerator

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h", "4h", "1d"]
OUT_DIR = Path("reports")

STRATEGY_FACTORIES = {
    "dynamic_rr_btc15m": DynamicRRSignalGenerator,
    "smart_money_concepts_luxalgo": SmartMoneyConceptsSwing,
}


def run():
    sessions_config = load_sessions_config()
    events = load_events_config()

    for strat_name, factory in STRATEGY_FACTORIES.items():
        all_trades = []
        for symbol in SYMBOLS:
            for timeframe in TIMEFRAMES:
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
                print(f"{strat_name:32s} {symbol:8s} {timeframe:4s} trades={len(trades)}")

        df = pd.DataFrame(all_trades)
        out_path = OUT_DIR / f"trades_{strat_name}_fixed_scaled.parquet"
        df.to_parquet(out_path, index=False)
        print(f"Wrote {len(df)} rows to {out_path}")


if __name__ == "__main__":
    run()
