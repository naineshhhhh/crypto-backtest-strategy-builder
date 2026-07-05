"""
Strategy 02 -- CM_MacD_Ult_MTF (ChrisMoody custom MACD). Consumes ONLY BarContext.

Per specs/strategy_02_spec.md (final): MACD/signal-line cross is the base entry --
crossover(macd, signal) = long, crossunder(macd, signal) = short. Signal line is
SMA(macd, 9), NOT the conventional EMA (faithfully replicated per spec). Base
case computes MACD directly on the chart timeframe (script's own default,
useCurrentRes=true) -- no HTF re-fetch. No native stop (fallback only).
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingEMA

SIGNAL_LENGTH = 9


class MacdCustomChrisMoody(Strategy):
    name = "macd_custom_chrismoody"
    variant = "base"

    def __init__(self):
        self._ema_fast = StreamingEMA(12)
        self._ema_slow = StreamingEMA(26)
        self._macd_buffer = []
        self._prev_macd = None
        self._prev_signal = None

    def on_bar(self, context):
        fast = self._ema_fast.update(context.close)
        slow = self._ema_slow.update(context.close)
        macd = fast - slow

        self._macd_buffer.append(macd)
        if len(self._macd_buffer) > SIGNAL_LENGTH:
            self._macd_buffer.pop(0)
        if len(self._macd_buffer) < SIGNAL_LENGTH:
            self._prev_macd = macd
            return None

        signal_line = sum(self._macd_buffer) / SIGNAL_LENGTH

        result = None
        if self._prev_macd is not None and self._prev_signal is not None:
            if self._prev_macd <= self._prev_signal and macd > signal_line:
                result = Signal(direction="long")
            elif self._prev_macd >= self._prev_signal and macd < signal_line:
                result = Signal(direction="short")

        self._prev_macd = macd
        self._prev_signal = signal_line
        return result
