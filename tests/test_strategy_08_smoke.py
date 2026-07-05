from src.strategies.strategy_08_williams_vixfix import WilliamsVixFix
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_08_produces_trades_on_btcusd_15m():
    strategy = WilliamsVixFix()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
