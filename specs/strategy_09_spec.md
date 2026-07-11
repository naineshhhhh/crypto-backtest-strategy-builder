# Strategy 09 — 20 / 200 SMA Trend Bot

> Contract spec for the crypto backtesting project. Source: `specs/pine/strategy_09_sma_20_200_trend.pine`
> (Pine v5 `strategy`, provided verbatim). Unlike strategies 01–08 this source is a true `strategy`
> (has `strategy.entry`/`strategy.exit`), so entries, stops and a take-profit are author-declared.

---

## 1. Summary

A classic **20/200 SMA trend-follower**. It watches the fast SMA(close,20) vs the slow SMA(close,200):
after a fast/slow **cross** it "arms" in that direction, then enters on one of three configurable entry
triggers, always **flat-before-re-entry** (`pyramiding=0`, entries gated on `strategy.position_size==0`).
Every position carries a **take-profit** (raw price points) and a **stop** chosen from three modes
(last opposing candle beyond the 200 SMA / fixed points / recent swing), with a fallback to the fixed
stop. Optional slope / candle-color / distance filters exist but default OFF. Long and short (config).

---

## 2. Entry conditions

### Parameters (inputs)
| Var | Default | Meaning |
| --- | --- | --- |
| `tradeDirection` | `Both` | Both / Buy Only / Sell Only |
| `fastLength` / `slowLength` | `20` / `200` | SMA lengths |
| `entryStrictness` | `Trend Pullback Entry` | one of {Original Cross Entry, Trend Pullback Entry, Relaxed Testing Entry} |
| `entryWindowBars` | `100` | bars a cross stays "armed" (Original Cross mode) |
| filters | all `false` | 200-SMA slope, candle-color, distance-from-20 (default OFF) |

### Core series
```
fastSma = sma(close,20); slowSma = sma(close,200)
bullCross = crossover(fastSma, slowSma); bearCross = crossunder(fastSma, slowSma)
// arming (var state): on bullCross -> longArmed=true, shortArmed=false, longCrossBar=bar_index (symmetric for bear)
longWindowValid  = longArmed  and bar_index-longCrossBar  <= entryWindowBars
```

### The three entry modes (all three implemented as variants — see §8)
- **Original Cross Entry:** `longWindowValid and close>fastSma` (long). Uses the armed window after a cross.
- **Trend Pullback Entry (BASELINE):** `fastSma>slowSma and crossover(close, fastSma)` (long) — price pulls
  back to and re-crosses the 20 SMA while in an uptrend.
- **Relaxed Testing Entry:** `fastSma>slowSma and close>fastSma` (long) — level/state, fires whenever above.

Short signals are the exact mirror (`fastSma<slowSma`, `close<fastSma`, `crossunder`). Final entry =
`allow<Dir> and base<Dir>Signal and slopeOk and candleOk and distanceOk and position_size==0`.

---

## 3. Exit conditions

Every entry immediately attaches `strategy.exit(stop=finalStop, limit=target)`:
- **Take-profit:** `longTarget = close + takeProfitPoints` (default **100 raw price points**); short symmetric.
  → fed to the engine as `Signal.target` (a price).
- **Stop-loss modes** (`stopLossMode`, three variants):
  - **Last Opposing Candle Beyond 200 SMA (BASELINE):** the most recent bar within `opposingLookback=300`
    where `close<open and close<slowSma` (long); stop = that bar's `low` (or `min(open,close)` if
    `useOpposingWick=false`) − `stopBufferPoints`. Short mirror uses `high`/`max`, + buffer.
  - **Fixed Points:** `close − fixedStopPoints` (30) for long; `close + fixedStopPoints` short.
  - **Recent Swing:** `lowest(low, swingLookback=10) − buffer` long; `highest(high,10) + buffer` short.
  - **Fallback:** if the selected stop is `na` or not on the correct side of `close`, use the fixed stop.
  → the resulting `finalStop` price is fed to the engine as `Signal.stop` (the **native stop**).

The engine (per CLAUDE.md) then applies the **tighter-of {native stop, 2×ATR(14) fallback}** to size the
position and re-anchors that distance to the fill price; the script's TP/stop never override the sizing math.

---

## 4. Position sizing / pyramiding

Pine uses `default_qty_type=fixed`, `default_qty_value=1`, `pyramiding=0` — **ignored**; the project engine
owns sizing (risk-based `$50` / stop-distance, notional cap `0.25×25×equity`, per CLAUDE.md). The
`pyramiding=0` / `position_size==0` gate IS respected: this strategy is **1-at-a-time and never flips**
(see §7 ambiguity #2 and §8).

---

## 5. Timeframe assumptions & repaint audit

- **Timeframe:** chart-native; backtest per project spec. **T1 restricted to BTCUSD 5m/15m/1h** (see §7 #1).
- **`request.security()` / HTF:** NONE. **`barstate.*`:** NONE.
- **Repaint sources:** NONE. `sma`, `crossover`, `barssince`, `valuewhen`, `lowest`, `highest` are all
  causal (current+past bars, evaluated at close). `process_orders_on_close=true` in Pine means Pine fills
  at the signal bar's close; the project engine fills at **bar N+1 open** (one-bar delay, engine-wide).
- **Warmup:** no signals until ≥ `slowLength=200` closes exist.
- **REPAINT-RISK count: 0** (subject to the engine's no-lookahead fill convention).

---

## 6. TradingView-specific features that don't map to Python

All cosmetic / ignorable: `plot`/`plotshape`/`line.new`/`line.delete` (SMAs, BUY/SELL & cross markers,
armed circles, stop/target lines), `alertcondition`, colors, `max_labels_count`/`max_lines_count`,
`initial_capital=50000`. None affect logic. The load-bearing logic is §2–§3.

---

## 7. AMBIGUITIES (rulings already decided — see §8; recorded here for the record)

1. **Instrument/timeframe scope.** `takeProfitPoints`, `fixedStopPoints`, `stopBufferPoints` are **raw
   price points**, not %/ATR — so results are **not comparable across BTC/ETH/SOL** (a 100-pt TP is
   ~0.16% of BTC but a very different % of ETH/SOL). **RESTRICT to BTCUSD only for T1 (5m/15m/1h).** Do
   **not** silently extend to other symbols.
2. **Flat-before-re-entry vs engine flip.** The Pine gates entries on `position_size==0` and never
   reverses; the project engine is **stop-and-reverse** on an opposite signal. Honor the Pine's
   1-at-a-time: the strategy self-tracks its position and **suppresses all entries while in-position**,
   so the engine never receives an opposite signal to flip on. Because the strategy gets no exit callback
   and the engine's real stop is the tighter-of-2×ATR (not Pine's `finalStop`), it **reconstructs** the
   engine's exit (fill = next open; distance = min(|close−nativeStop|, 2×ATR14); stop before target) to
   know when it went flat. This is faithful up to ATR-seeding skew → at worst a rare missed re-entry.
3. **Native stop vs fallback.** Native stop feeds sizing as the "native stop"; the always-on 2×ATR(14)
   fallback still applies as tighter-of. Wide opposing/swing stops usually exceed 2×ATR → most trades
   report `stop_source="fallback"`; only the tight fixed-mode stop is typically `"native"`.
4. **Degenerate TP scale on BTC.** With `takeProfitPoints=100` on BTC (~$60k ≈ 0.16%) and `fixedStopPoints=30`,
   the take-profit fills almost immediately nearly every trade → a flood of near-instant, tiny-R trades.
   This is **faithful to the Pine defaults**; used as-is per ruling. Interpret results with this in mind.
5. **Entry-mode & stop-mode variants.** Test all **3 entry × 3 stop = 9** combinations as variant rows
   (HTF-variant convention). Baseline = Pine defaults (Trend Pullback + Opposing-Candle).
6. **Optional filters.** Slope/candle-color/distance filters default **OFF** for baseline T1.
7. **Opposing-candle `close<slowSma` series semantics.** Pine evaluates `close<slowSma` per historical bar
   against that bar's own slowSma; the streaming reconstruction compares historical closes against the
   **current** slowSma. Minor divergence in which past bar is selected as the stop; noted, not resolved.

---

## 8. Resolution status (rulings applied)

| # | Ambiguity | Status |
|---|---|---|
| 1 | Instrument/timeframe scope | **RESOLVED** — BTCUSD only, 5m/15m/1h for T1; flagged, not extended |
| 2 | Flat-before-re-entry vs engine flip | **RESOLVED** — honor 1-at-a-time via strategy self-tracking (no flip); reconstruct engine exit; caveat documented |
| 3 | Native stop vs fallback | **RESOLVED** — native stop → `Signal.stop`; engine tighter-of 2×ATR applies |
| 4 | Degenerate TP scale | **RESOLVED** — use Pine defaults as-is; flagged for interpretation |
| 5 | Entry × stop variants | **RESOLVED** — 9 variants supported (params); **baseline = Trend Pullback + Opposing-Candle** surfaced in the app |
| 6 | Optional filters | **RESOLVED** — OFF for baseline |
| 7 | Opposing-candle slowSma series | Not a decision — minor streaming divergence, documented |

**App scope:** only the **baseline** variant is registered in the Ryoiki Tenkai data pipeline
(`scripts/regenerate_app_data.py`), BTCUSD 5m/15m/1h. The full 9-variant matrix is a separate
backtest-repo deliverable if/when requested.

**Data-source (ruling F, project-wide):** mark-price candles feed the engine.
