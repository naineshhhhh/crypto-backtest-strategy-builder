"""
Shared streaming indicator primitives for strategy modules.

Strategies may consume ONLY BarContext (per the Phase 3 hard rule) -- they never
see a raw bars DataFrame. That means indicators cannot be vectorized once over
the whole series the way the engine's own fallback ATR is; each strategy must
compute its own indicators bar-by-bar, from context.close/high/low alone.

These classes hold O(1) running state (one previous value, or a small seed
buffer) and update incrementally each bar -- mirroring exactly how Pine's own
ta.ema/ta.rsi/ta.atr execute (recursive, one bar at a time). This is both exact
(no finite-window approximation of an infinite recursive filter) and efficient
(O(1) amortized per bar, O(n) total, instead of O(window) per bar).

Reconciled against the vectorized, known-answer-tested functions in
src/engine/indicators.py -- see tests/test_streaming_indicators_match_vectorized.py.
"""

import numpy as np


class StreamingEMA:
    def __init__(self, period):
        self.alpha = 2.0 / (period + 1)
        self.value = None

    def update(self, price):
        if self.value is None:
            self.value = price
        else:
            self.value = self.alpha * price + (1 - self.alpha) * self.value
        return self.value


class StreamingWilderRMA:
    def __init__(self, period):
        self.period = period
        self._buffer = []
        self.value = None

    def update(self, x):
        if self.value is not None:
            self.value = (self.value * (self.period - 1) + x) / self.period
            return self.value
        self._buffer.append(x)
        if len(self._buffer) == self.period:
            self.value = sum(self._buffer) / self.period
            return self.value
        return float("nan")


class StreamingRSI:
    def __init__(self, period):
        self.period = period
        self._prev_close = None
        self.avg_gain = StreamingWilderRMA(period)
        self.avg_loss = StreamingWilderRMA(period)

    def update(self, close):
        if self._prev_close is None:
            self._prev_close = close
            return float("nan")
        delta = close - self._prev_close
        self._prev_close = close
        gain = max(delta, 0.0)
        loss = max(-delta, 0.0)
        ag = self.avg_gain.update(gain)
        al = self.avg_loss.update(loss)
        if ag != ag or al != al:
            return float("nan")
        if al == 0 and ag == 0:
            return 50.0
        if al == 0:
            return 100.0
        rs = ag / al
        return 100 - 100 / (1 + rs)


class StreamingATR:
    def __init__(self, period):
        self.period = period
        self._prev_close = None
        self._rma = StreamingWilderRMA(period)

    def update(self, high, low, close):
        if self._prev_close is None:
            tr = high - low
        else:
            tr = max(high - low, abs(high - self._prev_close), abs(low - self._prev_close))
        self._prev_close = close
        return self._rma.update(tr)


def linreg(values, length):
    x = np.arange(length, dtype=float)
    y = np.asarray(values[-length:], dtype=float)
    x_mean = x.mean()
    y_mean = y.mean()
    denom = ((x - x_mean) ** 2).sum()
    slope = ((x - x_mean) * (y - y_mean)).sum() / denom
    intercept = y_mean - slope * x_mean
    return intercept + slope * (length - 1)


def is_nan(x):
    return x != x
