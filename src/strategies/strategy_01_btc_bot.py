"""
Strategy 01 -- "BTC bot" by RafaelZioni. Consumes ONLY BarContext.

Per specs/strategy_01_spec.md (final, rulings A/B/C applied):
- Long: smoothed-RSI oscillator cc = (vrsi + 5*(vrsi-pp) + pp)/2 crosses above 0,
  vrsi = RSI(close,21), pp = EMA(vrsi,21). Ruling A: replicate the 0-threshold as-is.
- Short: close[1] crosses above weekly R3 pivot (fade). Ruling B: replicate as
  written. Weekly pivots use the LAST FULLY-CLOSED week only (non-repainting
  translation from Phase 1 Section 5) -- tracked incrementally via ISO week
  boundaries observed through BarContext, never a raw-bars weekly resample.
- Ruling C: both directions enabled (no long-only gate).
- Native stop: 15% of decision-price (close), tighter-of against fallback ATR
  is handled by the engine.
"""

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingEMA, StreamingRSI, is_nan

STOP_PCT = 0.15


class BtcBotRafaelZioni(Strategy):
    name = "btc_bot_rafaelzioni"
    variant = "base"

    def __init__(self):
        self._rsi = StreamingRSI(21)
        self._ema_rsi = StreamingEMA(21)
        self._prev_cc = None
        self._prev_r3 = None

        self._current_week_key = None
        self._current_week_high = None
        self._current_week_low = None
        self._current_week_close = None
        self._last_week_high = None
        self._last_week_low = None
        self._last_week_close = None

    def _update_weekly_pivot(self, context):
        ts = context.timestamp
        iso = ts.isocalendar()
        week_key = (iso[0], iso[1])

        if self._current_week_key is None:
            self._current_week_key = week_key
            self._current_week_high = context.high
            self._current_week_low = context.low
        elif week_key != self._current_week_key:
            self._last_week_high = self._current_week_high
            self._last_week_low = self._current_week_low
            self._last_week_close = self._current_week_close
            self._current_week_key = week_key
            self._current_week_high = context.high
            self._current_week_low = context.low
        else:
            self._current_week_high = max(self._current_week_high, context.high)
            self._current_week_low = min(self._current_week_low, context.low)

        self._current_week_close = context.close

    def on_bar(self, context):
        self._update_weekly_pivot(context)

        vrsi = self._rsi.update(context.close)
        if is_nan(vrsi):
            self._prev_cc = None
            return None

        pp = self._ema_rsi.update(vrsi)
        d = (vrsi - pp) * 5
        cc = (vrsi + d + pp) / 2

        r3 = None
        if self._last_week_high is not None:
            ph = self._last_week_high
            pl = self._last_week_low
            pc = self._last_week_close
            pivot_pp = (ph + pl + pc) / 3
            r3 = ph + 2 * (pivot_pp - pl)

        signal = None

        if self._prev_cc is not None and self._prev_cc <= 0 < cc:
            signal = Signal(direction="long", stop=context.close * (1 - STOP_PCT))

        if signal is None and r3 is not None and self._prev_r3 is not None:
            closes = context.closes(3)
            if len(closes) >= 3:
                close_2 = closes[-3]
                close_1 = closes[-2]
                if close_2 <= self._prev_r3 and close_1 > r3:
                    signal = Signal(direction="short", stop=context.close * (1 + STOP_PCT))

        self._prev_cc = cc
        if r3 is not None:
            self._prev_r3 = r3

        return signal
