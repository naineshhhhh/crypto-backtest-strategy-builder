"""
Shared streaming primitives for the structure-based strategies 10-13.

Consumes ONLY BarContext (Phase 3 hard rule) -- everything here is O(1)/O(window)
per bar, causal, and evaluated at bar close.

Contains:
  * StreamingPivot -- causal Pine ta.pivothigh/pivotlow(left, right). A pivot is
    CONFIRMED `right` bars after it prints (value from the pivot bar), so it never
    looks ahead. This is the no-lookahead guarantee the specs' pivot rulings rest on
    (strategy_10 §7.6, strategy_11/12 likewise).
  * PositionTracker -- self-tracks a 1-at-a-time (no-flip) position and reconstructs
    the engine's exit (fill=next open; stop distance = tighter-of(|decision_close -
    native_stop|, atr_mult*ATR) re-anchored to fill; target distance = |decision_close
    - native_target| re-anchored to fill; stop checked before target). Same technique
    as strategy_09; lets each strategy suppress entries while in-position so the
    stop-and-reverse engine never receives an opposite signal to flip on.
"""

from collections import deque


class StreamingPivot:
    """Causal ta.pivothigh/pivotlow(left, right).

    update(high, low) appends the new bar; once (left+right+1) bars are buffered it
    evaluates the candidate `right` bars back (the window centre) against its `left`
    left-neighbours and `right` right-neighbours. Returns (pivot_high, pivot_low),
    each a price confirmed on THIS bar or None. Pine semantics: a high pivot needs the
    centre strictly greater than every neighbour; a low pivot strictly less (a flat/tie
    is not a pivot).
    """

    def __init__(self, left, right):
        self.left = left
        self.right = right
        self.size = left + right + 1
        self._h = deque(maxlen=self.size)
        self._l = deque(maxlen=self.size)

    def update(self, high, low):
        self._h.append(high)
        self._l.append(low)
        if len(self._h) < self.size:
            return None, None
        c = self.left  # centre index within the window (0 = oldest)
        hs, ls = self._h, self._l
        ch = hs[c]
        is_ph = all(ch > hs[j] for j in range(self.size) if j != c)
        cl = ls[c]
        is_pl = all(cl < ls[j] for j in range(self.size) if j != c)
        return (ch if is_ph else None), (cl if is_pl else None)


class PositionTracker:
    """1-at-a-time (no-flip) self-tracking + engine-exit reconstruction.

    Call `on_bar_open(o, h, l)` at the TOP of each strategy bar (before computing new
    signals): it fills any pending entry at THIS bar's open and tests the reconstructed
    exit against this bar's H/L. Call `register_entry(...)` when the strategy emits a
    signal (the fill lands on the NEXT bar's open, mirroring the engine). `is_flat()`
    gates new entries.
    """

    def __init__(self, atr_mult=2.0):
        self.atr_mult = atr_mult
        self.position = None       # None | "long" | "short"
        self._pending = None
        self._stop = None
        self._target = None

    def is_flat(self):
        return self.position is None

    def _exit_hit(self, h, l):
        if self.position == "long":
            if l <= self._stop:                                   # stop before target
                return True
            if self._target is not None and h >= self._target:
                return True
        elif self.position == "short":
            if h >= self._stop:
                return True
            if self._target is not None and l <= self._target:
                return True
        return False

    def on_bar_open(self, o, h, l):
        if self._pending is not None:
            pend = self._pending
            self._pending = None
            fill = o                                              # engine fills at this bar's open
            sdist = pend["stop_dist"]
            tdist = pend["target_dist"]
            if pend["direction"] == "long":
                self._stop = fill - sdist
                self._target = (fill + tdist) if tdist is not None else None
            else:
                self._stop = fill + sdist
                self._target = (fill - tdist) if tdist is not None else None
            self.position = pend["direction"]
            if self._exit_hit(h, l):                              # engine also tests exit on the fill bar
                self.position = None
        elif self.position is not None:
            if self._exit_hit(h, l):
                self.position = None

    def register_entry(self, direction, decision_close, native_stop, native_target, atr):
        stop_dist = abs(decision_close - native_stop)
        if atr == atr:                                            # not NaN -> tighter-of fallback
            stop_dist = min(stop_dist, self.atr_mult * atr)
        target_dist = None if native_target is None else abs(decision_close - native_target)
        self._pending = {"direction": direction, "stop_dist": stop_dist, "target_dist": target_dist}
