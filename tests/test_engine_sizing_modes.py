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
    rows = [dict(flat) for _ in range(16)]
    rows.append({"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.0})
    rows.append({"open": 103.0, "high": 104.0, "low": 95.0, "close": 101.0})
    rows.append({"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0})
    rows.append({"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.0})
    return pd.DataFrame(rows, index=idx)


def test_fixed_scaled_notional_cap_tracks_realized_equity_after_a_loss():
    # Trade 1: fires at bar15 (fallback distance=4.0 beats native stop=90),
    # fills at bar16 open=105, stop=101. Stop hit at bar17 (low=95<=101) ->
    # pnl_gross = (101-105)*12.5 = -50.0 exactly. Zero fees/slippage/funding
    # here, so pnl_net_all == -50.0 exactly: a hand-verifiable $50 loss.
    #
    # Trade 2 fires at bar18, fills at bar19 open=105. At that moment realized
    # equity = 1000 - 50 = 950, so under fixed_scaled:
    # notional_cap_at_entry = 0.25 * 25 * 950 = 5937.50
    bars = make_bars()
    strategy = TwoLongSignalsStrategy(trigger_indices=[15, 18])
    engine = BacktestEngine(
        strategy=strategy, bars=bars, symbol="TESTUSD", timeframe="1h",
        sizing_mode="fixed_scaled", risk_usd=50.0, notional_cap_pct=0.25, leverage=25.0,
        atr_period=14, atr_mult=2.0, taker_fee_pct=0.0, slippage_bps=0.0,
        initial_capital=1000.0,
    )
    trades = engine.run()

    assert len(trades) == 2
    t1, t2 = trades

    assert t1["pnl_net_all"] == -50.0

    assert t2["equity_at_entry"] == 950.0
    assert t2["notional_cap_at_entry"] == 5937.50
    assert t2["cap_binding"] is False
