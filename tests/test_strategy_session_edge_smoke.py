from src.strategies.strategy_session_edge import SessionEdgeStrategy, in_session
from tests.strategy_smoke_helper import run_smoke_test
import pandas as pd


def test_in_session_windows():
    assert in_session(pd.Timestamp("2024-01-01T00:00:00Z")) is True
    assert in_session(pd.Timestamp("2024-01-01T05:59:00Z")) is True
    assert in_session(pd.Timestamp("2024-01-01T06:00:00Z")) is False
    assert in_session(pd.Timestamp("2024-01-01T13:00:00Z")) is True
    assert in_session(pd.Timestamp("2024-01-01T15:59:00Z")) is True
    assert in_session(pd.Timestamp("2024-01-01T16:00:00Z")) is False
    assert in_session(pd.Timestamp("2024-01-01T12:59:00Z")) is False
    assert in_session(pd.Timestamp("2024-01-01T09:00:00Z")) is False


def test_strategy_session_edge_produces_trades_on_btcusd_15m():
    strategy = SessionEdgeStrategy()
    trades = run_smoke_test(strategy)
    assert len(trades) > 0


def test_strategy_session_edge_no_entries_outside_session():
    # entry_ts is the FILL bar (next bar's open) per the engine's decide-on-close,
    # fill-on-next-open rule -- the decision bar itself (one step earlier) must be
    # in-session, so a fill can land exactly on the boundary (06:00:00, 16:00:00)
    # but never later than that.
    strategy = SessionEdgeStrategy()
    trades = run_smoke_test(strategy)
    on_boundary = {(6, 0, 0), (16, 0, 0)}
    for t in trades:
        ts = t["entry_ts"]
        hour_ok = (0 <= ts.hour < 6) or (13 <= ts.hour < 16)
        boundary_ok = (ts.hour, ts.minute, ts.second) in on_boundary
        assert hour_ok or boundary_ok, f"entry outside session at {ts}"
