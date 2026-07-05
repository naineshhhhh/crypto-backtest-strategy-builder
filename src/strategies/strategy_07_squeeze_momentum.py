"""
Strategy 07 -- Squeeze Momentum [LazyBear]. Consumes ONLY BarContext.

Per specs/strategy_07_spec.md (final): base entry = squeeze-release transition
(sqzOff true this bar, sqzOn prior bar) gated by momentum (`val`) sign. Ruling
(bug): the Bollinger Band deviation uses `multKC` (1.5), NOT the declared but
dead `mult` (2.0) input -- replicated exactly as coded, logged as a suspected
bug. No native stop (fallback only).
"""

import numpy as np

from src.engine.strategy import Signal, Strategy
from src.strategies.common import linreg

LENGTH = 20
MULT_KC = 1.5


class SqueezeMomentumLazyBear(Strategy):
    name = "squeeze_momentum_lazybear"
    variant = "base"

    def __init__(self):
        self._prev_sqz_on = None

    def on_bar(self, context):
        n = LENGTH
        closes = context.closes(n)
        highs = context.highs(n)
        lows = context.lows(n)
        if len(closes) < n:
            return None

        basis = closes.mean()
        dev = MULT_KC * closes.std(ddof=0)
        upper_bb = basis + dev
        lower_bb = basis - dev

        closes_ext = context.closes(n + 1)
        highs_ext = context.highs(n + 1)
        lows_ext = context.lows(n + 1)
        if len(closes_ext) < n + 1:
            return None
        tr = np.maximum.reduce([
            highs_ext[1:] - lows_ext[1:],
            np.abs(highs_ext[1:] - closes_ext[:-1]),
            np.abs(lows_ext[1:] - closes_ext[:-1]),
        ])
        rangema = tr[-n:].mean()
        ma = closes.mean()
        upper_kc = ma + rangema * MULT_KC
        lower_kc = ma - rangema * MULT_KC

        sqz_on = lower_bb > lower_kc and upper_bb < upper_kc
        sqz_off = lower_bb < lower_kc and upper_bb > upper_kc

        donchian_mid = (highs.max() + lows.min()) / 2
        reference = (donchian_mid + closes.mean()) / 2
        demeaned = closes - reference
        val = linreg(demeaned, n)

        signal = None
        if self._prev_sqz_on and sqz_off:
            if val > 0:
                signal = Signal(direction="long")
            elif val < 0:
                signal = Signal(direction="short")

        self._prev_sqz_on = sqz_on
        return signal
