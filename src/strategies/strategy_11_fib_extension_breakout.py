"""
Strategy 11 -- Fib Extension Breakout. Consumes ONLY BarContext.

Per specs/strategy_11_spec.md (rulings applied 2026-07-11). After an impulse leg A->B
(causal pivots 5,5), price retraces to a point C inside the 0.382-0.618 zone; a close
beyond B in the impulse direction triggers entry. Stop = C -/+ 0.5*ATR; SINGLE target =
1.272 extension (ruling #1: partials dropped, one trade per breakout). 1-at-a-time.

Rulings baked in:
  #1 single target @ 1.272 (no 50% partial, no 1.618 second leg, no engine change).
  #2 A repaired to the last confirmed OPPOSITE pivot (lastSwingLow for an up-impulse,
     lastSwingHigh for a down-impulse) -- NOT Pine's stale nz(pl[1],A).
  #3 stop = C-/+0.5*ATR and target captured at the breakout bar, held fixed (engine
     re-anchors the distance to the fill).
  #4 1-at-a-time per symbol, no re-entry until a fresh pivot re-arms (disarm on entry).
  #5 same-bar dual pivot -> down-impulse wins.  #6 causal pivots.  #7 -> matrix scope.
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingATR
from src.strategies.fib_common import PositionTracker, StreamingPivot

ATR_PERIOD = 14
ATR_MULT = 2.0


class FibExtensionBreakout(Strategy):
    name = "fib_extension_breakout"
    variant = "base"

    def __init__(self, pivot_left=5, pivot_right=5, retr_lo=0.382, retr_hi=0.618,
                 ext1=1.272, stop_atr_len=14, stop_atr_mult=0.5,
                 allow_longs=True, allow_shorts=True):
        self.pivot_left = pivot_left
        self.pivot_right = pivot_right
        self.retr_lo = retr_lo
        self.retr_hi = retr_hi
        self.ext1 = ext1
        self.stop_atr_mult = stop_atr_mult
        self.allow_longs = allow_longs
        self.allow_shorts = allow_shorts

        self._pivot = StreamingPivot(pivot_left, pivot_right)
        self._atr = StreamingATR(max(ATR_PERIOD, stop_atr_len))
        self._pos = PositionTracker(atr_mult=ATR_MULT)

        self._last_high = None
        self._last_low = None
        self._A = None
        self._B = None
        self._C = None
        self._wait_long = False
        self._wait_short = False

    def on_bar(self, context):
        o, h, l, c = context.open, context.high, context.low, context.close
        self._pos.on_bar_open(o, h, l)
        atr_val = self._atr.update(h, l, c)

        ph, pl = self._pivot.update(h, l)
        # Impulse detection with A repaired to the last opposite pivot (ruling #2).
        if ph is not None:
            self._B = ph
            self._C = None
            if self._last_low is not None:
                self._A = self._last_low
            self._wait_long = True
            self._wait_short = False
            self._last_high = ph
        if pl is not None:
            self._B = pl
            self._C = None
            if self._last_high is not None:
                self._A = self._last_high
            self._wait_short = True
            self._wait_long = False
            self._last_low = pl

        leg_range = abs(self._A - self._B) if (self._A is not None and self._B is not None) else None

        # Track the retracement extreme C inside the 0.382-0.618 zone while waiting.
        if self._wait_long and leg_range is not None:
            shallow = self._B - leg_range * self.retr_lo
            deep = self._B - leg_range * self.retr_hi
            if deep <= l <= shallow:
                self._C = l if self._C is None else min(self._C, l)
        if self._wait_short and leg_range is not None:
            shallow = self._B + leg_range * self.retr_lo
            deep = self._B + leg_range * self.retr_hi
            if shallow <= h <= deep:
                self._C = h if self._C is None else max(self._C, h)

        result = None
        flat = self._pos.is_flat()
        if leg_range is not None and self._C is not None:
            long_breakout = self._wait_long and c > self._B
            short_breakout = self._wait_short and c < self._B
            if long_breakout and flat:
                stop = self._C - atr_val * self.stop_atr_mult
                target = self._B + leg_range * (self.ext1 - 1.0)
                result = Signal(direction="long", stop=stop, target=target)
                self._pos.register_entry("long", c, stop, target, atr_val)
                self._wait_long = False
            elif short_breakout and flat:
                stop = self._C + atr_val * self.stop_atr_mult
                target = self._B - leg_range * (self.ext1 - 1.0)
                result = Signal(direction="short", stop=stop, target=target)
                self._pos.register_entry("short", c, stop, target, atr_val)
                self._wait_short = False

        return result


class FibExtensionBreakoutV2_1618(FibExtensionBreakout):
    """Variant (ruling change 2026-07-12): single whole-position target at the **1.618**
    extension instead of 1.272. Everything else from the original ruling is unchanged
    (still one target, no partial exits; `A` repaired to the last opposite pivot). Logged
    as a distinct strategy so the 1.272 (v1) result is kept intact for comparison.
    """
    name = "fib_extension_breakout_v2_1618"

    def __init__(self, **kwargs):
        kwargs.setdefault("ext1", 1.618)
        super().__init__(**kwargs)
