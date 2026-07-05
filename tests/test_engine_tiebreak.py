import pandas as pd

from src.engine.backtest import BacktestEngine
from src.engine.strategy import Signal, Strategy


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


def test_stop_wins_when_bar_touches_both_stop_and_target():
    # Same warmup/entry setup as the main toy test: fallback wins (distance=4.0),
    # entry fills at bar16 open=105 -> effective stop=101.0.
    # Native target=110 given at decision (close=101) -> target_distance=|101-110|=9,
    # applied to fill price -> effective target = 105+9 = 114.0.
    #
    # bar17 deliberately touches BOTH: H=120 (>= target 114) and L=95 (<= stop 101).
    # Per CLAUDE.md's conservative tie-break, STOP must win -> exit_type is a stop
    # type (fallback_stop here), exit_px = stop price (101.0), NOT the target (114.0).
    idx = pd.date_range("2024-01-01T07:00:00Z", periods=18, freq="1h")
    flat = {"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0}
    rows = [dict(flat) for _ in range(16)]
    rows.append({"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.0})
    rows.append({"open": 110.0, "high": 120.0, "low": 95.0, "close": 105.0})
    bars = pd.DataFrame(rows, index=idx)

    strategy = FixedBarSignalStrategy(trigger_index=15, direction="long", stop=90.0, target=110.0)
    engine = BacktestEngine(
        strategy=strategy, bars=bars, symbol="TESTUSD", timeframe="1h", slippage_bps=0.0,
    )
    trades = engine.run()

    assert len(trades) == 1
    t = trades[0]
    assert t["exit_type"] == "fallback_stop"
    assert t["exit_px"] == 101.0
