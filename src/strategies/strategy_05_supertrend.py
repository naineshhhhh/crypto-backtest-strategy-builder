"""
Strategy 05 -- Supertrend (ATR trend-follow). Consumes ONLY BarContext.

Per specs/strategy_05_spec.md (final): buySignal/sellSignal (trend flip) are
the base entries; opposite signal both closes and reverses (stop-and-reverse,
per the resolved ambiguity). Defaults per spec: ATR period 10 (Wilder),
multiplier 3.0, source hl2. No native stop (fallback only).
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingWilderRMA, is_nan

PERIOD = 10
MULTIPLIER = 3.0


class Supertrend(Strategy):
    name = "supertrend"
    variant = "base"

    def __init__(self):
        self._atr = StreamingWilderRMA(PERIOD)
        self._prev_close = None
        self._up = None
        self._dn = None
        self._trend = 1
        self._prev_trend = None

    def on_bar(self, context):
        high = context.high
        low = context.low
        close = context.close
        src = (high + low) / 2

        if self._prev_close is None:
            tr = high - low
        else:
            tr = max(high - low, abs(high - self._prev_close), abs(low - self._prev_close))
        atr = self._atr.update(tr)

        if is_nan(atr):
            self._prev_close = close
            return None

        raw_up = src - MULTIPLIER * atr
        raw_dn = src + MULTIPLIER * atr

        up1 = self._up if self._up is not None else raw_up
        dn1 = self._dn if self._dn is not None else raw_dn

        if self._prev_close is not None and self._prev_close > up1:
            up = max(raw_up, up1)
        else:
            up = raw_up

        if self._prev_close is not None and self._prev_close < dn1:
            dn = min(raw_dn, dn1)
        else:
            dn = raw_dn

        trend = self._trend
        if trend == -1 and close > dn1:
            trend = 1
        elif trend == 1 and close < up1:
            trend = -1

        signal = None
        if self._prev_trend is not None:
            if trend == 1 and self._prev_trend == -1:
                signal = Signal(direction="long")
            elif trend == -1 and self._prev_trend == 1:
                signal = Signal(direction="short")

        self._up = up
        self._dn = dn
        self._prev_trend = trend
        self._trend = trend
        self._prev_close = close

        return signal
