import numpy as np
import pandas as pd
import pytest

from src.engine.backtest import BarContext
from src.strategies.strategy_09_sma_20_200_trend import Sma20_200Trend


def _series(closes, opens=None, highs=None, lows=None):
    closes = np.asarray(closes, float)
    opens = closes.copy() if opens is None else np.asarray(opens, float)
    highs = closes + 1 if highs is None else np.asarray(highs, float)
    lows = closes - 1 if lows is None else np.asarray(lows, float)
    arrays = {"open": opens, "high": highs, "low": lows, "close": closes}
    ts = pd.date_range("2024-01-01", periods=len(closes), freq="5min", tz="UTC")
    return arrays, ts


def _run(strat, arrays, ts):
    sigs = {}
    for i in range(len(ts)):
        sig = strat.on_bar(BarContext(arrays, ts, i))
        if sig is not None:
            sigs[i] = sig
    return sigs


def test_relaxed_fixed_known_answer():
    # Steady up-ramp: SMA20 > SMA200 and close > SMA20 on every bar past warmup,
    # so a "relaxed" long fires the first bar with >=200 closes AND a prior bar.
    N = 210
    closes = [100 + i * 0.5 for i in range(N)]
    arrays, ts = _series(closes)
    strat = Sma20_200Trend(entry_mode="relaxed", stop_mode="fixed")
    sigs = _run(strat, arrays, ts)

    assert sigs, "expected at least one signal on the up-ramp"
    first = min(sigs)
    assert first == 199                      # i=199 = first bar with 200 closes; relaxed needs no prior bar
    sig = sigs[199]
    assert sig.direction == "long"
    c199 = closes[199]                       # 199.5
    assert sig.target == pytest.approx(c199 + 100.0)   # take-profit points
    assert sig.stop == pytest.approx(c199 - 30.0)      # fixed stop points
    assert strat.variant == "relaxed__fixed"

    # flat-before-re-entry: in position (target 100 away, not hit) -> no new signals
    assert all(i not in sigs for i in range(200, 210)), "must not re-enter while in position"


def test_sma_matches_reference_at_signal_bar():
    # Known-answer SMA: fast=SMA(close,20), slow=SMA(close,200) computed by the
    # strategy path (context.closes(n).mean()) must equal a pandas reference.
    N = 205
    closes = np.array([100 + i * 0.5 for i in range(N)], float)
    ref = pd.Series(closes)
    i = 200
    fast_ref = ref.iloc[i - 20 + 1:i + 1].mean()
    slow_ref = ref.iloc[i - 200 + 1:i + 1].mean()
    arrays, ts = _series(closes)
    ctx = BarContext(arrays, ts, i)
    assert ctx.closes(20).mean() == pytest.approx(fast_ref)
    assert ctx.closes(200).mean() == pytest.approx(slow_ref)


def test_opposing_candle_stop_known_answer():
    s = Sma20_200Trend(stop_mode="opposing_candle", use_opposing_wick=True, stop_buffer_points=1.0)
    # (open, high, low, close); most-recent last. slow=100.
    s._ohlc.extend([
        (110, 111, 105, 106),   # bullish (close>open) -> not opposing
        (108, 109, 101, 102),   # close<open but close(102) NOT < slow(100) -> not opposing
        (99, 100, 95, 96),      # close96<open99 AND close96<slow100 -> opposing; low=95
    ])
    stop = s._opposing_stop("long", slow=100.0)
    assert stop == pytest.approx(95 - 1.0)   # wick low minus buffer

    s2 = Sma20_200Trend(stop_mode="opposing_candle", use_opposing_wick=False, stop_buffer_points=0.0)
    s2._ohlc.extend([(99, 100, 95, 96)])
    assert s2._opposing_stop("long", slow=100.0) == pytest.approx(min(99, 96))  # body low


def test_variant_labels_and_validation():
    assert Sma20_200Trend().variant == "pullback__opposing"           # Pine-default baseline
    assert Sma20_200Trend().name == "sma_20_200_trend"
    assert Sma20_200Trend(entry_mode="original_cross", stop_mode="swing").variant == "original__swing"
    assert Sma20_200Trend(entry_mode="relaxed", stop_mode="fixed").variant == "relaxed__fixed"
    with pytest.raises(ValueError):
        Sma20_200Trend(entry_mode="bogus")
    with pytest.raises(ValueError):
        Sma20_200Trend(stop_mode="bogus")
    with pytest.raises(ValueError):
        Sma20_200Trend(trade_direction="bogus")


def test_all_nine_variants_instantiate():
    for e in ("original_cross", "trend_pullback", "relaxed"):
        for s in ("opposing_candle", "fixed", "swing"):
            strat = Sma20_200Trend(entry_mode=e, stop_mode=s)
            assert strat.on_bar(BarContext(*_series([100.0, 101.0]), 0)) is None  # warmup, no crash
