"""
Strategy 04 -- Smart Money Concepts [LuxAlgo], swing tier only. Consumes ONLY
BarContext.

Per specs/strategy_04_spec.md (final, ruling D): base entry = SWING-tier
(lookback 50) structure break only -- a confirmed swing pivot high/low crossed
by close. Internal tier (size=5), order-block mitigation, and FVG are Phase-7
variants, not implemented here.

Implementation note (documented simplification): the original 848-line script's
`leg()`/pivot-confirmation machinery is approximated here with the standard
fractal pivot definition -- a bar is a confirmed swing high/low once `size`
bars have elapsed on both sides of it (i.e. it is the max/min over a
`2*size+1`-bar window). This matches the spec's own description of the
behavior ("a pivot is confirmed with a size-bar lag") without reverse-engineering
the exact internal UDT bookkeeping, which is not needed once BOS and CHoCH are
both traded as the same event (ruling D: "trade both; same event, labeled by
prior trend").

One-shot per pivot level (matches spec ambiguity #14, resolved as "replicate
exactly as coded"): once a given swing level is crossed, it will not fire again
until a new swing pivot replaces it.
"""

from src.engine.strategy import Signal, Strategy

SWING_SIZE = 50


class SmartMoneyConceptsSwing(Strategy):
    name = "smart_money_concepts_luxalgo"
    variant = "base"

    def __init__(self):
        self._swing_high_level = None
        self._swing_high_crossed = True
        self._swing_low_level = None
        self._swing_low_crossed = True

    def on_bar(self, context):
        size = SWING_SIZE
        window = 2 * size + 1
        highs = context.highs(window)
        lows = context.lows(window)

        if len(highs) == window:
            candidate_high = highs[size]
            if candidate_high == highs.max():
                self._swing_high_level = candidate_high
                self._swing_high_crossed = False
            candidate_low = lows[size]
            if candidate_low == lows.min():
                self._swing_low_level = candidate_low
                self._swing_low_crossed = False

        signal = None
        closes = context.closes(2)
        if len(closes) == 2:
            prev_close = closes[-2]
            close = closes[-1]

            if (self._swing_high_level is not None and not self._swing_high_crossed
                    and prev_close <= self._swing_high_level < close):
                signal = Signal(direction="long")
                self._swing_high_crossed = True
            elif (self._swing_low_level is not None and not self._swing_low_crossed
                    and prev_close >= self._swing_low_level > close):
                signal = Signal(direction="short")
                self._swing_low_crossed = True

        return signal
