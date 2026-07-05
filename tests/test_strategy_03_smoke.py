from src.strategies.strategy_03_megalodon import MegalodonFibOscillator
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_03_produces_trades_on_btcusd_15m():
    strategy = MegalodonFibOscillator()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
