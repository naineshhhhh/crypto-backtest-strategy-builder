"""
Strategy 10 -- Fib Retracement Trend Continuation. Consumes ONLY BarContext.

Per specs/strategy_10_spec.md (rulings applied 2026-07-11). Tracks the last confirmed
swing high/low via causal pivots(5,5), defines the most recent impulse leg, and -- while
in pullback mode -- takes a two-bar reversal candle closing back inside the 0.5-0.618
retracement zone. Stop = 0.786 fib level; target = 1.272 extension (impulseHigh +
0.272*range). Optional EMA(200) trend filter (default ON). Long and short.

Rulings baked in:
  #1 all symbols (levels are %/structure) -- scope handled by the matrix, not here.
  #2 latest confirmed leg; pullback mode stays armed until an opposite impulse flips it
     (no staleness cap) -- natural with persistent state.
  #3 1-at-a-time PER SYMBOL, no flip (self-track + suppress entries while in-position).
     Each engine instance is one symbol x timeframe, so symbols are independent by
     construction.
  #4 target = impulseHigh + 0.272*range (literal Pine), fed as Signal.target.
  #5 impulse guard uses prior-bar lastSwing* value (mirrored literally).
  #6 causal pivots (StreamingPivot).  #7 same-bar dual pivot -> down-impulse wins.
"""

from collections import deque

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingATR, StreamingEMA
from src.strategies.fib_common import PositionTracker, StreamingPivot

ATR_PERIOD = 14
ATR_MULT = 2.0


class FibRetracementContinuation(Strategy):
    name = "fib_retracement_continuation"
    variant = "base"

    def __init__(self, pivot_left=5, pivot_right=5, fib_entry_lo=0.5, fib_entry_hi=0.618,
                 fib_stop=0.786, fib_target=1.272, use_ema_filter=True, ema_len=200,
                 allow_longs=True, allow_shorts=True):
        self.pivot_left = pivot_left
        self.pivot_right = pivot_right
        self.fib_entry_lo = fib_entry_lo
        self.fib_entry_hi = fib_entry_hi
        self.fib_stop = fib_stop
        self.fib_target = fib_target
        self.use_ema_filter = use_ema_filter
        self.ema_len = ema_len
        self.allow_longs = allow_longs
        self.allow_shorts = allow_shorts

        self._pivot = StreamingPivot(pivot_left, pivot_right)
        self._ema = StreamingEMA(ema_len)
        self._atr = StreamingATR(ATR_PERIOD)
        self._pos = PositionTracker(atr_mult=ATR_MULT)

        self._last_high = None
        self._last_low = None
        self._prev_high = None   # prevSwing* (unused downstream but tracked for parity)
        self._prev_low = None
        self._impulse_high = None
        self._impulse_low = None
        self._in_up_pullback = False
        self._in_down_pullback = False

        self._prev_open = None
        self._prev_close = None
        self._nbars = 0

    def on_bar(self, context):
        o, h, l, c = context.open, context.high, context.low, context.close
        self._pos.on_bar_open(o, h, l)
        atr_val = self._atr.update(h, l, c)
        ema_val = self._ema.update(c)
        self._nbars += 1

        # last-bar swing values BEFORE this bar's pivot updates (mirrors lastSwing*[1])
        last_high_prev = self._last_high
        last_low_prev = self._last_low

        ph, pl = self._pivot.update(h, l)
        if ph is not None:
            self._prev_high = self._last_high
            self._last_high = ph
        if pl is not None:
            self._prev_low = self._last_low
            self._last_low = pl

        # Impulse / pullback mode (Pine statement order: up-block, then down-block ->
        # down wins on a same-bar dual pivot, ruling #7).
        if ph is not None and last_low_prev is not None and last_low_prev <= ph:
            self._impulse_low = self._last_low
            self._impulse_high = ph
            self._in_up_pullback = True
            self._in_down_pullback = False
        if pl is not None and last_high_prev is not None and last_high_prev >= pl:
            self._impulse_high = self._last_high
            self._impulse_low = pl
            self._in_down_pullback = True
            self._in_up_pullback = False

        result = None
        ready = (self._impulse_high is not None and self._impulse_low is not None
                 and self._prev_close is not None and self._nbars >= self.ema_len)
        if ready:
            rng = self._impulse_high - self._impulse_low
            if rng > 0:
                long_zone_hi = self._impulse_high - rng * self.fib_entry_lo   # 0.5 level (higher px)
                long_zone_lo = self._impulse_high - rng * self.fib_entry_hi   # 0.618 level (lower px)
                long_stop = self._impulse_high - rng * self.fib_stop
                long_target = self._impulse_high + rng * (self.fib_target - 1.0)
                short_zone_lo = self._impulse_low + rng * self.fib_entry_lo
                short_zone_hi = self._impulse_low + rng * self.fib_entry_hi
                short_stop = self._impulse_low + rng * self.fib_stop
                short_target = self._impulse_low - rng * (self.fib_target - 1.0)

                bull_confirm = (c > o and self._prev_close < self._prev_open
                                and c > long_zone_lo and c < long_zone_hi and l <= long_zone_hi)
                bear_confirm = (c < o and self._prev_close > self._prev_open
                                and c < short_zone_hi and c > short_zone_lo and h >= short_zone_lo)
                trend_ok_long = (not self.use_ema_filter) or c > ema_val
                trend_ok_short = (not self.use_ema_filter) or c < ema_val

                flat = self._pos.is_flat()
                long_sig = (self.allow_longs and self._in_up_pullback and bull_confirm
                            and trend_ok_long and flat)
                short_sig = (self.allow_shorts and self._in_down_pullback and bear_confirm
                             and trend_ok_short and flat)

                if long_sig:
                    result = Signal(direction="long", stop=long_stop, target=long_target)
                    self._pos.register_entry("long", c, long_stop, long_target, atr_val)
                elif short_sig:
                    result = Signal(direction="short", stop=short_stop, target=short_target)
                    self._pos.register_entry("short", c, short_stop, short_target, atr_val)

        self._prev_open = o
        self._prev_close = c
        return result
