from src.strategies.strategy_01_btc_bot import BtcBotRafaelZioni
from tests.strategy_smoke_helper import run_smoke_test


def test_strategy_01_produces_trades_on_btcusd_15m():
    strategy = BtcBotRafaelZioni()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0
