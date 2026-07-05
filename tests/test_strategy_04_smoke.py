from src.strategies.strategy_04_smc_luxalgo import SmartMoneyConceptsSwing
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_04_produces_trades_on_btcusd_15m():
    strategy = SmartMoneyConceptsSwing()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
