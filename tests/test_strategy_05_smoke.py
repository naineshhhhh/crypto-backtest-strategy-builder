from src.strategies.strategy_05_supertrend import Supertrend
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_05_produces_trades_on_btcusd_15m():
    strategy = Supertrend()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
