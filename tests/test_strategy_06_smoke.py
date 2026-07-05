from src.strategies.strategy_06_dynamic_rr import DynamicRRSignalGenerator
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_06_produces_trades_on_btcusd_15m():
    strategy = DynamicRRSignalGenerator()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
