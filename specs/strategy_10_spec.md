# Strategy 10 — Fib Retracement Trend Continuation

> Contract spec for the crypto backtesting project. Source: `specs/pine/strategy_10_fib_retracement_continuation.pine`
> (Pine v5 `strategy`, provided verbatim). Like strategy_09 this is a true `strategy` (has
> `strategy.entry`/`strategy.exit`), so entries, stop and take-profit are author-declared.
>
> **STATUS: Phase-1 spec. Ambiguities in §7 are OPEN and awaiting your ruling — no code yet.**

---

## 1. Summary

A **fib-retracement continuation** trader. It tracks the last confirmed swing high/low via
`ta.pivothigh/pivotlow(5,5)`, defines the most recent impulse leg, and — while "in pullback
mode" — waits for a two-bar bullish reversal candle that closes back inside the **0.5–0.618**
retracement zone of that leg. Stop sits beyond the **0.786** level; take-profit is a **1.272
extension** of the impulse leg. Optional 200-EMA trend filter (default ON). Long and short
(mirror). Structure/percentage-based — **no raw-points levels** (contrast strategy_09).

---

## 2. Entry conditions

### Parameters (inputs)
| Var | Default | Meaning |
| --- | --- | --- |
| `pivotLeft` / `pivotRight` | `5` / `5` | pivot lookback/lookforward (pivot confirms `pivotRight` bars late) |
| `fibEntryLo` | `0.5` | entry-zone near bound (0.5 level) |
| `fibEntryHi` | `0.618` | entry-zone far bound (0.618 level) |
| `fibStop` | `0.786` | stop fib level |
| `fibTarget` | `1.272` | target fib extension |
| `useEmaFilter` | `true` | require close beyond EMA(200) in trade direction |
| `emaLen` | `200` | EMA length |
| `allowLongs` / `allowShorts` | `true` / `true` | direction gates |

### Core series
```
ph = pivothigh(high,5,5); pl = pivotlow(low,5,5)          // confirm 5 bars after the pivot
lastSwingHigh/Low, prevSwingHigh/Low   updated when ph/pl confirm
// Pullback mode (var bool, persistent):
on ph (with a prior lastSwingLow, lastSwingLow[1] <= ph):  impulseLow=lastSwingLow, impulseHigh=ph,
                                                           inUptrendPullback=true,  inDowntrendPullback=false
on pl (with a prior lastSwingHigh, lastSwingHigh[1] >= pl): impulseHigh=lastSwingHigh, impulseLow=pl,
                                                           inDowntrendPullback=true, inUptrendPullback=false
range_ = impulseHigh - impulseLow
longZoneHi = impulseHigh - range_*0.5     longZoneLo = impulseHigh - range_*0.618
longStop   = impulseHigh - range_*0.786   longTarget = impulseHigh + range_*(1.272-1)
(short = exact mirror off impulseLow)
```

### Signal
```
bullConfirm = close>open and close[1]<open[1] and close>longZoneLo and close<longZoneHi and low<=longZoneHi
trendOkLong = not useEmaFilter or close>ema(200)
longCondition  = allowLongs  and inUptrendPullback   and bullConfirm and trendOkLong  and not na(longStop)
shortCondition = allowShorts and inDowntrendPullback and bearConfirm and trendOkShort and not na(shortStop)
```
Two-bar reversal: current bar bullish, prior bar bearish, close lands in the 0.5–0.618 band and
the bar's low tagged at/through the 0.5 level.

---

## 3. Exit conditions

Each entry attaches `strategy.exit(stop=<fib 0.786>, limit=<fib 1.272 ext>)`:
- **Stop (native):** `longStop = impulseHigh − range_*0.786`; short mirror. → `Signal.stop`.
- **Take-profit:** `longTarget = impulseHigh + range_*0.272`; short mirror. → `Signal.target` (price).

Per CLAUDE.md the engine then sizes on the **tighter-of {native stop, 2×ATR(14)}** re-anchored to
the fill price; the script's stop/TP never override the sizing math.

---

## 4. Position sizing / pyramiding

Pine header is `percent_of_equity=10` — **ignored**; the project engine owns sizing (risk `$50` /
stop-distance, notional cap `0.25×25×equity`). **NOTE:** unlike strategies 11–13, this script's
order block has **NO `strategy.position_size==0` gate** — see ambiguity §7.3.

---

## 5. Timeframe assumptions & repaint audit

- **Timeframe:** chart-native; backtest per project spec (5m/15m/1h). Structure/%-based ⇒ no
  cross-symbol scale problem (contrast strategy_09) → intended for BTC/ETH/SOL, pending §7.1.
- **`request.security()` / HTF:** NONE. **`barstate.*`:** NONE.
- **Pivots:** `ta.pivothigh/pivotlow(5,5)` — a pivot is confirmed only `pivotRight=5` bars after
  it prints; its value equals `high[5]`/`low[5]` on the confirmation bar. **Non-repainting IF the
  Python pivot is implemented causally** (emit on bar `p+pivotRight`, value from bar `p`). If
  implemented as "known now, timestamped 5 bars ago," it is lookahead. See §7.6.
- **Warmup:** no signals until both a swing high and swing low have confirmed (≥ ~`pivotLeft+
  pivotRight+`impulse bars); EMA(200) warmup if filter ON.
- **REPAINT-RISK count: 0**, *conditional on* the causal pivot implementation (§7.6).

---

## 6. TradingView-specific features that don't map to Python

Cosmetic / ignorable: `plot(...)` of fib levels & stop lines, `initial_capital`, `commission_*`,
`percent_of_equity`. **Dead code (must be ignored):** lines ~48–56 compute `isUptrend`,
`uptrendCtx`, `trendDir` (with `trendDir` set to `"down_pending"` on a *high* pivot — the opposite
of the load-bearing `inUptrendPullback` logic). None of these feed any order; the author's own
"Redefine clearly" comment supersedes them. The load-bearing logic is §2–§3 only.

---

## 7. AMBIGUITIES (rulings applied 2026-07-11 — see §8)

1. **Cross-symbol scope.** Levels are %/structure-based (not raw points), so unlike strategy_09
   this *is* dimensionally comparable across BTC/ETH/SOL. **Ruling needed:** run the standard
   3-symbol × (5m/15m/1h) matrix, or restrict? *(My read: no restriction needed — run all three.)*
2. **Impulse re-definition churn.** Every new confirmed pivot overwrites `impulseHigh/impulseLow`
   and re-arms pullback mode, so the fib grid shifts to the newest leg and `inUptrendPullback`
   persists (a `var`) until an opposite-side impulse flips it — potentially many bars/days armed.
   **Ruling needed:** accept "latest leg, stay armed indefinitely" as intended, or add a staleness
   cap (e.g. expire the setup after N bars, like strategy_09's `entryWindowBars`)?
3. **No flat-before-re-entry gate → engine flip behavior (the big one).** The order block issues
   `strategy.entry` with **no `position_size==0` guard** (strategies 11–13 have one; this one does
   not). Under Pine's default `pyramiding=0`, a same-direction signal while in-position is ignored
   and an **opposite** signal reverses the position. The project engine is stop-and-reverse.
   **Ruling needed (same axis as strategy_09 #2):** (a) honor literal Pine — let the engine
   stop-and-reverse on opposite signals and ignore same-dir re-entries; or (b) impose 1-at-a-time
   with strategy self-tracking (suppress all entries while in-position). These give materially
   different trade counts.
4. **Take-profit scale.** `longTarget = impulseHigh + 0.272×range`. From a 0.5–0.618 entry the
   reward is ≈0.77–0.89×range vs stop-risk ≈0.17–0.29×range (R:R ≈ 2.7–5.2). Plausible, but the
   1.272 "extension" is measured as `impulseHigh + 0.272×range`, **not** projected off the
   retracement entry. **Ruling needed:** accept this literal reading of the Pine, or intended as a
   full 1.272× projection of the leg from point C?
5. **`lastSwingLow[1] <= ph` guard (uses prior-bar state).** The impulse gate reads the *previous
   bar's* `lastSwingLow` (`[1]`). Matters only when a high and low pivot confirm on the same bar.
   **Ruling needed:** immaterial edge case to mirror literally, or normalize to current-bar state?
6. **Causal pivot implementation.** See §5 — the whole no-lookahead guarantee rests on emitting
   pivots at `bar+pivotRight` with the value from the pivot bar. **Ruling needed:** confirm the
   Python `pivothigh/pivotlow` must be built this way (I will build it causally unless told
   otherwise) and add a known-answer unit test per CLAUDE.md rule 5.
7. **Simultaneous high+low pivot on one bar.** Both `if` blocks would run (high block first, low
   block second → downtrend mode wins). **Ruling needed:** accept last-writer-wins, or tie-break?

---

## 8. Resolution status — RULINGS APPLIED 2026-07-11

| # | Ambiguity | Ruling |
|---|---|---|
| 1 | Cross-symbol scope | **RESOLVED** — run all 3 symbols (BTC/ETH/SOL) × 5m/15m/1h; no restriction (levels are %/structure) |
| 2 | Impulse churn / staleness cap | **RESOLVED** — honor literal Pine: use the latest confirmed leg; `inUptrendPullback`/`inDowntrendPullback` stays armed until an opposite-side impulse flips it (no artificial staleness cap) |
| 3 | No position gate → flip vs 1-at-a-time | **RESOLVED** — 1-at-a-time, **PER SYMBOL** (self-track, suppress all entries while in-position, never flip). Each symbol×timeframe is an independent engine instance ⇒ **BTC/ETH/SOL trade independently, never account-wide netting** (user correction 2026-07-11) |
| 4 | 1.272 take-profit scale | **RESOLVED** — honor literal Pine: `longTarget = impulseHigh + 0.272×range` (fed as `Signal.target` price at decision close; engine re-anchors the distance to the fill) |
| 5 | `lastSwingLow[1]` prior-bar guard | **RESOLVED** — mirror literally (immaterial except the same-bar dual-pivot edge, #7) |
| 6 | Causal pivot implementation + unit test | **RESOLVED** — causal streaming pivot (emit at `bar+pivotRight`, value from the pivot bar); known-answer unit test per CLAUDE.md rule 5 |
| 7 | Same-bar dual pivot tie-break | **RESOLVED** — last-writer-wins, mirroring Pine statement order (high block then low block ⇒ downtrend mode wins) |

**Baseline** = Pine defaults (0.5–0.618 entry zone, 0.786 stop, 1.272 target, EMA(200) filter ON,
longs+shorts). Native stop → `Signal.stop`; engine tighter-of 2×ATR(14) applies. **Ready for implementation.**
