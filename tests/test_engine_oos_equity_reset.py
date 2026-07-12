"""Known-answer test for the additive, default-off OOS equity-reset (Part-1 sizing model).

Default (oos_equity_reset=False) keeps ONE continuous realized-equity curve; the flag
scopes realized equity to the current regime so OOS starts fresh at initial_capital.
"""

import pandas as pd

from src.engine.backtest import BacktestEngine
from src.engine.strategy import Strategy


class _Noop(Strategy):
    name = "noop"
    variant = "base"

    def on_bar(self, context):
        return None


def _bars(n=10):
    idx = pd.date_range("2024-01-01T00:00:00Z", periods=n, freq="1h")
    return pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}, index=idx)


def _engine(reset):
    eng = BacktestEngine(_Noop(), _bars(10), "BTCUSD", "1h",
                         initial_capital=100000.0, is_oos_split=0.7, oos_equity_reset=reset)
    eng.split_idx = 5
    # 1 IS trade (-2000) and 1 OOS trade (+800), regime = entry side (is_oos_flag).
    eng.trades = [
        {"pnl_net_all": -2000.0, "is_oos_flag": False},
        {"pnl_net_all": 800.0, "is_oos_flag": True},
    ]
    return eng


def test_default_is_one_continuous_curve():
    eng = _engine(reset=False)
    # both IS and OOS bars see the full running total, regardless of index
    assert eng._realized_equity(3) == 100000.0 - 2000.0 + 800.0
    assert eng._realized_equity(7) == 100000.0 - 2000.0 + 800.0


def test_reset_scopes_equity_to_regime():
    eng = _engine(reset=True)
    # IS bar (i < split_idx=5): only the IS trade counts
    assert eng._realized_equity(3) == 100000.0 - 2000.0
    # OOS bar (i >= 5): fresh $100k baseline, only the OOS trade -> IS's -2000 ignored
    assert eng._realized_equity(7) == 100000.0 + 800.0
    # i=None (e.g. end-of-run) falls back to the continuous curve
    assert eng._realized_equity(None) == 100000.0 - 2000.0 + 800.0
