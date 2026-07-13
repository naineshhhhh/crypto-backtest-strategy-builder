import numpy as np
import pandas as pd

from src.engine import costs, sizing
from src.engine.indicators import atr_wilder
from src.engine.sessions import is_event_day, month_start_end_flags, session_for_timestamp


class BarContext:
    """Read-only, index-bounded view of bars 0..i. Structurally cannot see bar i+1 or later."""

    def __init__(self, arrays, timestamps, i):
        self._arrays = arrays
        self._timestamps = timestamps
        self.i = i

    @property
    def timestamp(self):
        return self._timestamps[self.i]

    @property
    def open(self):
        return self._arrays["open"][self.i]

    @property
    def high(self):
        return self._arrays["high"][self.i]

    @property
    def low(self):
        return self._arrays["low"][self.i]

    @property
    def close(self):
        return self._arrays["close"][self.i]

    def closes(self, n):
        start = max(0, self.i - n + 1)
        return self._arrays["close"][start:self.i + 1]

    def highs(self, n):
        start = max(0, self.i - n + 1)
        return self._arrays["high"][start:self.i + 1]

    def lows(self, n):
        start = max(0, self.i - n + 1)
        return self._arrays["low"][start:self.i + 1]


class Position:
    def __init__(self, direction, entry_ts, entry_idx, entry_px, qty, stop_price, stop_source,
                 equity_at_entry, notional_cap_at_entry, cap_binding, target_price=None):
        self.direction = direction
        self.entry_ts = entry_ts
        self.entry_idx = entry_idx
        self.entry_px = entry_px
        self.qty = qty
        self.stop_price = stop_price
        self.stop_source = stop_source
        self.equity_at_entry = equity_at_entry
        self.notional_cap_at_entry = notional_cap_at_entry
        self.cap_binding = cap_binding
        self.target_price = target_price
        self.mfe = 0.0
        self.mae = 0.0
        self.fees_paid = 0.0
        self.funding_paid = 0.0

    def update_excursion(self, high, low):
        if self.direction == "long":
            fav = (high - self.entry_px) * self.qty
            adv = (low - self.entry_px) * self.qty
        else:
            fav = (self.entry_px - low) * self.qty
            adv = (self.entry_px - high) * self.qty
        self.mfe = max(self.mfe, fav)
        self.mae = min(self.mae, adv)

    def unrealized_pnl(self, price):
        if self.direction == "long":
            return (price - self.entry_px) * self.qty
        return (self.entry_px - price) * self.qty


class BacktestEngine:
    def __init__(self, strategy, bars, symbol, timeframe, funding=None,
                 sessions_config=None, events=None,
                 sizing_mode="fixed_scaled", risk_usd=50.0, risk_pct_equity=0.05,
                 notional_cap=6250.0, notional_cap_pct=0.25, leverage=25.0,
                 atr_period=14, atr_mult=2.0,
                 taker_fee_pct=0.0005, slippage_bps=0.0, is_oos_split=0.7,
                 initial_capital=1000.0, max_concurrent_positions=1,
                 oos_equity_reset=False,
                 notional_pct_of_equity=0.01, disable_fallback_stop=False):
        self.strategy = strategy
        self.bars = bars
        self.symbol = symbol
        self.timeframe = timeframe
        self.funding = funding if funding is not None else pd.DataFrame({"rate": []}, index=pd.DatetimeIndex([], tz="UTC"))
        self.sessions_config = sessions_config or {}
        self.events = events or []
        self.sizing_mode = sizing_mode
        self.risk_usd = risk_usd
        self.risk_pct_equity = risk_pct_equity
        self.notional_cap = notional_cap
        self.notional_cap_pct = notional_cap_pct
        self.leverage = leverage
        self.atr_mult = atr_mult
        self.taker_fee_pct = taker_fee_pct
        self.slippage_bps = slippage_bps
        self.initial_capital = initial_capital
        self.max_concurrent_positions = max_concurrent_positions
        self.oos_equity_reset = oos_equity_reset
        self.notional_pct_of_equity = notional_pct_of_equity
        self.disable_fallback_stop = disable_fallback_stop
        self.skipped_entries = []

        n = len(bars)
        self.split_idx = int(n * is_oos_split)

        self.atr = atr_wilder(bars["high"], bars["low"], bars["close"], atr_period).to_numpy()

        self.arrays = {
            "open": bars["open"].to_numpy(),
            "high": bars["high"].to_numpy(),
            "low": bars["low"].to_numpy(),
            "close": bars["close"].to_numpy(),
        }
        self.timestamps = bars.index

        self.open_positions = []
        self.trades = []
        self.liquidated = False

    def _realized_equity(self, i=None):
        # Default: one continuous realized-equity curve over all closed trades.
        # oos_equity_reset=True scopes equity to the CURRENT regime (IS trades while
        # i < split_idx, OOS trades once i >= split_idx), so OOS trading starts fresh
        # at initial_capital instead of inheriting IS's decayed/compounded balance.
        # A trade's regime is its ENTRY side (is_oos_flag = entry_idx >= split_idx).
        if not self.oos_equity_reset or i is None:
            return self.initial_capital + sum(t["pnl_net_all"] for t in self.trades)
        in_oos = i >= self.split_idx
        return self.initial_capital + sum(
            t["pnl_net_all"] for t in self.trades if bool(t["is_oos_flag"]) == in_oos
        )

    def _funding_events_between(self, prev_ts, cur_ts):
        if self.funding.empty:
            return []
        mask = (self.funding.index > prev_ts) & (self.funding.index <= cur_ts)
        return list(self.funding.loc[mask, "rate"].items())

    def _close_position(self, pos, exit_ts, exit_px, exit_type):
        exit_notional = pos.qty * exit_px
        exit_fee = costs.taker_fee(exit_notional, self.taker_fee_pct)
        pos.fees_paid += exit_fee

        if pos.direction == "long":
            pnl_gross = (exit_px - pos.entry_px) * pos.qty
        else:
            pnl_gross = (pos.entry_px - exit_px) * pos.qty

        pnl_net_fees = pnl_gross - pos.fees_paid
        pnl_net_all = pnl_net_fees - pos.funding_paid

        entry_ts = pos.entry_ts
        month_start, month_end = month_start_end_flags(entry_ts)

        self.trades.append({
            "strategy": self.strategy.name,
            "variant": self.strategy.variant,
            "timeframe": self.timeframe,
            "symbol": self.symbol,
            "direction": pos.direction,
            "entry_ts": entry_ts,
            "entry_px": pos.entry_px,
            "exit_ts": exit_ts,
            "exit_px": exit_px,
            "stop": pos.stop_price,
            "qty": pos.qty,
            "notional": pos.qty * pos.entry_px,
            "equity_at_entry": pos.equity_at_entry,
            "notional_cap_at_entry": pos.notional_cap_at_entry,
            "cap_binding": pos.cap_binding,
            "pnl_gross": pnl_gross,
            "pnl_net_fees": pnl_net_fees,
            "pnl_net_all": pnl_net_all,
            "mae": pos.mae,
            "mfe": pos.mfe,
            "session": session_for_timestamp(entry_ts, self.sessions_config),
            "weekday": entry_ts.strftime("%A"),
            "month": entry_ts.strftime("%Y-%m"),
            "month_start_flag": month_start,
            "month_end_flag": month_end,
            "event_day_flag": is_event_day(entry_ts.date().isoformat(), self.events),
            "is_oos_flag": pos.entry_idx >= self.split_idx,
            "exit_type": exit_type,
        })

    def run(self):
        n = len(self.bars)
        pending_entry = None
        pending_signal_exits = []
        prev_ts = self.timestamps[0]

        for i in range(n):
            ts = self.timestamps[i]
            o, h, l, c = self.arrays["open"][i], self.arrays["high"][i], self.arrays["low"][i], self.arrays["close"][i]

            if not self.liquidated:
                if pending_signal_exits:
                    for pos in pending_signal_exits:
                        if pos in self.open_positions:
                            exit_px = costs.apply_slippage(o, pos.direction, "exit", self.slippage_bps)
                            self._close_position(pos, ts, exit_px, "signal")
                    self.open_positions = [p for p in self.open_positions if p not in pending_signal_exits]
                    pending_signal_exits = []

                if pending_entry is not None:
                    if len(self.open_positions) >= self.max_concurrent_positions:
                        self.skipped_entries.append({
                            "ts": ts,
                            "direction": pending_entry["direction"],
                            "reason": "max_concurrent_positions_reached",
                            "open_positions": len(self.open_positions),
                        })
                    else:
                        realized_equity = self._realized_equity(i)
                        if realized_equity <= 0:
                            self.skipped_entries.append({
                                "ts": ts,
                                "direction": pending_entry["direction"],
                                "reason": "equity_floor_breached",
                                "realized_equity": realized_equity,
                            })
                        else:
                            direction = pending_entry["direction"]
                            fill_px = costs.apply_slippage(o, direction, "entry", self.slippage_bps)
                            sized = sizing.resolve_stop_and_size(
                                pending_entry["decision_price"], direction, pending_entry["native_stop"],
                                pending_entry["atr_value"], realized_equity,
                                sizing_mode=self.sizing_mode, risk_usd=self.risk_usd,
                                risk_pct_equity=self.risk_pct_equity, notional_cap=self.notional_cap,
                                notional_cap_pct=self.notional_cap_pct, leverage=self.leverage,
                                atr_mult=self.atr_mult,
                                notional_pct_of_equity=self.notional_pct_of_equity,
                                disable_fallback_stop=self.disable_fallback_stop,
                            )
                            distance = sized["distance"]
                            if distance is None:
                                stop_price = None   # stopless: exits only via target / signal flip
                            else:
                                stop_price = fill_px - distance if direction == "long" else fill_px + distance
                            target_price = None
                            if pending_entry["native_target"] is not None:
                                target_distance = abs(pending_entry["decision_price"] - pending_entry["native_target"])
                                target_price = fill_px + target_distance if direction == "long" else fill_px - target_distance

                            pos = Position(
                                direction, ts, i, fill_px, sized["qty"], stop_price, sized["source"],
                                sized["equity_at_entry"], sized["notional_cap"], sized["cap_binding"],
                                target_price,
                            )
                            entry_fee = costs.taker_fee(pos.qty * fill_px, self.taker_fee_pct)
                            pos.fees_paid += entry_fee
                            self.open_positions.append(pos)
                    pending_entry = None

            for f_ts, rate in self._funding_events_between(prev_ts, ts):
                for pos in self.open_positions:
                    notional = pos.qty * c
                    pos.funding_paid += costs.funding_cost(notional, rate, pos.direction)

            still_open = []
            for pos in self.open_positions:
                exit_type = None
                exit_px = None
                if pos.direction == "long":
                    stop_hit = pos.stop_price is not None and l <= pos.stop_price
                    target_hit = pos.target_price is not None and h >= pos.target_price
                else:
                    stop_hit = pos.stop_price is not None and h >= pos.stop_price
                    target_hit = pos.target_price is not None and l <= pos.target_price

                if stop_hit:
                    exit_type = "native_stop" if pos.stop_source == "native" else "fallback_stop"
                    exit_px = pos.stop_price
                elif target_hit:
                    exit_type = "target"
                    exit_px = pos.target_price

                if exit_type:
                    pos.update_excursion(h, l)
                    self._close_position(pos, ts, exit_px, exit_type)
                else:
                    still_open.append(pos)
            self.open_positions = still_open

            for pos in self.open_positions:
                pos.update_excursion(h, l)

            if self.open_positions:
                unrealized = sum(pos.unrealized_pnl(c) for pos in self.open_positions)
                current_equity = self._realized_equity(i) + unrealized
                if current_equity <= 0:
                    for pos in list(self.open_positions):
                        self._close_position(pos, ts, c, "liquidation")
                    self.open_positions = []
                    self.liquidated = True

            if not self.liquidated and not np.isnan(self.atr[i]) and i + 1 < n:
                context = BarContext(self.arrays, self.timestamps, i)
                signal = self.strategy.on_bar(context)
                if signal is not None:
                    opposite = [p for p in self.open_positions if p.direction != signal.direction]
                    pending_signal_exits.extend(opposite)
                    pending_entry = {
                        "direction": signal.direction,
                        "native_stop": signal.stop,
                        "native_target": signal.target,
                        "decision_price": c,
                        "atr_value": self.atr[i],
                    }

            prev_ts = ts

        for pos in list(self.open_positions):
            self._close_position(pos, self.timestamps[-1], self.arrays["close"][-1], "backtest_end")
        self.open_positions = []

        return self.trades
