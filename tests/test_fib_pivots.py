"""Known-answer tests for the causal pivot + position tracker (strategy_10-13 rulings §6)."""

import pytest

from src.strategies.fib_common import PositionTracker, StreamingPivot


def _feed(p, highs, lows):
    return [p.update(h, l) for h, l in zip(highs, lows)]


def test_pivot_high_confirmed_after_right_delay_no_lookahead():
    p = StreamingPivot(2, 2)                       # window size 5, centre = index 2
    out = _feed(p, [1, 2, 5, 2, 1], [0, 0, 0, 0, 0])
    # window not full for the first 4 bars -> nothing (and crucially the centre bar #2
    # itself does NOT emit -> confirmation is delayed pivotRight=2 bars, no lookahead)
    assert out[:4] == [(None, None)] * 4
    assert out[4][0] == 5                          # pivot high value = centre bar's high


def test_pivot_low_known_answer():
    p = StreamingPivot(2, 2)
    out = _feed(p, [10, 10, 10, 10, 10], [9, 8, 3, 8, 9])
    assert out[4][1] == 3


def test_flat_tie_is_not_a_pivot():
    p = StreamingPivot(2, 2)                        # centre 5 ties a right neighbour -> not strict max
    out = _feed(p, [1, 2, 5, 5, 1], [0, 0, 0, 0, 0])
    assert out[4][0] is None


def test_needs_full_window_before_any_emit():
    p = StreamingPivot(5, 5)                        # size 11
    for k in range(10):
        assert p.update(100 + k, 100 - k) == (None, None)


def test_tracker_tighter_of_native_vs_atr_fallback_and_fill_anchor():
    pt = PositionTracker(atr_mult=2.0)
    # native stop distance |100-98|=2 < fallback 2*10=20 -> use native 2; target dist |100-105|=5
    pt.register_entry("long", 100.0, 98.0, 105.0, atr=10.0)
    assert pt.is_flat()
    pt.on_bar_open(101.0, 102.0, 100.5)            # fill @101 -> stop=99, target=106; not hit
    assert pt.position == "long" and not pt.is_flat()
    pt.on_bar_open(101.0, 101.5, 98.9)             # low 98.9 <= stop 99 -> exit
    assert pt.is_flat()


def test_tracker_uses_atr_fallback_when_native_wider():
    pt = PositionTracker(atr_mult=2.0)
    # native dist |100-40|=60 > fallback 2*5=10 -> stop distance clamps to 10
    pt.register_entry("short", 100.0, 40.0, None, atr=5.0)
    pt.on_bar_open(100.0, 105.0, 99.0)             # fill @100 short -> stop=110; high 105 < 110 -> in
    assert pt.position == "short"
    pt.on_bar_open(100.0, 110.5, 100.0)            # high 110.5 >= stop 110 -> exit
    assert pt.is_flat()
