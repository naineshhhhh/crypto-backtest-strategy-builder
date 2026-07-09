"""
Phase 8 -- Session Edge Strategy. Consumes ONLY BarContext.

Simplest possible rule-based strategy built directly from the two VALIDATED
session edges in reports/conditional_edges.md:
  - Sydney/Tokyo overlap: 00:00-06:00 UTC (dynamic_rr_btc15m's edge)
  - London/NewYork overlap: 13:00-16:00 UTC (smart_money_concepts_luxalgo's edge)

Entry: EMA(9)/EMA(20) crossover -- long on cross above, short on cross below --
but the crossover is only ever ACTED ON if the current bar's timestamp falls in
one of the two windows above. Crossovers outside those windows are not queued
or remembered; they simply produce no signal. That's the entire entry rule:
one crossover, one hard session gate, nothing else.

Exit: opposite EMA cross (subject to the same session gate, see note below) OR
the engine's fallback stop (2xATR(14) -- exactly the "2xATR stop" called for).
No native stop is set; the fallback is the only stop this strategy ever uses.

Design note on the session gate applying to exits too: the Strategy interface
returns a single optional Signal per bar, and an opposite-direction Signal is
what the engine interprets as "close the existing position" (the Phase 1
convention used by all 8 original strategies). There is no separate
"close-only" signal in the interface. Given that, gating the exit-via-opposite-
cross to the same two windows (rather than letting it fire at any hour) is the
only interface-compatible way to keep the entry gate hard without inventing new
engine mechanics. In practice this means a position can sit open for many bars
between valid windows, protected only by the fallback ATR stop -- a deliberate,
documented simplicity trade-off, not an oversight.
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingEMA

FAST_PERIOD = 9
SLOW_PERIOD = 20


def in_session(ts):
    hour = ts.hour
    return (0 <= hour < 6) or (13 <= hour < 16)


class SessionEdgeStrategy(Strategy):
    name = "session_edge"
    variant = "base"

    def __init__(self):
        self._ema_fast = StreamingEMA(FAST_PERIOD)
        self._ema_slow = StreamingEMA(SLOW_PERIOD)
        self._prev_fast = None
        self._prev_slow = None

    def on_bar(self, context):
        close = context.close
        fast = self._ema_fast.update(close)
        slow = self._ema_slow.update(close)

        signal = None
        if self._prev_fast is not None and in_session(context.timestamp):
            if self._prev_fast <= self._prev_slow and fast > slow:
                signal = Signal(direction="long")
            elif self._prev_fast >= self._prev_slow and fast < slow:
                signal = Signal(direction="short")

        self._prev_fast = fast
        self._prev_slow = slow
        return signal
