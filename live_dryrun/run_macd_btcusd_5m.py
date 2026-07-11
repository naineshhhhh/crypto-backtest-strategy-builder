#!/usr/bin/env python3
"""
run_macd_btcusd_5m.py -- DRY-RUN signal runner for macd_custom, BTCUSD, 5m.

Polls the PUBLIC Delta India candle endpoint (GET /v2/history/candles, no key),
runs the EXACT backtest signal logic (src/strategies/strategy_02_macd_custom) on
each newly closed 5m candle, decides BUY / SELL / no-signal on bar close (no
lookahead), and LOGS the signal. It NEVER places an order.

  * DRY_RUN is HARDCODED True below -- not a config flag, not an env var.
  * This file imports only READ-ONLY helpers (candle fetch, indicators, sizing).
    src/data/delta_client.py exposes fetch functions only -- it has NO order
    endpoint. There is no code path in this file that can place a real order.
  * All sessions (no session filter -- the full 24h day).

Run continuously:   python live_dryrun/run_macd_btcusd_5m.py
Log:                live_dryrun/live_dryrun_signals.jsonl  (one JSON line per signal)
"""
import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.data.delta_client import RESOLUTION_SECONDS, fetch_candles, mark_symbol
from src.engine import sizing
from src.strategies.common import StreamingATR
from src.strategies.strategy_02_macd_custom import MacdCustomChrisMoody

# ------------------------------------------------------------------- SAFETY
DRY_RUN = True  # HARDCODED. Logs signals only. NO order-placement path exists in this file.

# ------------------------------------------------------------------- config
SYMBOL = "BTCUSD"
RESOLUTION = "5m"
PRICE_SERIES = mark_symbol(SYMBOL)      # "MARK:BTCUSD" -- same series the backtest signals on
# fixed_scaled sizing, identical to config/backtest.yaml (for log realism only; no money moves)
CAPITAL = 1000.0
RISK_USD = 50.0
SIZING_MODE = "fixed_scaled"
NOTIONAL_CAP_PCT = 0.25
LEVERAGE = 25.0
ATR_PERIOD = 14
ATR_MULT = 2.0
STEP = RESOLUTION_SECONDS[RESOLUTION]    # 300 s
WARMUP_BARS = 300
LOG_PATH = Path(__file__).resolve().parent / "live_dryrun_signals.jsonl"


class ShimContext:
    """Minimal BarContext stand-in; macd_custom reads only .close."""
    __slots__ = ("close", "high", "low")

    def __init__(self, close, high, low):
        self.close = close
        self.high = high
        self.low = low


class Runner:
    def __init__(self):
        assert DRY_RUN is True, "refusing to run: DRY_RUN must be hardcoded True"
        self.strategy = MacdCustomChrisMoody()
        self.atr = StreamingATR(ATR_PERIOD)
        self.atr_value = float("nan")
        self.n_signals = 0

    def feed(self, bar, log, phase):
        """Update indicators with a CLOSED bar; on a signal, log it (never order)."""
        self.atr_value = self.atr.update(bar["high"], bar["low"], bar["close"])
        sig = self.strategy.on_bar(ShimContext(bar["close"], bar["high"], bar["low"]))
        if sig is None:
            return None
        if log and self.atr_value == self.atr_value:   # ATR warmed up (not NaN)
            self._log_signal(sig, bar, phase)
        return sig

    def _log_signal(self, sig, bar, phase):
        assert DRY_RUN is True     # belt-and-suspenders; this path only writes a log line
        close = bar["close"]
        sized = sizing.resolve_stop_and_size(
            close, sig.direction, None, self.atr_value, CAPITAL,
            sizing_mode=SIZING_MODE, risk_usd=RISK_USD, notional_cap_pct=NOTIONAL_CAP_PCT,
            leverage=LEVERAGE, atr_mult=ATR_MULT)
        distance = sized["distance"]
        stop = close - distance if sig.direction == "long" else close + distance
        ts = datetime.fromtimestamp(bar["time"], tz=timezone.utc).isoformat()
        rec = {
            "dry_run": True, "phase": phase, "timestamp": ts,
            "symbol": SYMBOL, "timeframe": RESOLUTION,
            "signal": "BUY" if sig.direction == "long" else "SELL", "direction": sig.direction,
            "entry_px": round(close, 2), "stop": round(stop, 2),
            "qty": round(sized["qty"], 6), "notional": round(sized["notional_estimate"], 2),
            "stop_distance": round(distance, 2), "atr": round(self.atr_value, 2),
            "sizing_mode": SIZING_MODE, "risk_usd": RISK_USD, "capital": CAPITAL,
            "cap_binding": sized["cap_binding"],
        }
        with open(LOG_PATH, "a") as f:
            f.write(json.dumps(rec) + "\n")
        self.n_signals += 1
        print(f"  {rec['signal']:4s} {ts}  {SYMBOL} {RESOLUTION}  close={close:.2f}  "
              f"stop={stop:.2f}  qty={rec['qty']}  notional={rec['notional']}  dry_run=True")


def _bar(row):
    return {"time": int(row["time"]), "open": float(row["open"]), "high": float(row["high"]),
            "low": float(row["low"]), "close": float(row["close"])}


def main():
    ap = argparse.ArgumentParser(description="DRY-RUN macd_custom BTCUSD 5m signal logger (no orders)")
    ap.add_argument("--backfill", type=int, default=0,
                    help="log signals for the last N closed candles before going live (testing)")
    ap.add_argument("--poll", type=int, default=60, help="seconds between polls (default 60)")
    ap.add_argument("--run-seconds", type=int, default=0,
                    help="0 = run forever (default); >0 = exit after N seconds (testing)")
    args = ap.parse_args()
    if DRY_RUN is not True:
        raise SystemExit("DRY_RUN is not True -- refusing to run.")

    print("=" * 74)
    print("macd_custom BTCUSD 5m -- DRY RUN (logs signals only; NO orders placed, ever)")
    print(f"  price_series={PRICE_SERIES}  sizing={SIZING_MODE} ${CAPITAL:.0f}/${RISK_USD:.0f}  "
          f"cap={NOTIONAL_CAP_PCT}*{LEVERAGE:.0f}*equity  stop={ATR_MULT:.0f}xATR{ATR_PERIOD}  all sessions")
    print(f"  log={LOG_PATH}")
    print("=" * 74)

    runner = Runner()
    now = int(time.time())
    last_closed = now - (now % STEP)                    # start ts of the currently-forming bar
    need = WARMUP_BARS + max(args.backfill, 0)
    rows = fetch_candles(PRICE_SERIES, RESOLUTION, last_closed - (need + 2) * STEP, now)
    closed = [r for r in rows if r["time"] < last_closed]     # fully-closed bars only
    split = len(closed) - args.backfill if args.backfill > 0 else len(closed)
    warm, tail = closed[:split], closed[split:]

    print(f"warmup: seeding indicators on {len(warm)} closed bars (silent) ...")
    for r in warm:
        runner.feed(_bar(r), log=False, phase="warmup")
    if tail:
        print(f"backfill: logging signals for the last {len(tail)} closed bars ...")
        for r in tail:
            runner.feed(_bar(r), log=True, phase="backfill")
    seen = closed[-1]["time"] if closed else last_closed - STEP

    print(f"live: polling every {args.poll}s for new closed 5m candles (Ctrl+C to stop) ...")
    t0 = time.time()
    while True:
        if args.run_seconds and (time.time() - t0) >= args.run_seconds:
            break
        time.sleep(args.poll)
        now = int(time.time())
        last_closed = now - (now % STEP)
        for r in fetch_candles(PRICE_SERIES, RESOLUTION, seen, now):
            if seen < r["time"] < last_closed:
                runner.feed(_bar(r), log=True, phase="live")
                seen = r["time"]

    print(f"\nstopped. signals logged this run: {runner.n_signals}")
    print(f"log: {LOG_PATH}")


if __name__ == "__main__":
    main()
