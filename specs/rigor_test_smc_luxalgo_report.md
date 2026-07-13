# Rigor Test Report — `smart_money_concepts_luxalgo`

**Date:** 2026-07-13  
**Scope:** analysis + report generation only — no engine, sizing, or other-strategy changes. The one original-9 strategy previously flagged as showing positive signals (**BTCUSD 1h, ETHUSD 1h, BTCUSD 15m**), now put through the SAME rigor bar as macd_custom (DEAD), dynamic_rr_btc15m (CONDITIONAL), and strategies 10-13.  
**Data:** `reports/trades_smart_money_concepts_luxalgo_fixed_scaled.parquet` — the canonical artifact `full_rigor_test_matrix.py` reuses for SMC, and the lens the positive signals were originally flagged on (CLAUDE.md 2026-07-10). R-multiples are position-size invariant, so these are directly comparable to the v3-lens 10-13 gate.  
**Script:** `scripts/rigor_test_smc_luxalgo.py` (imports the rigor/verdict functions verbatim from `scripts/rigor_test_10_13.py`) → `reports/rigor_smc_*.csv`.

## Methodology (identical bar)

- **R:** `pnl_net_all / (qty × |entry_px − stop|)`; `risk_dollar ≤ 0` dropped. **Mean AND median** reported — SMC is a low-win-rate / high-R:R profile whose mean is lifted by a few large winners (max +87R, 3.6% of trades have |R|>10), so the median is the honest 'typical trade'.
- **Breakeven:** `win% vs 1/(1+R:R)`; `wr−be` is the sign of the edge.
- **IS/OOS:** 70/30 chronological; any slice n<30 flagged `INSUFFICIENT_SAMPLE` (Rule 4).
- **Exit diagnostic:** SMC exits are `fallback_stop` + `signal` (+ a few `backtest_end`) — no `target`/`native_stop`, the same shape as dynamic_rr. Per the corrected diagnostic, **high fallback% is NOT disqualifying**; the verdict turns on whether the **native (non-fallback = signal) exit bucket** carries positive expectancy.
- **Tail-dependence (metric 5):** share of total net R from the top-10 winners, and expectancy after removing them (`exp_R ex-top10`). Flagged fragile if it turns ≤ 0.
- **Verdict:** `SURVIVES` = expectancy>0 in ALL, IS AND OOS (each n≥30), native exits>0, and edge survives removing the top-10 winners. `DEAD` = ALL-expectancy≤0 **and** native exits≤0. `CONDITIONAL` = a positive native/signal core exists but it fails a robustness leg (OOS≤0, OOS `INSUFFICIENT_SAMPLE`, or tail-dependent).

## Verdict summary (per symbol × timeframe)

Counts: **SURVIVES** 0, **CONDITIONAL** 9, **DEAD** 0, **INSUFFICIENT_SAMPLE** 6 (of 15 combos). ★ = previously-flagged combo.

| Combo | n (ALL/IS/OOS) | exp_R ALL (mean) | median R | exp_R IS | exp_R OOS | wr−be | R:R | fb% | native/signal exit R | top10 share% | exp_R ex-top10 | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| ★ BTCUSD 15m | 412/294/118 | 0.2344 | -1.138 | 0.2328 | 0.2386 | 2.57 | 6.86 | 82.8 | 7.011 | 267.5 | -0.4024 | **CONDITIONAL** |
| ★ BTCUSD 1h | 93/63/30 | 0.9168 | -1.072 | 0.9923 | 0.7583 | 7.48 | 10.56 | 79.6 | 8.702 | 191.5 | -0.9395 | **CONDITIONAL** |
| BTCUSD 5m | 1312/935/377 | -0.0787 | -1.278 | -0.0398 | -0.1751 | -0.84 | 5.90 | 83.9 | 6.693 | — | -0.4641 | **CONDITIONAL** |
| ETHUSD 15m | 367/254/113 | 0.2904 | -1.093 | 0.4198 | -0.0004 | 3.21 | 7.30 | 80.9 | 6.265 | 195.1 | -0.2839 | **CONDITIONAL** |
| ★ ETHUSD 1h | 89/59/30 | 1.0974 | -1.045 | 1.4977 | 0.3099 | 13.18 | 6.90 | 74.2 | 7.273 | 144.8 | -0.5540 | **CONDITIONAL** |
| ETHUSD 5m | 1225/860/365 | -0.0068 | -1.186 | 0.0175 | -0.0640 | -0.07 | 6.66 | 85.5 | 7.185 | — | -0.3466 | **CONDITIONAL** |
| SOLUSD 15m | 367/255/112 | 0.2017 | -1.080 | 0.0841 | 0.4693 | 2.59 | 6.27 | 80.7 | 5.609 | 258.8 | -0.3293 | **CONDITIONAL** |
| SOLUSD 1h | 83/59/24 | 0.2585 | -1.039 | 0.0290 | 0.8227 | 3.43 | 6.44 | 78.3 | 4.965 | 397.4 | -0.8743 | **CONDITIONAL** ⚠OOS<30 |
| SOLUSD 5m | 1119/777/342 | -0.0415 | -1.147 | -0.0633 | 0.0082 | -0.52 | 5.83 | 83.2 | 5.611 | — | -0.3008 | **CONDITIONAL** |
| BTCUSD 1d | 3/2/1 | 0.7141 | 0.598 | -0.2072 | 2.5566 | 27.57 | 1.56 | 33.3 | 1.577 | — | — | **INSUFFICIENT_SAMPLE** |
| BTCUSD 4h | 28/18/10 | -0.0511 | -1.033 | 0.0557 | -0.2433 | -0.78 | 5.64 | 78.6 | 3.558 | — | -1.0379 | **INSUFFICIENT_SAMPLE** |
| ETHUSD 1d | 5/4/1 | -0.3798 | -1.009 | -1.0086 | 2.1353 | -12.08 | 2.12 | 80.0 | 2.135 | — | — | **INSUFFICIENT_SAMPLE** |
| ETHUSD 4h | 22/16/6 | 0.7779 | -1.018 | 0.6090 | 1.2284 | 12.09 | 5.59 | 68.2 | 4.642 | 172.0 | -1.0275 | **INSUFFICIENT_SAMPLE** |
| SOLUSD 1d | 5/3/2 | -1.0082 | -1.008 | -1.0084 | -1.0079 | -100.00 | 0.00 | 100.0 | — | — | — | **INSUFFICIENT_SAMPLE** |
| SOLUSD 4h | 27/19/8 | -0.5573 | -1.017 | -0.9051 | 0.2688 | -19.48 | 1.92 | 77.8 | 1.061 | — | -1.0218 | **INSUFFICIENT_SAMPLE** |

## The three previously-flagged combos (the reason for this gate)

These were cited (CLAUDE.md 2026-07-10) as SMC's positive-Edge combos. Under the rigor bar:

- **BTCUSD 15m** → **CONDITIONAL**. Mean exp_R 0.2344 but median -1.138 (typical trade is a ~1R stop-out; the positive mean is winner-carried — top-10 winners are 267.5% of net R). OOS n=118 (≥30), OOS expectancy 0.2386. Native/signal exit bucket 7.011R; edge does NOT survive removing the top-10 winners (exp_R ex-top10 -0.4024).
- **BTCUSD 1h** → **CONDITIONAL**. Mean exp_R 0.9168 but median -1.072 (typical trade is a ~1R stop-out; the positive mean is winner-carried — top-10 winners are 191.5% of net R). OOS n=30 (≥30), OOS expectancy 0.7583. Native/signal exit bucket 8.702R; edge does NOT survive removing the top-10 winners (exp_R ex-top10 -0.9395).
- **ETHUSD 1h** → **CONDITIONAL**. Mean exp_R 1.0974 but median -1.045 (typical trade is a ~1R stop-out; the positive mean is winner-carried — top-10 winners are 144.8% of net R). OOS n=30 (≥30), OOS expectancy 0.3099. Native/signal exit bucket 7.273R; edge does NOT survive removing the top-10 winners (exp_R ex-top10 -0.5540).

## Exit-type expectancy breakdown (metric 3)

`fallback_stop` = engine 2×ATR backstop (pure risk control); `signal` = the strategy's own (native) exit — where any edge must live. No `target`/`native_stop` (SMC does not define them).

| exit_type | share% | mean R | median R | win% | n |
|---|---:|---:|---:|---:|---:|
| `fallback_stop` | 83.1 | -1.225 | -1.180 | 0.0 | 4286 |
| `signal` | 16.7 | 6.429 | 3.404 | 85.2 | 861 |
| `backtest_end` | 0.2 | 3.281 | 2.856 | 100.0 | 10 |

**Read:** the native `signal` bucket averages **6.429R** — positive, so the strategy's own exits DO carry an edge (like dynamic_rr, unlike macd). High fallback% is therefore the expected low-WR/high-R:R signature, not the disqualifier.

## Session-sliced exit mix & native-exit expectancy (metric 3, per session)

Aggregated across combos (R size-invariant), ALL sample. `native exit R` = mean R of non-fallback (signal) exits in that session.

| session | n | win% | wr−be | exp_R (mean) | median R | fb% | native% | native exit R |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 5157 | 14.43 | 0.71 | 0.0620 | -1.150 | 83.1 | 16.9 | 6.393 |
| Sydney | 1454 | 14.37 | 1.85 | 0.1773 | -1.153 | 83.4 | 16.6 | 7.202 |
| Tokyo | 616 | 11.53 | -1.22 | -0.1225 | -1.207 | 87.5 | 12.5 | 7.989 |
| London | 1953 | 14.8 | 0.94 | 0.0817 | -1.159 | 82.5 | 17.5 | 6.303 |
| NewYork | 1134 | 15.43 | -0.27 | -0.0197 | -1.117 | 81.3 | 18.7 | 5.036 |

## Bottom line

Across 15 combos: **0 SURVIVE, 9 CONDITIONAL, 0 DEAD, 6 INSUFFICIENT_SAMPLE.**
- **The three flagged combos:** BTCUSD 15m → CONDITIONAL, BTCUSD 1h → CONDITIONAL, ETHUSD 1h → CONDITIONAL.
- SMC has a **genuine native/signal edge** (signal exits 6.429R aggregate) — it is categorically NOT a macd-style non-edge, and it was correct not to fail it on fallback-dominance. But its positive expectancy is **mean-only / winner-carried**: the median trade is a ~1R stop-out (median R ≈ −1.1 in every combo), and — the decisive finding — **expectancy turns negative once the top-10 winners are removed in 9 of 9 sufficient-sample combos** (all of them). That is the same tail-dependence that downgraded dynamic_rr from 'ROBUST'; no combo clears the not-tail-dependent leg of SURVIVES.
- On the three flagged combos specifically: **BTCUSD 1h and ETHUSD 1h have valid (n=30) OOS samples with positive OOS mean** (+0.76 / +0.31R), yet still fail SURVIVES purely on tail-dependence — their positive numbers are carried by a handful of outsized winners, not a broad edge. **BTCUSD 15m** is likewise CONDITIONAL (tail-dependent). So the previously-cited SMC 1h/15m positives are **real but fragile**, not robust.
- **INSUFFICIENT_SAMPLE (total n<30, cannot be judged):** BTCUSD 4h, BTCUSD 1d, ETHUSD 4h, ETHUSD 1d, SOLUSD 4h, SOLUSD 1d — SMC simply does not trade enough on 4h/1d to evaluate. Separately, SOLUSD 1h is CONDITIONAL on ALL/IS but its **OOS slice is <30**, so its OOS number is not a validated finding.

**No engine, sizing, or other-strategy changes were made. Stopping after this report.**