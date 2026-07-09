import pandas as pd

from src.engine.backtest import BacktestEngine
from src.engine.strategy import Signal, Strategy


class TwoLongSignalsStrategy(Strategy):
    name = "toy"
    variant = "base"

    def __init__(self, trigger_indices):
        self.trigger_indices = set(trigger_indices)

    def on_bar(self, context):
        if context.i in self.trigger_indices:
            return Signal(direction="long", stop=90.0)
        return None


def make_bars():
    idx = pd.date_range("2024-01-01T07:00:00Z", periods=20, freq="1h")
    flat = {"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0}
    rows = [dict(flat) for _ in range(20)]
    return pd.DataFrame(rows, index=idx)


def test_default_cap_of_one_skips_second_stacked_entry():
    bars = make_bars()
    strategy = TwoLongSignalsStrategy(trigger_indices=[15, 16])
    engine = BacktestEngine(strategy=strategy, bars=bars, symbol="TESTUSD", timeframe="1h")
    engine.run()

    assert engine.max_concurrent_positions == 1
    assert len(engine.skipped_entries) == 1
    assert engine.skipped_entries[0]["reason"] == "max_concurrent_positions_reached"
    assert engine.skipped_entries[0]["direction"] == "long"


def test_cap_of_two_allows_stacking_up_to_the_cap():
    bars = make_bars()
    strategy = TwoLongSignalsStrategy(trigger_indices=[15, 16])
    engine = BacktestEngine(
        strategy=strategy, bars=bars, symbol="TESTUSD", timeframe="1h",
        max_concurrent_positions=2,
    )
    engine.run()

    assert len(engine.skipped_entries) == 0


def test_skipped_entry_frees_up_after_position_closes():
    idx = pd.date_range("2024-01-01T07:00:00Z", periods=20, freq="1h")
    rows = [{"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0} for _ in range(16)]
    rows.append({"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.0})
    rows.append({"open": 103.0, "high": 104.0, "low": 89.0, "close": 90.0})
    rows.append({"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0})
    rows.append({"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0})
    bars = pd.DataFrame(rows, index=idx)

    strategy = TwoLongSignalsStrategy(trigger_indices=[15, 18])
    engine = BacktestEngine(strategy=strategy, bars=bars, symbol="TESTUSD", timeframe="1h")
    trades = engine.run()

    assert len(engine.skipped_entries) == 0
    assert len(trades) == 2
