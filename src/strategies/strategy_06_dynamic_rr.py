"""
Strategy 06 -- "Dynamic R:R Strategy - BTC 15m Optimized". Consumes ONLY
BarContext.

Per specs/strategy_06_spec.md (final): longSignal/shortSignal (EMA20/50 cross +
EMA200 trend filter + RSI14 60/40 threshold) are the base entries. Base exit is
opposite signal OR fallback stop ONLY -- the script's own planned ATR/swing
stop is a Phase-7 variant, not native for the base case (per ruling), so no
`stop=` is passed on the Signal here. Ruling E: coded params (20/50/200, 60/40,
14) reused unmodified across all timeframes despite the "15m Optimized" label.
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingEMA, StreamingRSI, is_nan

RSI_OVERBOUGHT = 60
RSI_OVERSOLD = 40


class DynamicRRSignalGenerator(Strategy):
    name = "dynamic_rr_btc15m"
    variant = "base"

    def __init__(self):
        self._ema_fast = StreamingEMA(20)
        self._ema_slow = StreamingEMA(50)
        self._ema_trend = StreamingEMA(200)
        self._rsi = StreamingRSI(14)
        self._prev_fast = None
        self._prev_slow = None

    def on_bar(self, context):
        close = context.close
        fast = self._ema_fast.update(close)
        slow = self._ema_slow.update(close)
        trend = self._ema_trend.update(close)
        rsi = self._rsi.update(close)

        signal = None
        if self._prev_fast is not None and not is_nan(rsi):
            if self._prev_fast <= self._prev_slow and fast > slow and close > trend and rsi > RSI_OVERBOUGHT:
                signal = Signal(direction="long")
            elif self._prev_fast >= self._prev_slow and fast < slow and close < trend and rsi < RSI_OVERSOLD:
                signal = Signal(direction="short")

        self._prev_fast = fast
        self._prev_slow = slow
        return signal
