from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config


def run_smoke_test(strategy, symbol="BTCUSD", timeframe="15m"):
    bars = load_candles(symbol, timeframe, price_type="mark")
    assert len(bars) > 0, f"no mark-price data loaded for {symbol}/{timeframe}"

    sessions_config = load_sessions_config()
    events = load_events_config()

    engine = BacktestEngine(
        strategy=strategy,
        bars=bars,
        symbol=symbol,
        timeframe=timeframe,
        sessions_config=sessions_config,
        events=events,
    )
    trades = engine.run()
    return trades
