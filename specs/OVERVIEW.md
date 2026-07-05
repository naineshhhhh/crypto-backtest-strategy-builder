# Phase 1 Overview — 8 Strategy Contract Specs (FINAL — all rulings applied)

> Synthesized from `specs/strategy_01_spec.md` … `specs/strategy_08_spec.md`. All Phase-1.5
> rulings (base entry/exit rules, 2 replicated bugs, and the 6 residual items A–F) are now
> applied and finalized as of 2026-07-05. No Python written. Each spec's §8 "Resolution status"
> table shows **none** remaining for every strategy.

## 0. Rulings applied (project-wide)

1. **ENTRY = each script's primary plotted buy/sell marker.** Secondary/derived signals
   (zero-line filters, alternate tiers, color-turn variants, OB/FVG confluence, etc.) are
   Phase-7 variants, not the base entry.
2. **EXIT = opposite signal OR fallback stop (2×ATR), whichever first.** Author-defined TP
   ladders/tiers are Phase-7 variants. Strategy 01 is the sole exception — it keeps its native
   15% stop (tighter-of vs fallback).
3. **Two suspected bugs replicated as-is**, logged, with "fixed" versions deferred to Phase-7:
   - Megalodon (03): `0.618/100` vs `0.618` asymmetry in the buy-zone threshold.
   - Squeeze Momentum (07): dead `mult` (2.0) input — BB actually uses `multKC` (1.5).
4. **Residuals A–F, all resolved 2026-07-05:**
   - **A** [01] `crossover(cc, 0)` — replicate as-is, logged as a note.
   - **B** [01] Short = fade above weekly R3 — replicate as written, logged as a suspicion; OOS will judge.
   - **C** [01] Base direction = **BOTH long and short** (overrides the shipped long-only default).
   - **D** [04] **Swing (size 50) = primary entry; Internal (size 5) = Phase-7 variant.**
   - **E** [03, 06] Base (T1) reuses each script's coded parameters **unmodified** across 5m/15m/1h; per-timeframe re-tuning is a Phase-7 variant.
   - **F** [project-wide] **Mark-price candles** feed all indicators/backtests; last-price is fetched and logged alongside for reconciliation (this is a data-layer decision for Phase 2, not strategy-specific).

## 1. Strategy table (final)

| # | Strategy | Base entry | Base exit | Native stop? | Repaint risks | Notes |
|---|---|---|---|---|---|---|
| 01 | BTC bot (RafaelZioni) | `cc` crosses 0 (long) / `close[1]` crosses R3 (short), as coded; **both directions enabled (ruling C)** | Opposite signal OR tighter-of{15% native, 2×ATR fallback} | **YES** (15%, native) | 3 | Rulings A/B: two suspected-odd behaviors (zero threshold, fade-short) kept as-authored and logged |
| 02 | MACD custom (CM_MacD_Ult_MTF) | MACD/signal-line cross (crossover=long, crossunder=short) on chart TF | Opposite cross OR fallback stop | NO | 3 | Fully resolved, no notes carried forward |
| 03 | Megalodon | Edge-cross into buy/sell zone (`total_daily`); `0.618/100` bug replicated as-is | Opposite zone OR fallback stop | NO | 1 | Ruling E: coded params reused unmodified on 5m/15m/1h despite daily-bar naming |
| 04 | Smart Money Concepts [LuxAlgo] | **Swing-tier (size 50) BOS/CHoCH** (ruling D) | Opposite swing break OR fallback stop | NO | 5 | Internal tier, OB mitigation, FVG all deferred to Phase-7 |
| 05 | Supertrend | Trend flip (`buySignal`/`sellSignal`), Wilder ATR(10) mult 3, hl2 | Opposite signal (stop-and-reverse) OR fallback stop | NO | 2 | Fully resolved, no notes carried forward |
| 06 | Dynamic R:R (luxalgo.rtf) | EMA20/50/200 + RSI(14) cross conditions, as coded | Opposite signal OR fallback stop only (planner ATR/swing stop deferred to Phase-7) | NO | 1 | Ruling E: coded params reused unmodified on 5m/15m/1h despite "15m Optimized" naming |
| 07 | Squeeze Momentum [LazyBear] | Squeeze-release (`sqzOff` after `sqzOn`) gated by momentum sign; `mult`/`multKC` bug replicated as-is | Opposite signal OR fallback stop | NO | 0 | Fully resolved, no notes carried forward |
| 08 | Williams VixFix | `col` green-bar condition (`wvf >= upperBand OR wvf >= rangeHigh`), level-triggered | Fallback stop only (no short signal exists) | NO | 0 | Ruling F (project-wide): mark-price is the base OHLC feed |

**Result: 0 residual ambiguities remain.** All 74 original items are resolved — either by the
3 base rulings, the 6 individual rulings (A–F), faithful-replication defaults, or were already
answered elsewhere in CLAUDE.md.

## 2. Overlaps between strategies (for Phase 7 T2 combinations) — unchanged from draft

| Shared primitive | Strategies | Note |
|---|---|---|
| **ATR** | 04 (period 200, OB volatility filter — Phase-7 only now), 05 (period 10 mult 3, trend bands), 06 (period 14 mult 1.5, deferred to Phase-7), + **engine fallback** (period 14 mult 2, config, now the *only* stop for 02–08) | Share one Wilder-ATR implementation; do not cross-default parameters between strategies. |
| **RSI** | 01 (RSI 21, smoothed into composite `cc`), 06 (RSI 14, raw threshold 60/40) | Same primitive, different construction. |
| **EMA** | 01 (EMA 21 of RSI), 06 (EMA 20/50/200 of price) | Same primitive, different application. |
| **Bollinger Bands** | 07 (on price, 1.5σ per the replicated bug), 08 (on WVF series, 2.0σ) | Same BB primitive, different input series — share a BB module, not a signal. |
| **Pivot / structure (same word, different meaning)** | 01 (classical weekly floor pivot), 04 (swing/internal structural pivot via `leg()`) | Do not conflate; no shared code. |
| **"Indicator with no execution" pattern** | 02, 03, 04, 05, 06, 07, 08 (now including only fallback-stop exits) | Only 01 brings a native (wide) stop; all others rely purely on the engine fallback. |
| **No symmetric short signal** | 08 (structurally long-only) | The only strategy with a directional gap by construction, not by choice. |

## 3. Not done this phase (by design)

No Python, no indicator implementations, no engine/data-layer code. Phase 1 (specs) is complete
and finalized. Phase 2 (data layer) awaits explicit go-ahead per CLAUDE.md's phase gate.
