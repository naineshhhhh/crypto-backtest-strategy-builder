"""
Strategy 13 -- Inside Candle Breakout (15m). Consumes ONLY BarContext.

Per specs/strategy_13_spec.md (rulings applied 2026-07-11). An inside bar is fully
contained in the prior "mother" bar. On the first inside bar of a run the mother's
high/low are latched; a close beyond the mother range (EMA(50) trend filter default ON,
oversized-range filter <=3*ATR) triggers entry. Stop = opposite mother side; target =
2 x mother RANGE (ruling #2, literal Pine -- NOT 2x risk). 1-at-a-time.

Rulings baked in:
  #1 15m-only baseline -- enforced by the matrix (RESTRICT), not here; module is
     TF-agnostic. All symbols.
  #2 target = close +/- motherRange*rMultiple (2x range).
  #3 target distance re-anchored to fill by the engine (no strategy-side change).
  #4 arm only on the first inside bar of a run (isInsideBar and not isInsideBar[1]);
     disarm after 10 bars or on entry.
  #5 inclusive inside-bar test (high<=high[1] and low>=low[1]).
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingATR, StreamingEMA
from src.strategies.fib_common import PositionTracker

ATR_PERIOD = 14
ATR_MULT = 2.0


class InsideCandleBreakout15m(Strategy):
    name = "inside_candle_breakout_15m"
    variant = "base"

    def __init__(self, r_multiple=2.0, max_mother_range_atrx=3.0, atr_len=14,
                 use_trend_filter=True, ema_len=50, allow_longs=True, allow_shorts=True):
        self.r_multiple = r_multiple
        self.max_mother_range_atrx = max_mother_range_atrx
        self.use_trend_filter = use_trend_filter
        self.ema_len = ema_len
        self.allow_longs = allow_longs
        self.allow_shorts = allow_shorts

        self._ema = StreamingEMA(ema_len)
        self._atr = StreamingATR(max(ATR_PERIOD, atr_len))
        self._pos = PositionTracker(atr_mult=ATR_MULT)

        self._prev_high = None
        self._prev_low = None
        self._prev_inside = False
        self._mother_high = None
        self._mother_low = None
        self._armed = False
        self._armed_bar = None

    def on_bar(self, context):
        o, h, l, c, i = context.open, context.high, context.low, context.close, context.i
        self._pos.on_bar_open(o, h, l)
        ema_val = self._ema.update(c)
        atr_val = self._atr.update(h, l, c)

        inside = (self._prev_high is not None and h <= self._prev_high and l >= self._prev_low)

        # Arm on the FIRST inside bar of a run (ruling #4/#5); mother = the prior bar.
        if inside and not self._prev_inside:
            self._mother_high = self._prev_high
            self._mother_low = self._prev_low
            self._armed = True
            self._armed_bar = i

        if self._armed and self._armed_bar is not None and (i - self._armed_bar) > 10:
            self._armed = False

        result = None
        if self._armed and self._mother_high is not None:
            mother_range = self._mother_high - self._mother_low
            range_ok = mother_range > 0 and mother_range <= atr_val * self.max_mother_range_atrx
            trend_ok_long = (not self.use_trend_filter) or c > ema_val
            trend_ok_short = (not self.use_trend_filter) or c < ema_val
            flat = self._pos.is_flat()

            long_breakout = (range_ok and c > self._mother_high and self.allow_longs
                             and trend_ok_long and flat)
            short_breakout = (range_ok and c < self._mother_low and self.allow_shorts
                              and trend_ok_short and flat)

            if long_breakout:
                stop = self._mother_low
                target = c + mother_range * self.r_multiple
                result = Signal(direction="long", stop=stop, target=target)
                self._pos.register_entry("long", c, stop, target, atr_val)
                self._armed = False
            elif short_breakout:
                stop = self._mother_high
                target = c - mother_range * self.r_multiple
                result = Signal(direction="short", stop=stop, target=target)
                self._pos.register_entry("short", c, stop, target, atr_val)
                self._armed = False

        self._prev_high = h
        self._prev_low = l
        self._prev_inside = inside
        return result
