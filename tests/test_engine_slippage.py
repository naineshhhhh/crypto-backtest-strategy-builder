import pandas as pd

from src.engine.backtest import BacktestEngine
from src.engine.costs import apply_slippage
from src.engine.strategy import Signal, Strategy


def test_slippage_long_entry_is_worse_higher():
    assert apply_slippage(100.0, "long", "entry", 10) == 100.0 * 1.001


def test_slippage_long_exit_is_worse_lower():
    assert apply_slippage(100.0, "long", "exit", 10) == 100.0 * 0.999


def test_slippage_short_entry_is_worse_lower():
    assert apply_slippage(100.0, "short", "entry", 10) == 100.0 * 0.999


def test_slippage_short_exit_is_worse_higher():
    assert apply_slippage(100.0, "short", "exit", 10) == 100.0 * 1.001


class FixedBarSignalStrategy(Strategy):
    name = "toy"
    variant = "base"

    def __init__(self, trigger_index, direction, stop, target=None):
        self.trigger_index = trigger_index
        self.direction = direction
        self.stop = stop
        self.target = target

    def on_bar(self, context):
        if context.i == self.trigger_index:
            return Signal(direction=self.direction, stop=self.stop, target=self.target)
        return None


def test_engine_applies_slippage_to_entry_fill():
    # bar16 (entry fill bar) has H/L wide enough that the fallback stop (distance
    # 4.0, since fallback wins over the wide native stop=90 exactly as in the main
    # toy test) is never touched, so the position survives to the end of the series
    # and gets force-closed with exit_type="backtest_end" -- entry_px is unaffected
    # by how it eventually exits, so this isolates the slippage-on-entry mechanic.
    idx = pd.date_range("2024-01-01T07:00:00Z", periods=17, freq="1h")
    flat = {"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0}
    rows = [dict(flat) for _ in range(16)]
    rows.append({"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.0})
    bars = pd.DataFrame(rows, index=idx)

    strategy = FixedBarSignalStrategy(trigger_index=15, direction="long", stop=90.0)
    engine = BacktestEngine(
        strategy=strategy, bars=bars, symbol="TESTUSD", timeframe="1h",
        slippage_bps=10.0,
    )
    trades = engine.run()

    # entry_px must be bar16.open (105) with 10 bps slippage against the buyer:
    # 105 * 1.001 = 105.105
    assert len(trades) == 1
    assert abs(trades[0]["entry_px"] - 105.105) < 1e-9
    assert trades[0]["exit_type"] == "backtest_end"
