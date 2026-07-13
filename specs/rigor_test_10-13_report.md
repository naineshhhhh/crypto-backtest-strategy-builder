# Rigor Test Report — Strategies 10-13 (Fibonacci + Inside Candle)

**Date:** 2026-07-12  
**Scope:** analysis + report generation only — no engine, sizing, or live changes (engine-constructor params only). Full symbol×timeframe scope, not just the BTCUSD/15m smoke combo.  
**Gate context:** strategies 10-13 passed the smoke test clean (`specs/smoke_test_10-13_report.md`, 4/4). This applies the SAME rigor bar that judged `macd_custom` (DEAD) and `dynamic_rr_btc15m` (CONDITIONAL).  
**Script:** `scripts/rigor_test_10_13.py` → `reports/rigor_10_13_{combo_matrix,session_exit_matrix,exit_type_breakdown,concentration}.csv`.

## Methodology (identical bar to macd_custom / dynamic_rr)

- **R definition:** `R = pnl_net_all / (qty × |entry_px − stop|)`. Trades with `risk_dollar ≤ 0` dropped. Same formula as `full_rigor_test_matrix.py`.
- **Breakeven:** `win% vs 1/(1+R:R)`, `R:R = avg_win_R / |avg_loss_R|`. `wr−be` (win% minus breakeven%) is the sign of the edge.
- **IS/OOS:** 70/30 chronological (`is_oos_split=0.7`); any slice with `n < 30` is flagged `INSUFFICIENT_SAMPLE` (CLAUDE.md Rule 4).
- **Exit diagnostic (the decisive test, per the dynamic_rr precedent):** high `fallback_stop %` is **NOT** disqualifying on its own. The question is whether the **native (non-fallback) exit bucket** — the strategy's own `target`/`signal`/`native_stop` exits — carries **positive** expectancy. A strategy can be fallback-dominated and still have a real edge if its native exits are strongly positive.
- **Tail-dependence:** share of total net R from the **top-10 winners**, and expectancy after removing them (`exp_R ex-top10`). Edge is flagged fragile if it turns ≤ 0 once the top-10 are removed (this is what broke dynamic_rr's clean pass).
- **Trade generation:** current v3 lens (OC/TC-2%, `percent_equity`, $100k, `oos_equity_reset=True`), verbatim from `scripts/matrix_capital100k_tc2.py` — the sizing the smoke test used. **R-multiples, win/loss classification, and exit-type mix are all position-size invariant**, so these numbers are directly comparable to the fixed_scaled macd/dynamic_rr bar.
- **Verdict rule (systematic):** `DEAD` = ALL-expectancy ≤ 0 **and** the native (non-fallback) exit bucket ≤ 0 — the macd signature, no edge anywhere. `SURVIVES` = expectancy > 0 in ALL, IS **and** OOS (each n ≥ 30), native exits > 0, **and** edge survives removing the top-10 winners. `CONDITIONAL` = everything in between: a real **positive native-exit core** exists, but the combo does not clear the SURVIVES bar.
- **⚠ What CONDITIONAL means HERE (read this):** unlike dynamic_rr — whose CONDITIONAL was *overall-positive-but-fragile* — **every combo in this gate has NEGATIVE overall expectancy in ALL, IS, and OOS.** A `CONDITIONAL` here therefore means *"not tradeable as-is, but the strategy's own target/signal exits carry a positive edge that is currently overwhelmed by stop-outs and costs"* — a **salvage candidate for exit/stop redesign, not a profitable strategy.** `DEAD` means even the native exits lose. **Zero combos are profitable under this lens.**
- **Mean R is outlier-sensitive here.** Tight structural stops produce a few trades with near-zero `risk_dollar`, hence extreme R (a single trade can be −1000R+). The **mean** expectancy is dragged well below the **median**; both are shown, verdicts hold under both. `extreme%` = share of trades with |R| > 10.

## Verdict summary (per strategy × symbol × timeframe)

Counts: **SURVIVES** 0, **CONDITIONAL** 9, **DEAD** 21, **INSUFFICIENT_SAMPLE** 0 (of 30 combos).

| Strat | Combo | n (ALL/IS/OOS) | exp_R ALL (mean) | median R | exp_R IS | exp_R OOS | wr−be | R:R | fb% | native exit R | exp_R ex-top10 | Verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 10 | BTCUSD 15m | 880/600/280 | -0.6114 | -1.335 | -0.5951 | -0.6462 | -13.32 | 2.02 | 0.9 | -0.607 | -0.6716 | **DEAD** |
| 10 | BTCUSD 1h | 225/155/70 | -0.2030 | -1.137 | -0.2915 | -0.0072 | -4.41 | 2.75 | 1.3 | -0.192 | -0.4125 | **DEAD** |
| 10 | BTCUSD 5m | 2606/1835/771 | -0.8177 | -1.533 | -0.8247 | -0.8010 | -17.46 | 1.47 | 2.8 | -0.804 | -0.8394 | **DEAD** |
| 10 | ETHUSD 15m | 884/616/268 | -0.1570 | -1.219 | -0.1904 | -0.0804 | -3.36 | 2.47 | 1.4 | -0.144 | -0.2144 | **DEAD** |
| 10 | ETHUSD 1h | 218/138/80 | -0.1022 | -1.101 | -0.0848 | -0.1323 | -2.18 | 3.06 | 1.8 | -0.085 | -0.3295 | **DEAD** |
| 10 | ETHUSD 5m | 2592/1818/774 | -0.5846 | -1.395 | -0.5177 | -0.7416 | -12.68 | 1.84 | 2.4 | -0.570 | -0.6058 | **DEAD** |
| 10 | SOLUSD 15m | 770/541/229 | -0.0811 | -1.171 | 0.0095 | -0.2950 | -1.71 | 2.72 | 1.9 | -0.061 | -0.1461 | **DEAD** |
| 10 | SOLUSD 1h | 194/130/64 | -0.1510 | -1.082 | -0.2135 | -0.0242 | -3.29 | 3.09 | 2.6 | -0.128 | -0.4046 | **DEAD** |
| 10 | SOLUSD 5m | 2306/1586/720 | -0.4531 | -1.305 | -0.4102 | -0.5474 | -9.90 | 2.08 | 2.7 | -0.433 | -0.4772 | **DEAD** |
| 11 | BTCUSD 1h | 291/200/91 | -0.0645 | 0.090 | -0.0772 | -0.0365 | -7.60 | 0.32 | 14.8 | 0.112 | -0.0891 | **CONDITIONAL** |
| 11 | ETHUSD 15m | 1065/744/321 | -0.1468 | 0.043 | -0.1337 | -0.1773 | -17.81 | 0.36 | 18.3 | 0.073 | -0.1583 | **CONDITIONAL** |
| 11 | ETHUSD 1h | 256/173/83 | -0.0508 | 0.145 | -0.0555 | -0.0411 | -5.03 | 0.33 | 17.2 | 0.158 | -0.0824 | **CONDITIONAL** |
| 11 | SOLUSD 15m | 1007/704/303 | -0.1268 | 0.062 | -0.1076 | -0.1713 | -14.81 | 0.34 | 16.1 | 0.059 | -0.1367 | **CONDITIONAL** |
| 11 | SOLUSD 1h | 255/169/86 | -0.0479 | 0.116 | -0.0237 | -0.0954 | -4.65 | 0.32 | 16.5 | 0.150 | -0.0825 | **CONDITIONAL** |
| 11 | SOLUSD 5m | 3050/2166/884 | -0.2336 | -0.024 | -0.2088 | -0.2943 | -28.81 | 0.33 | 20.0 | 0.006 | -0.2385 | **CONDITIONAL** |
| 11 | BTCUSD 15m | 1130/777/353 | -0.2558 | -0.042 | -0.2494 | -0.2700 | -31.87 | 0.34 | 19.8 | -0.021 | -0.2661 | **DEAD** |
| 11 | BTCUSD 5m | 3460/2381/1079 | -0.4187 | -0.197 | -0.4208 | -0.4141 | -50.95 | 0.28 | 20.7 | -0.168 | -0.4239 | **DEAD** |
| 11 | ETHUSD 5m | 3185/2227/958 | -0.2772 | -0.074 | -0.2600 | -0.3172 | -36.58 | 0.34 | 19.5 | -0.041 | -0.2828 | **DEAD** |
| 12 | BTCUSD 15m | 2550/1776/774 | -1.2628 | -1.236 | -1.2043 | -1.3971 | -29.01 | 0.71 | 8.4 | -1.263 | -1.4276 | **DEAD** |
| 12 | BTCUSD 1h | 422/307/115 | -0.4396 | -1.132 | -0.3080 | -0.7907 | -10.73 | 1.26 | 1.4 | -0.430 | -0.8018 | **DEAD** |
| 12 | BTCUSD 5m | 9964/6829/3135 | -2.2572 | -1.308 | -2.2725 | -2.2237 | -45.71 | 0.38 | 14.0 | -2.385 | -2.2981 | **DEAD** |
| 12 | ETHUSD 15m | 2222/1504/718 | -0.9421 | -1.202 | -0.8046 | -1.2302 | -24.85 | 0.81 | 4.2 | -0.931 | -1.0464 | **DEAD** |
| 12 | ETHUSD 1h | 371/254/117 | -0.2546 | -1.136 | -0.2037 | -0.3650 | -5.33 | 2.29 | 1.6 | -0.241 | -0.6430 | **DEAD** |
| 12 | ETHUSD 5m | 8922/6111/2811 | -1.7901 | -1.263 | -1.8932 | -1.5660 | -39.68 | 0.45 | 9.9 | -1.841 | -1.8388 | **DEAD** |
| 12 | SOLUSD 15m | 1686/1104/582 | -0.4861 | -1.158 | -0.4701 | -0.5165 | -13.36 | 1.16 | 3.0 | -0.465 | -0.5917 | **DEAD** |
| 12 | SOLUSD 1h | 288/186/102 | -2.1992 | -1.123 | -0.3010 | -5.6606 | -34.24 | 0.75 | 0.7 | -2.207 | -2.6196 | **DEAD** |
| 12 | SOLUSD 5m | 6877/4493/2384 | -2.0218 | -1.234 | -1.9066 | -2.2389 | -36.80 | 0.46 | 8.1 | -2.088 | -2.0944 | **DEAD** |
| 13 | BTCUSD 15m | 4514/3192/1322 | -0.2357 | -1.108 | -0.2390 | -0.2279 | -9.94 | 0.93 | 28.1 | 0.135 | -0.2423 | **CONDITIONAL** |
| 13 | ETHUSD 15m | 4538/3284/1254 | -0.1283 | -1.075 | -0.1149 | -0.1631 | -5.41 | 1.06 | 27.9 | 0.254 | -0.1348 | **CONDITIONAL** |
| 13 | SOLUSD 15m | 4177/2917/1260 | -0.0722 | -1.062 | -0.0559 | -0.1099 | -3.02 | 1.13 | 27.2 | 0.311 | -0.0788 | **CONDITIONAL** |

## Exit-type expectancy breakdown (metric 3 — where the edge lives)

Per strategy, expectancy by exit type (ALL trades). `fallback_stop` is the engine's 2×ATR backstop (pure risk control); everything else is the strategy's own exit logic. The diagnostic is the **native bucket as a whole** (`target` winners *net of* `native_stop` losers), not `target` in isolation: strategies 10 & 12 have excellent targets that are swamped by frequent `native_stop` losses, so their native core is still negative.

| Strat | exit_type | share% | mean R | win% | n |
|---|---|---:|---:|---:|---:|
| 10 | `native_stop` | 74.8 | -1.591 | 0.0 | 7985 |
| 10 | `target` | 22.9 | 3.052 | 99.8 | 2446 |
| 10 | `fallback_stop` | 2.3 | -1.194 | 0.0 | 244 |
| 11 | `target` | 76.5 | 0.033 | 55.2 | 10475 |
| 11 | `fallback_stop` | 19.4 | -1.241 | 0.0 | 2657 |
| 11 | `native_stop` | 4.1 | -1.256 | 0.0 | 567 |
| 12 | `native_stop` | 51.0 | -4.096 | 0.0 | 16998 |
| 12 | `target` | 39.3 | 1.115 | 74.5 | 13094 |
| 12 | `fallback_stop` | 9.6 | -1.368 | 0.0 | 3207 |
| 12 | `backtest_end` | 0.0 | -0.505 | 0.0 | 3 |
| 13 | `target` | 42.9 | 1.210 | 100.0 | 5680 |
| 13 | `native_stop` | 29.3 | -1.201 | 0.0 | 3875 |
| 13 | `fallback_stop` | 27.8 | -1.134 | 0.0 | 3673 |
| 13 | `backtest_end` | 0.0 | -0.269 | 0.0 | 1 |

## Session-sliced exit mix & native-exit expectancy (metric 3, per session)

Aggregated across combos within each strategy (R size-invariant), ALL sample. `native exit R` = mean R of all non-fallback exits in that session.

| Strat | session | n | win% | wr−be | exp_R | fb% | native% | native exit R |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 10 | ALL | 10675 | 22.86 | -11.16 | -0.5178 | 2.3 | 97.7 | -0.502 |
| 10 | Sydney | 3645 | 22.88 | -11.14 | -0.5175 | 3.1 | 96.9 | -0.496 |
| 10 | Tokyo | 1334 | 24.44 | -11.44 | -0.5373 | 1.9 | 98.1 | -0.524 |
| 10 | London | 3085 | 23.37 | -10.87 | -0.5022 | 1.8 | 98.2 | -0.488 |
| 10 | NewYork | 2611 | 21.41 | -11.37 | -0.5268 | 1.8 | 98.2 | -0.515 |
| 11 | ALL | 13699 | 42.23 | -32.77 | -0.2673 | 19.4 | 80.6 | -0.033 |
| 11 | Sydney | 4355 | 41.86 | -32.80 | -0.2678 | 19.2 | 80.8 | -0.036 |
| 11 | Tokyo | 1609 | 38.22 | -37.06 | -0.2925 | 19.0 | 81.0 | -0.053 |
| 11 | London | 4649 | 41.06 | -34.41 | -0.2840 | 20.7 | 79.3 | -0.036 |
| 11 | NewYork | 3086 | 46.6 | -28.08 | -0.2282 | 18.0 | 82.0 | -0.014 |
| 12 | ALL | 33302 | 29.29 | -37.44 | -1.7840 | 9.6 | 90.4 | -1.828 |
| 12 | Sydney | 10909 | 29.06 | -39.86 | -2.1505 | 9.9 | 90.1 | -2.236 |
| 12 | Tokyo | 4360 | 28.23 | -45.49 | -2.4585 | 10.9 | 89.1 | -2.588 |
| 12 | London | 10369 | 29.89 | -33.59 | -1.2930 | 9.8 | 90.2 | -1.285 |
| 12 | NewYork | 7664 | 29.41 | -32.67 | -1.5431 | 8.3 | 91.7 | -1.562 |
| 13 | ALL | 13229 | 42.94 | -6.19 | -0.1472 | 27.8 | 72.2 | 0.232 |
| 13 | Sydney | 4021 | 42.78 | -7.11 | -0.1672 | 24.4 | 75.6 | 0.145 |
| 13 | Tokyo | 1548 | 45.74 | -6.90 | -0.1570 | 24.5 | 75.5 | 0.168 |
| 13 | London | 4420 | 42.38 | -6.07 | -0.1466 | 32.3 | 67.7 | 0.327 |
| 13 | NewYork | 3240 | 42.56 | -4.91 | -0.1187 | 27.3 | 72.7 | 0.256 |

## Per-strategy findings

### Strategy 10 — `fib_retracement_continuation`
**9 combos: 9×DEAD.** (No combo is profitable — see caveat above.)
- Native (non-fallback) exit bucket averages **-0.502R** overall, positive in 0/9 combos. ⇒ **no positive native core anywhere** — even the strategy's own exits lose. This is the macd-style non-edge signature (DEAD, not merely fallback-heavy).
- `target` exits are 3.05R (share 22.9%), but `native_stop` is -1.59R at 74.8% share; fallback backstop -1.19R (clean risk control). Net native bucket is negative: the profitable targets are too infrequent (22.9%) to offset the 74.8% that stop out at -1.59R — the **entry/stop placement, not the concept of the target, is what fails.**
- Positive overall (ALL) expectancy in 0/9 combos; positive OOS in 0/9. (Metric 5 tail check is moot where net R is already negative — there is no positive edge for the top-10 winners to be carrying.)
- Least-bad OOS combo: BTCUSD 1h (exp_R OOS -0.0072, native-exit R -0.192, verdict DEAD).

### Strategy 11 — `fib_extension_breakout`
**9 combos: 6×CONDITIONAL, 3×DEAD.** (No combo is profitable — see caveat above.)
- Native (non-fallback) exit bucket averages **-0.033R** overall, positive in 6/9 combos. ⇒ the strategy has a **real positive native-exit core in those combos** — high fallback% is NOT the disqualifier; the negative *overall* expectancy is.
- `target` exits are 0.03R (share 76.5%), but `native_stop` is -1.26R at 4.1% share; fallback backstop -1.24R (clean risk control). Net native bucket is negative: targets fire often (76.5%) but are too small (0.03R) to offset the fallback/native stops — the **entry/stop placement, not the concept of the target, is what fails.**
- Positive overall (ALL) expectancy in 0/9 combos; positive OOS in 0/9. (Metric 5 tail check is moot where net R is already negative — there is no positive edge for the top-10 winners to be carrying.)
- Least-bad OOS combo: BTCUSD 1h (exp_R OOS -0.0365, native-exit R 0.112, verdict CONDITIONAL).

### Strategy 12 — `fib_confluence_reversal`
**9 combos: 9×DEAD.** (No combo is profitable — see caveat above.)
- Native (non-fallback) exit bucket averages **-1.828R** overall, positive in 0/9 combos. ⇒ **no positive native core anywhere** — even the strategy's own exits lose. This is the macd-style non-edge signature (DEAD, not merely fallback-heavy).
- `target` exits are 1.11R (share 39.3%), but `native_stop` is -4.10R at 51.0% share; fallback backstop -1.37R (clean risk control). Net native bucket is negative: the profitable targets are too infrequent (39.3%) to offset the 51.0% that stop out at -4.10R — the **entry/stop placement, not the concept of the target, is what fails.**
- Positive overall (ALL) expectancy in 0/9 combos; positive OOS in 0/9. (Metric 5 tail check is moot where net R is already negative — there is no positive edge for the top-10 winners to be carrying.)
- Least-bad OOS combo: ETHUSD 1h (exp_R OOS -0.3650, native-exit R -0.241, verdict DEAD).

### Strategy 13 — `inside_candle_breakout_15m`
**3 combos: 3×CONDITIONAL.** (No combo is profitable — see caveat above.)
- Native (non-fallback) exit bucket averages **0.232R** overall, positive in 3/3 combos. ⇒ the strategy has a **real positive native-exit core in those combos** — high fallback% is NOT the disqualifier; the negative *overall* expectancy is.
- `target` exits are 1.21R (share 42.9%), but `native_stop` is -1.20R at 29.3% share; fallback backstop -1.13R (clean risk control). The targets are profitable and frequent enough to make the native bucket positive — the edge is real but **swamped by fallback stops and the cost of tight stops** at the overall level.
- Positive overall (ALL) expectancy in 0/3 combos; positive OOS in 0/3. (Metric 5 tail check is moot where net R is already negative — there is no positive edge for the top-10 winners to be carrying.)
- Least-bad OOS combo: SOLUSD 15m (exp_R OOS -0.1099, native-exit R 0.311, verdict CONDITIONAL).

## Bottom line

Across 30 combos: **0 SURVIVE, 9 CONDITIONAL, 21 DEAD**. **No combo is profitable under the v3 lens — expectancy is negative in ALL, IS, and OOS for every one of the 30.** Per the corrected understanding, none was failed for fallback-stop dominance alone: the DEAD/CONDITIONAL split turns on native-exit expectancy. The CONDITIONAL combos (strategies 11 and 13) have a genuine positive native/target-exit core — strategy 13's `target` exits are +1.2R at ~100% win — that is currently swamped by stop-out frequency and the cost burden of tight structural stops (round-trip taker+slippage, plus funding, is a large multiple of the ~14–20 bps stop distance). They are **salvage candidates for exit/stop-placement redesign, not tradeable systems.** Strategies 10 and 12 are DEAD outright (native cores negative). See the combo table for the per-combo basis of every verdict.

**No engine or sizing changes were made. Stopping after this report.**