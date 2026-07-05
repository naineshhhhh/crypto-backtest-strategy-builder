"""
Strategy 03 -- Megalodon Fib range-position oscillator. Consumes ONLY BarContext.

Per specs/strategy_03_spec.md (final): base entry = edge-triggered crossing into
the buy (<=-61.8) or sell (>=-38.2) zone of `total_daily`. Ruling 1 (bug):
the buy-zone threshold uses the AS-CODED `0.618/100` asymmetry (not "fixed" to
0.618) -- replicated exactly, logged as a suspected bug. No native stop
(fallback only). Ruling E: coded parameters (364-bar sweep, bar-count based)
reused unmodified across all timeframes.

Warmup: requires 365 bars of context (context.highs(365)/lows(365)) before the
oscillator is well-defined, matching the original `bar_index >= 365` guard.
"""

from src.engine.strategy import Signal, Strategy

BUY_BELOW = -61.8
SELL_ABOVE = -38.2
WINDOW = 365


def _calculate_fib(context):
    highs = context.highs(WINDOW)
    lows = context.lows(WINDOW)
    if len(highs) < WINDOW:
        return float("nan")

    close = context.close
    total = 0.0
    count = 0

    for lookback in range(WINDOW - 1, 5, -1):
        count += 1
        fib_max = highs[-lookback:].max()
        fib_min = lows[-lookback:].min()
        diff = fib_max - fib_min
        if diff == 0:
            score = 50000.0
        elif close >= fib_max - 0.382 * diff:
            sell_618 = fib_max - diff * 0.382
            score = (((close - sell_618) / diff * 100) * 2617.801 + 100000) / 2
        elif close <= fib_max - (0.618 / 100) * diff:
            buy_618 = fib_max - diff * 0.618
            score = (((buy_618 - close) / diff * 100) * -2617.801 + 100000) / 2
        else:
            score = 50000.0
        total += score

    avg_total = total / (count * 1000)
    return (100 - avg_total) * -1


def _zone(value):
    if value <= BUY_BELOW:
        return "buy"
    if value >= SELL_ABOVE:
        return "sell"
    return "neutral"


class MegalodonFibOscillator(Strategy):
    name = "megalodon"
    variant = "base"

    def __init__(self):
        self._prev_zone = None

    def on_bar(self, context):
        value = _calculate_fib(context)
        if value != value:
            return None

        zone = _zone(value)
        signal = None
        if self._prev_zone is not None and zone != self._prev_zone:
            if zone == "buy":
                signal = Signal(direction="long")
            elif zone == "sell":
                signal = Signal(direction="short")

        self._prev_zone = zone
        return signal
