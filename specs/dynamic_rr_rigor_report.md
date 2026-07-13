# dynamic_rr_btc15m — Rigor Report (the macd_custom bar, session-sliced)

**Date:** 2026-07-12
**Scope:** analysis only — no engine, sizing, or live changes.
**Inputs (canonical `fixed_scaled`, cap=1):**
`reports/trades_dynamic_rr_btc15m_fixed_scaled.parquet`,
`reports/trades_macd_custom_chrismoody_fixed_scaled.parquet`.
**Script:** `scripts/dynamic_rr_rigor_report.py` →
`reports/dynamic_rr_rigor_session_matrix.csv`, `reports/dynamic_rr_winner_concentration.csv`.
**R definition (identical to `full_rigor_test_matrix.py` / the macd test):**
`R = pnl_net_all / (qty × |entry_px − stop|)`. Trades with `risk_dollar ≤ 0` dropped.
**Slices:** the 4 canonical UTC sessions (Sydney / Tokyo / London / NewYork) + ALL, each ×
{ALL, IS, OOS}. R-multiples are size-invariant, so combos are aggregated within a session
(the project's session-lens convention: all timeframes, cap=1). `n < 30` ⇒ INSUFFICIENT_SAMPLE.

---

## Verdict

**dynamic_rr_btc15m SURVIVES the bar that macd_custom failed — but the "ROBUST" label is
overstated, for a reason that has nothing to do with fallback-stop dominance.**

Two claims in the task must be separated:

1. **"Is ROBUST an artifact of fallback-stop-dominated exits?" → NO.** The premise is
   inverted. macd_custom was **not** fallback-stop dominated — it was **79% *signal* exits**
   (the mirror image of dynamic_rr). High fallback-stop % is not the red flag and is not what
   killed macd. It is the expected *signature* of a low-win-rate / high-R:R strategy: the 2×ATR
   backstop cuts losers at a clean ~1R, and the strategy's own signal exits carry the winners.

2. **"Does it survive the same bar macd failed?" → YES, categorically — but conditionally.**
   The bar macd failed = **negative R-expectancy / win-rate below breakeven, uniformly.**
   dynamic_rr clears it (positive aggregate expectancy, WR above breakeven, driven by genuinely
   profitable signal exits). It is **not another macd_custom.** *However*, its edge is
   **Sydney-concentrated, tail-dependent, and OOS-negative in aggregate** — so "ROBUST" should
   be downgraded to **CONDITIONAL / FRAGILE-POSITIVE**, not affirmed as-is.

---

## The decisive test: what do the *native* (non-stop) exits actually do?

This is the diagnostic that separates a real edge from a macd-style non-edge. Both strategies
cut losers identically through the fallback stop; the question is whether the strategy's own
signal exits produce anything.

| exit_type | dynamic_rr share | dynamic_rr mean R | win% | macd share | macd mean R | win% |
|---|---:|---:|---:|---:|---:|---:|
| `fallback_stop` | **78.9%** | −1.24 | 0% | 20.7% | −1.24 | 0% |
| `signal` (native) | 21.0% | **+4.89** | **72%** | **79.2%** | **+0.05** | 36% |
| `backtest_end` | 0.1% | +7.18 | 100% | 0.0% | +0.58 | 73% |

**Read this table before anything else.** The fallback stop behaves identically for both
(−1.24R, 0% win — it is pure, well-behaved risk control). The entire difference is in the
`signal` row: dynamic_rr's native exits average **+4.89R at a 72% hit rate** — the edge lives
in the signal logic. macd's native exits average **+0.05R** (median −0.34R, 36% win) — its
signal logic produces *nothing*. macd loses because neither its stops nor its signals have
positive expectancy; the fallback mix is irrelevant to that.

⇒ **High fallback-stop % is not evidence of a fake edge.** It is what a 15%-win-rate / ~6:1-R:R
strategy is *supposed* to look like. The correct discriminator is signal-exit expectancy, and on
that discriminator dynamic_rr and macd are opposites.

---

## 1–4. Session-sliced rigor, directly comparable (both strategies)

Per-trade expectancy in R, win rate vs. breakeven `= 1/(1+R:R)`, exit mix, `n<30` flag.
Full table: `reports/dynamic_rr_rigor_session_matrix.csv`. `wr−be` = win% minus breakeven%
(the sign of the edge). No slice here is INSUFFICIENT_SAMPLE (all n ≫ 30).

### dynamic_rr_btc15m

| session | sample | n | win% | breakeven% | wr−be | avg_win_R | avg_loss_R | R:R | exp_R | fb% | sig% |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | ALL | 6095 | 15.36 | 14.59 | **+0.77** | 6.96 | −1.19 | 5.86 | **+0.063** | 78.9 | 21.0 |
| ALL | IS | 4184 | 16.01 | 14.23 | +1.78 | 7.14 | −1.19 | 6.03 | **+0.148** | 78.1 | 21.9 |
| ALL | OOS | 1911 | 13.92 | 15.53 | −1.61 | 6.51 | −1.20 | 5.44 | **−0.124** | 80.6 | 19.0 |
| **Sydney** | ALL | 1850 | 15.73 | 13.08 | +2.65 | 7.96 | −1.20 | 6.65 | **+0.243** | 77.8 | 21.9 |
| **Sydney** | IS | 1262 | 15.61 | 13.49 | +2.12 | 7.68 | −1.20 | 6.41 | **+0.188** | 77.7 | 22.3 |
| **Sydney** | OOS | 588 | 15.99 | 12.30 | +3.69 | 8.57 | −1.20 | 7.13 | **+0.361** | 78.2 | 21.3 |
| Tokyo | ALL | 710 | 15.21 | 12.10 | +3.11 | 9.24 | −1.27 | 7.27 | +0.327 | 81.1 | 18.7 |
| Tokyo | IS | 504 | 15.87 | 10.69 | +5.18 | 10.53 | −1.26 | 8.35 | +0.610 | 80.0 | 20.0 |
| Tokyo | OOS | 206 | 13.59 | 18.92 | −5.33 | 5.56 | −1.30 | 4.29 | **−0.365** | 84.0 | 15.5 |
| London | ALL | 2116 | 16.02 | 15.17 | +0.85 | 6.65 | −1.19 | 5.59 | +0.067 | 79.7 | 20.2 |
| London | IS | 1457 | 16.68 | 14.84 | +1.84 | 6.77 | −1.18 | 5.74 | +0.146 | 78.9 | 21.1 |
| London | OOS | 659 | 14.57 | 16.00 | −1.43 | 6.33 | −1.21 | 5.25 | **−0.108** | 81.5 | 18.1 |
| NewYork | ALL | 1419 | 13.95 | 19.19 | −5.24 | 4.79 | −1.14 | 4.21 | **−0.311** | 77.8 | 22.2 |
| NewYork | IS | 961 | 15.61 | 17.85 | −2.24 | 5.24 | −1.14 | 4.60 | −0.143 | 76.4 | 23.6 |
| NewYork | OOS | 458 | 10.48 | 25.15 | −14.67 | 3.38 | −1.14 | 2.98 | **−0.662** | 80.8 | 19.2 |

### macd_custom_chrismoody (the failed comparator, same slices)

| session | sample | n | win% | breakeven% | wr−be | R:R | exp_R | signal_exit_mean_R | fb% | sig% |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | ALL | 92878 | 28.46 | 39.18 | −10.73 | 1.55 | **−0.219** | +0.05 | 20.7 | 79.2 |
| ALL | IS | 65235 | 28.69 | 39.39 | −10.70 | 1.54 | −0.216 | +0.05 | 20.5 | 79.5 |
| ALL | OOS | 27643 | 27.91 | 38.69 | −10.78 | 1.59 | −0.225 | +0.06 | 21.4 | 78.5 |
| Sydney | ALL | 30823 | 29.14 | 40.10 | −10.96 | 1.49 | −0.214 | +0.02 | 18.5 | 81.4 |
| Tokyo | ALL | 11423 | 27.88 | 39.48 | −11.60 | 1.53 | −0.249 | +0.03 | 21.2 | 78.8 |
| London | ALL | 27711 | 27.03 | 36.89 | −9.87 | 1.71 | −0.228 | +0.12 | 25.9 | 74.1 |
| NewYork | ALL | 22921 | 29.56 | 40.64 | −11.08 | 1.46 | −0.200 | +0.01 | 17.2 | 82.7 |

**macd is negative in every one of its 15 session×sample cells** (win rate ~11 points below
breakeven, everywhere), and its signal exits average ≈0R throughout. That is the "confirmed
loser" signature — a genuinely edgeless system. dynamic_rr does not resemble it.

---

## 5. Winner-concentration / tail-dependence (the real fragility test)

For a 15%-win-rate / ~6:1 profile, the honest failure mode is **not** the exit mix — it is
whether a handful of giant winners carry the whole result. Full table:
`reports/dynamic_rr_winner_concentration.csv`. `topK_share%` = share of total **net** R from
the K largest winners; `exp_R_ex_topK` = expectancy after removing them.

| scope | sample | n | total_net_R | exp_R | top1% | top5% | top10% | exp_R ex-top10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| ALL combos | ALL | 6095 | 382.9 | +0.063 | 24.1 | 98.9 | 160.2 | **−0.038** |
| ALL combos | IS | 4184 | 620.4 | +0.148 | 14.9 | 57.8 | 93.9 | +0.009 |
| ALL combos | OOS | 1911 | −237.4 | **−0.124** | — | — | — | (already neg.) |
| Sydney+Tokyo | ALL | 2560 | 681.9 | +0.266 | 13.5 | 47.2 | 74.9 | +0.067 |
| Sydney+Tokyo | OOS | 794 | 136.8 | +0.172 | 53.2 | 145.3 | 235.2 | **−0.236** |
| ETHUSD_15m | ALL | 456 | 172.2 | +0.378 | 53.6 | 129.6 | 183.1 | **−0.321** |
| ETHUSD_15m | OOS | 140 | −26.1 | **−0.186** | — | — | — | (already neg.) |

Findings:
- **The aggregate edge is ~10 trades deep.** Across all 6,095 trades the top-10 winners are
  **160%** of total net R — remove them and expectancy is negative (−0.038R). This is inherent
  to a low-WR/high-R:R design, but it means the aggregate "positive" is thin and outlier-carried.
- **OOS aggregate is negative** (−0.124R) and does not need any winner removal to fail.
- **Sydney+Tokyo** (the historically validated session) survives winner-removal in-sample
  (+0.067R ex-top-10) but its OOS flips negative once the top 5 are removed.
- **ETHUSD_15m**, previously cited as the headline both-sides-profitable combo, is
  **OOS-negative (−0.186R, n=140)** on the current re-tagged data, and its IS profit is entirely
  top-5-winner-carried. (Note: the prior +1.04R/ "survives IS & OOS" figure in HANDOFF came from
  a `session=="Sydney,Tokyo"` filter that the 2026-07-09 single-label session re-tag made empty;
  `scripts/dynamic_rr_rigor_test.py` is now stale and returns 0 rows for that filter.)

---

## What actually holds up

- **Sydney is the one durable slice.** Positive expectancy in ALL / IS / **and OOS** (OOS
  +0.361R, WR +3.69 above breakeven, n=588). This is the only session that survives the OOS
  cut and the only one worth calling an edge.
- Tokyo and London are **IS-positive, OOS-negative** — decaying, not robust.
- NewYork is a **loser in every sample** (OOS −0.662R) and dilutes the aggregate.

The walk-forward "ROBUST" verdict (7/12 windows positive, survives removing top-2 windows)
is not *wrong*, but it was a blanket, all-sessions time-slice. Once sliced by session and
stress-tested for winner concentration, the edge narrows to **Sydney only**, is **tail-carried**
in aggregate, and is **OOS-negative outside Sydney**.

## Bottom line

- The "ROBUST" label is **not** a fallback-stop artifact — that specific charge is refuted by
  the data (macd, the comparator, was signal-exit-dominated; dynamic_rr's signal exits are
  +4.9R/72%-win). dynamic_rr **passes the R-expectancy bar macd failed** and is categorically
  a different animal.
- But "ROBUST" overstates it. Reclassify to **CONDITIONAL — real but Sydney-concentrated,
  tail-dependent, and OOS-negative outside Sydney.** Any live use should be gated to the Sydney
  session and sized for the reality that a handful of trades carry the expectancy.

**No engine or live-sizing changes were made. Stopping after this report.**

---

## Sydney Isolation (re-run scoped to Sydney only)

**Date:** 2026-07-12 · **Scope:** analysis only, no engine/sizing/live changes.
**Method:** identical R definition and functions as above (`load` / `rigor` /
`concentration` from `scripts/dynamic_rr_rigor_report.py`, reused unchanged), filtered to
`session == "Sydney"`. Same canonical input parquet
(`trades_dynamic_rr_btc15m_fixed_scaled.parquet`, all combos, cap=1).

**Question:** does an isolated Sydney-only `dynamic_rr_btc15m` clear the rigor bar
*independently*, or does it inherit the same top-10-carry-it-all tail-dependency at smaller scale?

### 1–2. Sydney-only expectancy (R), IS and OOS — sample gate PASSES

Sydney **IS n=1,262, OOS n=588** — both ≫ 30, so **not INSUFFICIENT_SAMPLE**; the verdict stands.

| sample | n | win% | breakeven% | wr−be | avg_win_R | avg_loss_R | R:R | **exp_R** | fb% | sig% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 1850 | 15.73 | 13.08 | +2.65 | 7.96 | −1.20 | 6.65 | **+0.243** | 77.8 | 21.9 |
| IS  | 1262 | 15.61 | 13.49 | +2.12 | 7.68 | −1.20 | 6.41 | **+0.188** | 77.7 | 22.3 |
| OOS | 588 | 15.99 | 12.30 | +3.69 | 8.57 | −1.20 | 7.13 | **+0.361** | 78.2 | 21.3 |

Positive expectancy and WR-above-breakeven on **both** sides. Isolating Sydney **removes the
OOS-negativity that sank the blanket aggregate** (all-sessions OOS was −0.124R; Sydney OOS is
**+0.361R**). On the expectancy bar alone, Sydney passes independently.

### 4. Exit-type breakdown, Sydney (signal-exit edge is intact, OOS included)

| sample | exit_type | n | share% | mean_R | win% | net_R |
|---|---|---:|---:|---:|---:|---:|
| IS | fallback_stop | 980 | 77.7 | −1.25 | 0.0 | −1226.6 |
| IS | signal | 281 | 22.3 | **+5.20** | 69.8 | +1461.2 |
| OOS | fallback_stop | 460 | 78.2 | −1.25 | 0.0 | −575.3 |
| OOS | signal | 125 | 21.3 | **+6.19** | 72.8 | +773.2 |

Same healthy signature as the full report: the fallback stop is clean, well-behaved risk
control (−1.25R, 0% win), and the edge lives entirely in the signal exits — which in Sydney
**OOS are even stronger than IS** (+6.19R vs +5.20R, 72.8% win). This is not a decaying
macd-style non-edge; the signal logic genuinely produces in Sydney out-of-sample.
(`backtest_end`: ≤4 trades per slice, negligible; omitted.)

### 3. Tail-dependence WITHIN Sydney only — the problem is INHERITED, essentially undiluted

`topK_share%` = share of total net R from the K largest winners; `exp_R_ex_topK` =
expectancy after removing them.

| sample | n | total_net_R | exp_R | top1% | top5% | top10% | **exp_R ex-top5** | **exp_R ex-top10** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 1850 | 449.6 | +0.243 | 16.2 | 56.3 | 90.9 | +0.107 | **+0.022** |
| IS  | 1262 | 237.6 | +0.188 | 25.8 | 89.6 | 150.4 | +0.020 | **−0.096** |
| OOS | 588 | 212.0 | +0.361 | 34.3 | 89.7 | 145.5 | +0.037 | **−0.167** |

- **The same top-10-carry-it-all pattern holds within Sydney.** In each *individually tradable*
  regime, the top-10 winners are **≈145–150%** of net R and expectancy goes **negative** once
  they are removed (IS −0.096R, OOS −0.167R). Sydney does **not** escape the tail-dependency —
  it reproduces it at smaller scale, if anything slightly more acute per-regime than the blanket
  aggregate (which was top-10 = 160% / ex-top-10 −0.038R on a 3× larger pool).
- The pooled "Sydney ALL" row (+0.022R ex-top-10) looks marginally survivable only because
  pooling IS+OOS doubles the sample and dilutes any single regime's outliers — an artifact of
  combining regimes, not a property you could trade.
- One genuine nuance in Sydney's favour: it is the **most distributed of the validated
  sessions**. It survives **top-5** removal on both sides (ex-top-5 IS +0.020R, OOS +0.037R),
  whereas the earlier Sydney+Tokyo OOS pool went negative after top-5 (ex-top-5 −0.236R). The
  edge is ~10 trades deep here, not ~5.

### Verdict — Sydney isolation

**Split result: it clears the expectancy/OOS bar independently, but does NOT shed the
tail-dependency — it inherits it.**

- ✅ **Passes independently on the macd bar:** positive R-expectancy IS *and* OOS, WR above
  breakeven both sides, n ≫ 30 both sides, and signal-exit expectancy is real and even stronger
  OOS (+6.2R/73% win). Scoping to Sydney fixes the one thing that sank the aggregate (OOS sign).
- ⚠️ **Fails the fragility bar the same way, at smaller scale:** within each tradable regime
  ~5–10 winners carry the entire result; remove the top 10 and Sydney OOS expectancy is
  **−0.167R**. This is the identical outlier-carried structure flagged in §5, not escaped by
  isolation.

**Bottom line:** an isolated Sydney-only `dynamic_rr_btc15m` is a **CONDITIONAL pass, not a
clean one.** It is the best-available scoping — it is the only cut that is genuinely
OOS-positive and it is more distributed than any other session (survives top-5, not top-10
removal). But it is still an outlier-carried edge: real, tradable only with the explicit
understanding that ~10 trades per regime carry the expectancy, and it must be sized for that
tail. Isolation raises the floor; it does not remove the tail. **No code/engine changes.
Stopping after this report update.**
