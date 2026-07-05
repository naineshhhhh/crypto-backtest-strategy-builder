from src.strategies.strategy_07_squeeze_momentum import SqueezeMomentumLazyBear
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_07_produces_trades_on_btcusd_15m():
    strategy = SqueezeMomentumLazyBear()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
