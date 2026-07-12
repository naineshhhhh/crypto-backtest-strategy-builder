"""
Strategy 12 -- Fib Confluence Reversal. Consumes ONLY BarContext.

Per specs/strategy_12_spec.md (rulings applied 2026-07-11). Retracement levels from a
short swing (causal pivots 5,5) and a long swing (15,15). When a short-swing level lands
within tolerance (0.35% of price) of a long-swing level -> confluence zone. A pin-bar or
engulfing candle wicking into the zone triggers a counter-trend entry. Stop beyond the
zone (-/+ 0.75*ATR); target = nearest short-swing structure. 1-at-a-time.

Rulings baked in:
  #1 swing = most-recent confirmed pivot high & low per scale, GUARDED range>0 (skip if
     shortRange<=0 or longRange<=0).
  #2 buyZonePrice/sellZonePrice = the literal 0.618-pair midpoint (kept faithful to Pine;
     flagged geometry-affecting in the spec).
  #3 REQUIRE target beyond entry (skip if longTarget<=close / shortTarget>=close).
  #4 touch band buyZonePrice - shortRange*0.3 kept (valid under range>0).
  #5 all symbols.  #6 causal two-scale pivots.  #7 same-bar dual pivot -> low wins.
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingATR
from src.strategies.fib_common import PositionTracker, StreamingPivot

ATR_PERIOD = 14
ATR_MULT = 2.0


class FibConfluenceReversal(Strategy):
    name = "fib_confluence_reversal"
    variant = "base"

    def __init__(self, pivot_left_short=5, pivot_right_short=5, pivot_left_long=15,
                 pivot_right_long=15, fib_level=0.618, fib_level_alt=0.5,
                 tolerance_pct=0.35, stop_atr_len=14, stop_atr_mult=0.75):
        self.fib_level = fib_level
        self.fib_level_alt = fib_level_alt
        self.tolerance_pct = tolerance_pct
        self.stop_atr_mult = stop_atr_mult

        self._pv_short = StreamingPivot(pivot_left_short, pivot_right_short)
        self._pv_long = StreamingPivot(pivot_left_long, pivot_right_long)
        self._atr = StreamingATR(max(ATR_PERIOD, stop_atr_len))
        self._pos = PositionTracker(atr_mult=ATR_MULT)

        self._short_high = None
        self._short_low = None
        self._long_high = None
        self._long_low = None
        self._prev_open = None
        self._prev_close = None

    def on_bar(self, context):
        o, h, l, c = context.open, context.high, context.low, context.close
        self._pos.on_bar_open(o, h, l)
        atr_val = self._atr.update(h, l, c)

        # Same-bar dual pivot -> low block last (ruling #7).
        ph_s, pl_s = self._pv_short.update(h, l)
        ph_l, pl_l = self._pv_long.update(h, l)
        if ph_s is not None:
            self._short_high = ph_s
        if ph_l is not None:
            self._long_high = ph_l
        if pl_s is not None:
            self._short_low = pl_s
        if pl_l is not None:
            self._long_low = pl_l

        result = None
        have_all = None not in (self._short_high, self._short_low, self._long_high, self._long_low)
        if have_all and self._prev_close is not None:
            short_range = self._short_high - self._short_low
            long_range = self._long_high - self._long_low
            if short_range > 0 and long_range > 0:                       # ruling #1 guard
                s_fib_dn = self._short_high - short_range * self.fib_level
                s_fib_dn_a = self._short_high - short_range * self.fib_level_alt
                l_fib_dn = self._long_high - long_range * self.fib_level
                l_fib_dn_a = self._long_high - long_range * self.fib_level_alt
                s_fib_up = self._short_low + short_range * self.fib_level
                s_fib_up_a = self._short_low + short_range * self.fib_level_alt
                l_fib_up = self._long_low + long_range * self.fib_level
                l_fib_up_a = self._long_low + long_range * self.fib_level_alt

                tol = c * self.tolerance_pct / 100.0
                conf_buy = (abs(s_fib_dn - l_fib_dn) <= tol or abs(s_fib_dn - l_fib_dn_a) <= tol
                            or abs(s_fib_dn_a - l_fib_dn) <= tol or abs(s_fib_dn_a - l_fib_dn_a) <= tol)
                conf_sell = (abs(s_fib_up - l_fib_up) <= tol or abs(s_fib_up - l_fib_up_a) <= tol
                             or abs(s_fib_up_a - l_fib_up) <= tol or abs(s_fib_up_a - l_fib_up_a) <= tol)
                buy_zone = (s_fib_dn + l_fib_dn) / 2.0               # literal 0.618 pair (ruling #2)
                sell_zone = (s_fib_up + l_fib_up) / 2.0

                body = abs(c - o)
                lower_wick = min(c, o) - l
                upper_wick = h - max(c, o)
                bull_pin = lower_wick > body * 1.5 and c > o
                bear_pin = upper_wick > body * 1.5 and c < o
                bull_engulf = (c > o and self._prev_close < self._prev_open
                               and c > self._prev_open and o < self._prev_close)
                bear_engulf = (c < o and self._prev_close > self._prev_open
                               and c < self._prev_open and o > self._prev_close)

                touched_buy = (l <= buy_zone + tol) and (l >= buy_zone - short_range * 0.3)
                touched_sell = (h >= sell_zone - tol) and (h <= sell_zone + short_range * 0.3)

                long_target = self._short_high
                short_target = self._short_low
                long_stop = buy_zone - atr_val * self.stop_atr_mult
                short_stop = sell_zone + atr_val * self.stop_atr_mult

                flat = self._pos.is_flat()
                long_sig = (conf_buy and touched_buy and (bull_pin or bull_engulf)
                            and long_target > c and flat)               # ruling #3 target beyond entry
                short_sig = (conf_sell and touched_sell and (bear_pin or bear_engulf)
                             and short_target < c and flat)

                if long_sig:
                    result = Signal(direction="long", stop=long_stop, target=long_target)
                    self._pos.register_entry("long", c, long_stop, long_target, atr_val)
                elif short_sig:
                    result = Signal(direction="short", stop=short_stop, target=short_target)
                    self._pos.register_entry("short", c, short_stop, short_target, atr_val)

        self._prev_open = o
        self._prev_close = c
        return result
