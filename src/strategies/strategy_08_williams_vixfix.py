"""
Strategy 08 -- Williams Vix Fix (CM_Williams_Vix_Fix). Consumes ONLY BarContext.

Per specs/strategy_08_spec.md (final): base entry = the `col` green-bar
condition exactly as coded (wvf >= upperBand OR wvf >= rangeHigh), used as a
level/state trigger (not an edge/transition variant). Long-only by construction
-- no short signal is derivable from this indicator. No native stop (fallback
only). Ruling F: mark-price feed (already the engine-wide default).
"""

from collections import deque

from src.engine.strategy import Signal, Strategy

PD = 22
BBL = 20
MULT = 2.0
LB = 50
PH = 0.85


class WilliamsVixFix(Strategy):
    name = "williams_vix_fix"
    variant = "base"

    def __init__(self):
        self._wvf_history = deque(maxlen=LB)

    def on_bar(self, context):
        closes = context.closes(PD)
        if len(closes) < PD:
            return None

        highest_close = closes.max()
        low = context.low
        wvf = ((highest_close - low) / highest_close) * 100

        self._wvf_history.append(wvf)
        if len(self._wvf_history) < LB:
            return None

        history = list(self._wvf_history)
        bb_window = history[-BBL:]
        mean_bb = sum(bb_window) / BBL
        variance = sum((v - mean_bb) ** 2 for v in bb_window) / BBL
        std_bb = variance ** 0.5
        upper_band = mean_bb + MULT * std_bb

        range_high = max(history) * PH

        if wvf >= upper_band or wvf >= range_high:
            return Signal(direction="long")
        return None
