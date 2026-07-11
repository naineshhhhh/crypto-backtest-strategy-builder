"""
Strategy 09 -- 20 / 200 SMA Trend Bot. Consumes ONLY BarContext.

Per specs/strategy_09_spec.md. A fast/slow SMA (20/200) trend follower: after a
fast-vs-slow cross it "arms" in that direction, then enters on one of three entry
triggers, always flat-before-re-entry (pyramiding=0). Each position carries a
take-profit (raw price points) and a native stop from one of three modes; the
native stop feeds the engine's tighter-of 2xATR(14) sizing.

Supports all 3 entry-modes x 3 stop-modes via constructor params (see `variant`).
Baseline (Pine defaults) = "trend_pullback" + "opposing_candle".

Flat-before-re-entry: the engine is stop-and-reverse on an opposite signal, so to
honor the script's 1-at-a-time gate this strategy SELF-TRACKS its position and
suppresses every entry while in-position (the engine therefore never sees an
opposite signal to flip on). Because it gets no exit callback, it reconstructs the
engine's exit (fill=next open; stop distance = tighter-of(|close-nativeStop|,
2xATR14) re-anchored to fill; stop checked before target) to learn when it is flat.
"""

from collections import deque

from src.engine.strategy import Signal, Strategy
from src.strategies.common import StreamingATR

ATR_PERIOD = 14
ATR_MULT = 2.0   # matches config/backtest.yaml fallback_stop.mult and engine atr_mult

_ENTRY_MODES = ("original_cross", "trend_pullback", "relaxed")
_STOP_MODES = ("opposing_candle", "fixed", "swing")
_DIRECTIONS = ("both", "buy_only", "sell_only")
_ENTRY_SLUG = {"original_cross": "original", "trend_pullback": "pullback", "relaxed": "relaxed"}
_STOP_SLUG = {"opposing_candle": "opposing", "fixed": "fixed", "swing": "swing"}


class Sma20_200Trend(Strategy):
    name = "sma_20_200_trend"

    def __init__(self, entry_mode="trend_pullback", stop_mode="opposing_candle",
                 trade_direction="both", fast_length=20, slow_length=200,
                 entry_window_bars=100, take_profit_points=100.0, fixed_stop_points=30.0,
                 stop_buffer_points=1.0, opposing_lookback=300, swing_lookback=10,
                 use_opposing_wick=True, use_slope_filter=False, slope_lookback=5,
                 use_candle_color_filter=False, use_distance_filter=False,
                 max_distance_from_20=50.0):
        if entry_mode not in _ENTRY_MODES:
            raise ValueError(f"entry_mode must be one of {_ENTRY_MODES}, got {entry_mode!r}")
        if stop_mode not in _STOP_MODES:
            raise ValueError(f"stop_mode must be one of {_STOP_MODES}, got {stop_mode!r}")
        if trade_direction not in _DIRECTIONS:
            raise ValueError(f"trade_direction must be one of {_DIRECTIONS}, got {trade_direction!r}")

        self.entry_mode = entry_mode
        self.stop_mode = stop_mode
        self.variant = f"{_ENTRY_SLUG[entry_mode]}__{_STOP_SLUG[stop_mode]}"
        self.allow_long = trade_direction in ("both", "buy_only")
        self.allow_short = trade_direction in ("both", "sell_only")

        self.fast_length = fast_length
        self.slow_length = slow_length
        self.entry_window_bars = entry_window_bars
        self.take_profit_points = take_profit_points
        self.fixed_stop_points = fixed_stop_points
        self.stop_buffer_points = stop_buffer_points
        self.opposing_lookback = opposing_lookback
        self.swing_lookback = swing_lookback
        self.use_opposing_wick = use_opposing_wick
        self.use_slope_filter = use_slope_filter
        self.slope_lookback = slope_lookback
        self.use_candle_color_filter = use_candle_color_filter
        self.use_distance_filter = use_distance_filter
        self.max_distance_from_20 = max_distance_from_20

        # streaming state
        self._ohlc = deque(maxlen=opposing_lookback + 2)       # (open, high, low, close)
        self._slow_hist = deque(maxlen=slope_lookback + 1)     # slowSma[slopeLookback] lookback
        self._atr = StreamingATR(ATR_PERIOD)
        self._prev_fast = None
        self._prev_slow = None
        self._prev_close = None
        self._long_armed = False
        self._short_armed = False
        self._long_cross_bar = None
        self._short_cross_bar = None
        # position self-tracking / engine-exit reconstruction
        self._position = None          # None | "long" | "short"
        self._await_fill = None        # dict set at signal bar, consumed at fill bar
        self._exit_stop = None
        self._exit_target = None

    # ---- engine-exit reconstruction ------------------------------------------
    def _exit_hit(self, high, low):
        if self._position == "long":
            if low <= self._exit_stop:      # stop checked before target (engine tie-break)
                return True
            if high >= self._exit_target:
                return True
        elif self._position == "short":
            if high >= self._exit_stop:
                return True
            if low <= self._exit_target:
                return True
        return False

    # ---- native stop computation ---------------------------------------------
    def _opposing_stop(self, direction, slow):
        n = 0
        for (o, h, l, c) in reversed(self._ohlc):     # index 0 = current bar (barssince=0)
            if n > self.opposing_lookback:
                break
            if direction == "long" and c < o and c < slow:
                raw = l if self.use_opposing_wick else min(o, c)
                return raw - self.stop_buffer_points
            if direction == "short" and c > o and c > slow:
                raw = h if self.use_opposing_wick else max(o, c)
                return raw + self.stop_buffer_points
            n += 1
        return None

    def _native_stop(self, direction, c, slow, context):
        if self.stop_mode == "opposing_candle":
            stop = self._opposing_stop(direction, slow)
        elif self.stop_mode == "fixed":
            stop = c - self.fixed_stop_points if direction == "long" else c + self.fixed_stop_points
        else:  # swing
            if direction == "long":
                stop = context.lows(self.swing_lookback).min() - self.stop_buffer_points
            else:
                stop = context.highs(self.swing_lookback).max() + self.stop_buffer_points
        # Pine finalStop fallback: use fixed stop if selected is na / not beyond close
        ok = stop is not None and (stop < c if direction == "long" else stop > c)
        if not ok:
            stop = c - self.fixed_stop_points if direction == "long" else c + self.fixed_stop_points
        return stop

    def on_bar(self, context):
        o, h, l, c, i = context.open, context.high, context.low, context.close, context.i
        atr_val = self._atr.update(h, l, c)   # every bar, to stay in sync with engine ATR
        self._ohlc.append((o, h, l, c))

        # --- position / engine-exit reconstruction (before any new entry) ---
        if self._await_fill is not None:
            pend = self._await_fill
            self._await_fill = None
            fill = o                       # engine fills at THIS bar's open
            dist = abs(pend["decision_close"] - pend["native_stop"])
            atrd = pend["atr"]
            if atrd == atrd:               # not NaN
                dist = min(dist, ATR_MULT * atrd)
            if pend["direction"] == "long":
                self._exit_stop = fill - dist
                self._exit_target = fill + pend["target_dist"]
            else:
                self._exit_stop = fill + dist
                self._exit_target = fill - pend["target_dist"]
            self._position = pend["direction"]
            if self._exit_hit(h, l):       # engine also tests exit on the fill bar
                self._position = None
        elif self._position is not None:
            if self._exit_hit(h, l):
                self._position = None

        # --- SMAs (need slow_length closes) ---
        closes_slow = context.closes(self.slow_length)
        if len(closes_slow) < self.slow_length:
            self._prev_close = c
            return None
        fast = float(context.closes(self.fast_length).mean())
        slow = float(closes_slow.mean())
        self._slow_hist.append(slow)

        # --- crosses (Pine crossover/crossunder semantics) ---
        have_prev = self._prev_fast is not None
        bull_cross = have_prev and self._prev_fast <= self._prev_slow and fast > slow
        bear_cross = have_prev and self._prev_fast >= self._prev_slow and fast < slow

        if bull_cross:
            self._long_armed = True
            self._short_armed = False
            self._long_cross_bar = i
        if bear_cross:
            self._short_armed = True
            self._long_armed = False
            self._short_cross_bar = i

        long_window = (self._long_armed and self._long_cross_bar is not None
                       and i - self._long_cross_bar <= self.entry_window_bars)
        short_window = (self._short_armed and self._short_cross_bar is not None
                        and i - self._short_cross_bar <= self.entry_window_bars)

        fast_above = fast > slow
        fast_below = fast < slow
        close_above = c > fast
        close_below = c < fast
        pull_long = have_prev and self._prev_close is not None and self._prev_close <= self._prev_fast and c > fast
        pull_short = have_prev and self._prev_close is not None and self._prev_close >= self._prev_fast and c < fast

        if self.entry_mode == "original_cross":
            base_long = long_window and close_above
            base_short = short_window and close_below
        elif self.entry_mode == "trend_pullback":
            base_long = fast_above and pull_long
            base_short = fast_below and pull_short
        else:  # relaxed
            base_long = fast_above and close_above
            base_short = fast_below and close_below

        # --- optional filters (default OFF) ---
        slope_past = self._slow_hist[0] if len(self._slow_hist) > self.slope_lookback else None
        slope_rising = slope_past is not None and slow > slope_past
        slope_falling = slope_past is not None and slow < slope_past
        long_slope_ok = slope_rising if self.use_slope_filter else True
        short_slope_ok = slope_falling if self.use_slope_filter else True
        long_candle_ok = (c > o) if self.use_candle_color_filter else True
        short_candle_ok = (c < o) if self.use_candle_color_filter else True
        distance_ok = (abs(c - fast) <= self.max_distance_from_20) if self.use_distance_filter else True

        flat = self._position is None
        long_signal = self.allow_long and base_long and long_slope_ok and long_candle_ok and distance_ok and flat
        short_signal = self.allow_short and base_short and short_slope_ok and short_candle_ok and distance_ok and flat

        result = None
        if long_signal:
            stop = self._native_stop("long", c, slow, context)
            result = Signal(direction="long", stop=stop, target=c + self.take_profit_points)
            self._long_armed = False
            self._await_fill = {"direction": "long", "decision_close": c, "native_stop": stop,
                                "target_dist": self.take_profit_points, "atr": atr_val}
        elif short_signal:
            stop = self._native_stop("short", c, slow, context)
            result = Signal(direction="short", stop=stop, target=c - self.take_profit_points)
            self._short_armed = False
            self._await_fill = {"direction": "short", "decision_close": c, "native_stop": stop,
                                "target_dist": self.take_profit_points, "atr": atr_val}

        self._prev_fast = fast
        self._prev_slow = slow
        self._prev_close = c
        return result
