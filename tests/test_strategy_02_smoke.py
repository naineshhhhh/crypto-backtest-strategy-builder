from src.strategies.strategy_02_macd_custom import MacdCustomChrisMoody
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_02_produces_trades_on_btcusd_15m():
    strategy = MacdCustomChrisMoody()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
