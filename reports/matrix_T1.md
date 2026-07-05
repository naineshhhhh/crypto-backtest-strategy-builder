# Phase 5 -- T1 Validation Matrix

> 8 strategies x 3 symbols (BTCUSD, ETHUSD, SOLUSD) x 5 timeframes (5m, 15m, 1h, 4h, 1d) = 120 combinations. 70/30 chronological IS/OOS split per CLAUDE.md rule 3. Any slice under 30 trades is labeled INSUFFICIENT_SAMPLE per rule 4. Ranked on `pnl_net_all` (fees + slippage + funding); gross shown alongside for cost-drag visibility. Equity curves (PNG+HTML) in `reports/equity_curves/`.

## Critical finding: `return%` is distorted by uncontrolled position stacking -- read this first

**71/120 combinations (59%) experienced at least one liquidation event.** CLAUDE.md explicitly permits multiple concurrent positions in backtests, and the engine does not gate new entries by available margin -- it only checks account equity (initial + realized + unrealized) once per bar, at the close, *after* that bar's fills. A strategy that re-fires frequently (especially one whose entry is a **level** condition rather than an edge/transition -- Williams VixFix is the clear example: it re-enters on every bar its `col` condition holds, not just the first) can stack dozens to hundreds of concurrent $50-risk positions. Once accumulated *realized* losses from earlier stopped-out stacked positions drive account equity to zero, the engine force-closes everything still open in one shot (labeled `liquidation`) and **permanently stops trading for the rest of that run** -- correct, conservative engine behavior, but it means:

- `return_pct_net` (naive `sum(pnl_net_all) / $1000`) can show values far beyond +/-100% (e.g. Williams VixFix on ETHUSD 5m: -3260%). This is not a data error -- it is the literal sum of thousands of stacked trades' PnL against a *shared, non-reinvested* capital base -- but it does not correspond to a realizable outcome a real, margin-constrained account could experience. **Treat any `return%` beyond roughly +/-100% as a stacking/liquidation artifact, not a meaningful return figure.**
- `expectancy` (the per-trade average of `pnl_net_all`) is **not** distorted by this -- it never assumes a shared capital pool -- which is exactly why CLAUDE.md ranks expectancy/trade above % return in its metrics priority. **Treat expectancy, not return%, as the primary ranking metric in this report; return% is shown because it was requested, with this caveat attached.**
- This is a genuine engine limitation (no proactive margin gating on new entries during a stacking episode), not a lookahead bug and not specific to one strategy -- 7 of 8 strategies show at least one liquidation event somewhere in the matrix. Whether to add margin-aware entry gating is a design decision for you, not something fixed silently here.

## Label legend

| Label | Meaning |
|---|---|
| CONSISTENT | IS and OOS both sufficient sample and both profitable (net) -- a candidate real edge, not yet a confirmed one |
| OVERFIT | IS sufficient and profitable, OOS sufficient but NOT profitable -- overfit, not an edge |
| NOT_PROFITABLE_IS | IS itself is not profitable (net) -- moot, never reaches OOS judgment |
| OOS_INSUFFICIENT_SAMPLE | IS profitable and sufficient, but OOS has <30 trades -- cannot confirm |
| IS_INSUFFICIENT_SAMPLE | IS itself has <30 trades -- cannot judge at all |

## Strategy-level summary (pooled across all 15 symbol x timeframe combos)

| Strategy | Combos | Total trades | IS n | OOS n | IS expectancy (net) | OOS expectancy (net) | CONSISTENT | OVERFIT | NOT_PROFITABLE_IS | OOS_INSUFFICIENT | IS_INSUFFICIENT |
|---|---|---|---|---|---|---|---|---|---|---|---|
| btc_bot_rafaelzioni | 15 | 400 | 364 | 36 | -28.33 | -13.42 | 0 | 0 | 4 | 0 | 11 |
| dynamic_rr_btc15m | 15 | 1574 | 1244 | 330 | 4.70 | 5.97 | 1 | 2 | 6 | 0 | 6 |
| macd_custom_chrismoody | 15 | 5297 | 4856 | 441 | -1.16 | 1.94 | 1 | 2 | 11 | 1 | 0 |
| megalodon | 15 | 2364 | 1836 | 528 | -3.16 | -5.07 | 0 | 2 | 9 | 0 | 4 |
| smart_money_concepts_luxalgo | 15 | 2249 | 2009 | 240 | 2.59 | 5.87 | 2 | 1 | 6 | 0 | 6 |
| squeeze_momentum_lazybear | 15 | 2586 | 2190 | 396 | 1.87 | 1.30 | 2 | 2 | 8 | 0 | 3 |
| supertrend | 15 | 4524 | 3499 | 1025 | 0.62 | -3.81 | 1 | 4 | 7 | 0 | 3 |
| williams_vix_fix | 15 | 4942 | 4942 | 0 | -10.41 | n/a | 0 | 0 | 9 | 0 | 6 |

## Exit-type breakdown per strategy (% of ALL trades, pooled)

| Strategy | backtest_end | fallback_stop | liquidation | native_stop | signal |
|---|---|---|---|---|---|
| btc_bot_rafaelzioni | 0.5% | 90.2% | 3.2% | 0.8% | 5.2% |
| dynamic_rr_btc15m | 0.4% | 78.9% | 0.4% | 0.0% | 20.3% |
| macd_custom_chrismoody | 0.1% | 21.4% | 0.2% | 0.0% | 78.3% |
| megalodon | 0.1% | 64.3% | 1.3% | 0.0% | 34.4% |
| smart_money_concepts_luxalgo | 0.2% | 82.2% | 0.3% | 0.0% | 17.3% |
| squeeze_momentum_lazybear | 0.3% | 63.1% | 0.3% | 0.0% | 36.2% |
| supertrend | 0.2% | 54.8% | 0.1% | 0.0% | 44.9% |
| williams_vix_fix | 0.0% | 95.0% | 5.0% | 0.0% | 0.0% |

## Full matrix (120 combinations)

Sorted by label priority (CONSISTENT first), then OOS expectancy (net) descending.

| Strategy | Symbol | TF | IS n | IS exp net | IS exp gross | IS ret% net | OOS n | OOS exp net | OOS exp gross | OOS ret% net | Label |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dynamic_rr_btc15m | ETHUSD | 1h | 114 | 22.85 | 25.62 | 260.48 | 56 | 65.68 | 68.78 | 367.82 | CONSISTENT |
| smart_money_concepts_luxalgo | BTCUSD | 1h | 91 | 28.63 | 32.68 | 260.51 | 33 | 41.10 | 45.14 | 135.62 | CONSISTENT |
| squeeze_momentum_lazybear | ETHUSD | 1h | 478 | 12.90 | 15.67 | 616.80 | 200 | 9.65 | 12.58 | 193.00 | CONSISTENT |
| squeeze_momentum_lazybear | BTCUSD | 4h | 128 | 13.52 | 15.54 | 173.06 | 62 | 9.07 | 10.93 | 56.22 | CONSISTENT |
| smart_money_concepts_luxalgo | ETHUSD | 1h | 85 | 63.99 | 66.75 | 543.95 | 35 | 5.75 | 8.59 | 20.13 | CONSISTENT |
| supertrend | BTCUSD | 4h | 88 | 13.16 | 15.02 | 115.84 | 42 | 5.17 | 7.11 | 21.72 | CONSISTENT |
| macd_custom_chrismoody | ETHUSD | 4h | 286 | 7.85 | 9.16 | 224.37 | 132 | 0.23 | 1.66 | 3.05 | CONSISTENT |
| macd_custom_chrismoody | SOLUSD | 4h | 266 | 5.44 | 6.45 | 144.59 | 125 | -0.38 | 0.87 | -4.77 | OVERFIT |
| macd_custom_chrismoody | BTCUSD | 4h | 332 | 0.12 | 2.04 | 3.91 | 134 | -0.88 | 0.96 | -11.76 | OVERFIT |
| supertrend | BTCUSD | 1h | 366 | 1.66 | 5.62 | 60.83 | 162 | -1.30 | 2.64 | -21.10 | OVERFIT |
| supertrend | SOLUSD | 1h | 333 | 2.96 | 5.08 | 98.56 | 162 | -1.79 | 0.88 | -29.01 | OVERFIT |
| smart_money_concepts_luxalgo | ETHUSD | 15m | 344 | 12.90 | 17.88 | 443.66 | 146 | -1.98 | 2.94 | -28.89 | OVERFIT |
| megalodon | SOLUSD | 1h | 822 | 3.74 | 5.97 | 307.77 | 406 | -4.47 | -1.76 | -181.55 | OVERFIT |
| supertrend | ETHUSD | 15m | 1312 | 3.74 | 8.93 | 490.32 | 561 | -6.86 | -1.64 | -384.96 | OVERFIT |
| megalodon | ETHUSD | 4h | 180 | 8.82 | 10.15 | 158.77 | 87 | -7.85 | -6.45 | -68.30 | OVERFIT |
| supertrend | SOLUSD | 4h | 77 | 11.44 | 12.46 | 88.10 | 39 | -8.83 | -7.66 | -34.44 | OVERFIT |
| dynamic_rr_btc15m | ETHUSD | 15m | 417 | 17.10 | 22.36 | 713.20 | 180 | -11.88 | -6.58 | -213.92 | OVERFIT |
| squeeze_momentum_lazybear | SOLUSD | 4h | 125 | 12.13 | 13.20 | 151.62 | 52 | -16.86 | -15.66 | -87.67 | OVERFIT |
| dynamic_rr_btc15m | BTCUSD | 1h | 117 | 15.79 | 19.78 | 184.74 | 43 | -19.34 | -15.24 | -83.15 | OVERFIT |
| squeeze_momentum_lazybear | ETHUSD | 4h | 111 | 13.79 | 15.17 | 153.04 | 62 | -23.54 | -22.10 | -145.95 | OVERFIT |
| macd_custom_chrismoody | BTCUSD | 1d | 59 | -2.77 | -2.06 | -16.36 | 17 | 20.75 | 21.47 | 35.28 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | ETHUSD | 1d | 51 | -1.27 | -0.80 | -6.48 | 19 | 16.30 | 16.79 | 30.97 | NOT_PROFITABLE_IS |
| supertrend | ETHUSD | 4h | 82 | -2.17 | -0.88 | -17.79 | 40 | 4.48 | 5.89 | 17.91 | NOT_PROFITABLE_IS |
| dynamic_rr_btc15m | SOLUSD | 1h | 89 | -8.42 | -6.29 | -74.97 | 11 | -25.73 | -23.91 | -28.31 | NOT_PROFITABLE_IS |
| btc_bot_rafaelzioni | ETHUSD | 1h | 67 | -5.07 | -2.90 | -33.96 | 14 | -48.17 | -45.83 | -67.44 | NOT_PROFITABLE_IS |
| btc_bot_rafaelzioni | ETHUSD | 15m | 36 | -28.28 | -24.38 | -101.82 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| btc_bot_rafaelzioni | SOLUSD | 15m | 47 | -21.51 | -18.22 | -101.09 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| btc_bot_rafaelzioni | SOLUSD | 1h | 32 | -31.75 | -30.00 | -101.59 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | BTCUSD | 5m | 136 | -7.41 | -1.16 | -100.79 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | BTCUSD | 15m | 332 | -3.03 | 2.80 | -100.62 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | BTCUSD | 1h | 775 | -1.30 | 2.38 | -100.69 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | ETHUSD | 5m | 167 | -6.05 | 0.20 | -101.05 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | ETHUSD | 15m | 184 | -5.48 | 0.25 | -100.80 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | ETHUSD | 1h | 689 | -1.54 | 1.45 | -105.99 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | SOLUSD | 5m | 843 | -1.20 | 4.26 | -100.91 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | SOLUSD | 15m | 369 | -2.73 | 0.95 | -100.78 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | SOLUSD | 1h | 326 | -3.15 | -1.08 | -102.70 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | BTCUSD | 5m | 191 | -5.83 | 0.42 | -111.30 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | BTCUSD | 15m | 88 | -12.18 | -6.00 | -107.22 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | BTCUSD | 4h | 65 | -15.47 | -13.91 | -100.55 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | ETHUSD | 5m | 165 | -6.21 | 0.01 | -102.48 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | ETHUSD | 15m | 31 | -34.09 | -28.41 | -105.68 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | ETHUSD | 1h | 82 | -12.49 | -10.15 | -102.39 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | SOLUSD | 5m | 56 | -18.78 | -12.99 | -105.18 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | SOLUSD | 15m | 31 | -33.76 | -31.43 | -104.64 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| megalodon | SOLUSD | 4h | 49 | -20.57 | -19.52 | -100.81 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| smart_money_concepts_luxalgo | BTCUSD | 5m | 665 | -1.51 | 4.66 | -100.67 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| smart_money_concepts_luxalgo | BTCUSD | 15m | 328 | -3.07 | 2.72 | -100.71 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| smart_money_concepts_luxalgo | ETHUSD | 5m | 80 | -12.63 | -6.60 | -101.04 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| smart_money_concepts_luxalgo | SOLUSD | 5m | 68 | -14.87 | -9.41 | -101.13 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| smart_money_concepts_luxalgo | SOLUSD | 15m | 241 | -4.18 | 0.05 | -100.67 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| smart_money_concepts_luxalgo | SOLUSD | 1h | 32 | -31.37 | -29.21 | -100.39 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| supertrend | BTCUSD | 5m | 109 | -9.25 | -3.00 | -100.82 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| supertrend | BTCUSD | 15m | 79 | -12.87 | -7.09 | -101.67 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| supertrend | ETHUSD | 5m | 184 | -5.47 | 0.74 | -100.70 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| supertrend | ETHUSD | 1h | 166 | -6.08 | -3.15 | -100.92 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| supertrend | SOLUSD | 5m | 135 | -7.53 | -2.41 | -101.72 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| supertrend | SOLUSD | 15m | 519 | -1.95 | 2.48 | -101.16 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| dynamic_rr_btc15m | BTCUSD | 5m | 91 | -11.11 | -4.97 | -101.10 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| dynamic_rr_btc15m | BTCUSD | 15m | 52 | -19.70 | -13.70 | -102.42 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| dynamic_rr_btc15m | ETHUSD | 5m | 55 | -18.91 | -12.74 | -104.03 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| dynamic_rr_btc15m | SOLUSD | 5m | 164 | -6.19 | -0.42 | -101.48 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| dynamic_rr_btc15m | SOLUSD | 15m | 54 | -18.82 | -14.55 | -101.64 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | BTCUSD | 5m | 202 | -5.00 | 1.23 | -101.03 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | BTCUSD | 15m | 137 | -7.41 | -1.49 | -101.51 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | BTCUSD | 1h | 120 | -9.04 | -5.61 | -108.44 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | ETHUSD | 5m | 138 | -7.34 | -1.09 | -101.30 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | ETHUSD | 15m | 62 | -16.44 | -10.49 | -101.90 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | SOLUSD | 5m | 184 | -5.50 | -0.24 | -101.14 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | SOLUSD | 15m | 398 | -2.55 | 1.53 | -101.40 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| squeeze_momentum_lazybear | SOLUSD | 1h | 50 | -20.65 | -18.57 | -103.24 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | BTCUSD | 5m | 54 | -24.74 | -18.50 | -133.59 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | BTCUSD | 15m | 70 | -29.37 | -23.35 | -205.58 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | BTCUSD | 4h | 143 | -9.59 | -8.04 | -137.18 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | ETHUSD | 5m | 3194 | -10.21 | -4.16 | -3260.65 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | ETHUSD | 15m | 941 | -1.95 | 3.07 | -183.70 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | ETHUSD | 1h | 278 | -6.71 | -4.22 | -186.52 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | ETHUSD | 4h | 42 | -26.57 | -25.55 | -111.58 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | SOLUSD | 4h | 41 | -27.40 | -26.50 | -112.34 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| williams_vix_fix | SOLUSD | 1d | 30 | -47.64 | -47.34 | -142.93 | 0 | n/a | n/a | 0.00 | NOT_PROFITABLE_IS |
| macd_custom_chrismoody | SOLUSD | 1d | 41 | 0.32 | 0.71 | 1.32 | 14 | 23.47 | 23.92 | 32.86 | OOS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | BTCUSD | 1d | 5 | -50.86 | -50.00 | -25.43 | 3 | 130.71 | 131.32 | 39.21 | IS_INSUFFICIENT_SAMPLE |
| dynamic_rr_btc15m | ETHUSD | 1d | 4 | -26.28 | -25.78 | -10.51 | 1 | 112.38 | 112.98 | 11.24 | IS_INSUFFICIENT_SAMPLE |
| dynamic_rr_btc15m | BTCUSD | 1d | 4 | 41.44 | 42.14 | 16.58 | 4 | 76.54 | 77.41 | 30.62 | IS_INSUFFICIENT_SAMPLE |
| dynamic_rr_btc15m | BTCUSD | 4h | 25 | 22.84 | 24.71 | 57.09 | 8 | 68.72 | 70.78 | 54.98 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | SOLUSD | 4h | 14 | -50.96 | -50.00 | -71.35 | 5 | 63.09 | 64.10 | 31.55 | IS_INSUFFICIENT_SAMPLE |
| smart_money_concepts_luxalgo | ETHUSD | 4h | 23 | 11.28 | 12.47 | 25.94 | 6 | 61.42 | 62.61 | 36.85 | IS_INSUFFICIENT_SAMPLE |
| supertrend | ETHUSD | 1d | 17 | 3.41 | 3.94 | 5.80 | 4 | 41.43 | 41.99 | 16.57 | IS_INSUFFICIENT_SAMPLE |
| dynamic_rr_btc15m | ETHUSD | 4h | 28 | -4.86 | -3.52 | -13.61 | 16 | 39.52 | 41.13 | 63.23 | IS_INSUFFICIENT_SAMPLE |
| squeeze_momentum_lazybear | BTCUSD | 1d | 16 | 51.33 | 52.10 | 82.13 | 7 | 35.68 | 36.49 | 24.97 | IS_INSUFFICIENT_SAMPLE |
| supertrend | BTCUSD | 1d | 19 | 1.81 | 2.50 | 3.44 | 8 | 28.37 | 29.15 | 22.70 | IS_INSUFFICIENT_SAMPLE |
| smart_money_concepts_luxalgo | ETHUSD | 1d | 4 | -50.43 | -50.00 | -20.17 | 2 | 28.16 | 28.55 | 5.63 | IS_INSUFFICIENT_SAMPLE |
| squeeze_momentum_lazybear | ETHUSD | 1d | 17 | 76.69 | 77.16 | 130.38 | 7 | 19.72 | 20.20 | 13.81 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | SOLUSD | 1d | 3 | 172.95 | 173.33 | 51.88 | 2 | 16.10 | 16.47 | 3.22 | IS_INSUFFICIENT_SAMPLE |
| smart_money_concepts_luxalgo | BTCUSD | 1d | 3 | -23.87 | -23.11 | -7.16 | 3 | 15.18 | 15.96 | 4.56 | IS_INSUFFICIENT_SAMPLE |
| megalodon | ETHUSD | 1d | 12 | -37.39 | -36.96 | -44.87 | 17 | 7.27 | 7.77 | 12.36 | IS_INSUFFICIENT_SAMPLE |
| supertrend | SOLUSD | 1d | 13 | -16.52 | -16.12 | -21.48 | 7 | -0.57 | -0.06 | -0.40 | IS_INSUFFICIENT_SAMPLE |
| megalodon | BTCUSD | 1d | 19 | -5.51 | -4.81 | -10.46 | 13 | -3.84 | -3.07 | -5.00 | IS_INSUFFICIENT_SAMPLE |
| squeeze_momentum_lazybear | SOLUSD | 1d | 24 | -31.95 | -31.57 | -76.68 | 6 | -4.56 | -4.06 | -2.74 | IS_INSUFFICIENT_SAMPLE |
| dynamic_rr_btc15m | SOLUSD | 4h | 24 | -16.18 | -15.06 | -38.83 | 11 | -5.06 | -3.76 | -5.56 | IS_INSUFFICIENT_SAMPLE |
| smart_money_concepts_luxalgo | BTCUSD | 4h | 22 | -7.14 | -5.37 | -15.71 | 10 | -12.17 | -10.34 | -12.17 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | ETHUSD | 1d | 7 | 4.90 | 5.35 | 3.43 | 3 | -27.39 | -27.03 | -8.22 | IS_INSUFFICIENT_SAMPLE |
| smart_money_concepts_luxalgo | SOLUSD | 4h | 20 | -45.55 | -44.58 | -91.09 | 3 | -36.25 | -35.25 | -10.87 | IS_INSUFFICIENT_SAMPLE |
| smart_money_concepts_luxalgo | SOLUSD | 1d | 3 | -50.42 | -50.00 | -15.13 | 2 | -50.40 | -50.00 | -10.08 | IS_INSUFFICIENT_SAMPLE |
| megalodon | SOLUSD | 1d | 20 | 26.28 | 26.69 | 52.56 | 5 | -50.46 | -50.00 | -25.23 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | BTCUSD | 4h | 20 | -20.10 | -18.45 | -40.20 | 9 | -51.80 | -50.00 | -46.62 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | BTCUSD | 5m | 27 | -38.83 | -33.11 | -104.85 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | BTCUSD | 15m | 20 | -50.66 | -45.25 | -101.33 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | BTCUSD | 1h | 20 | -50.38 | -47.11 | -100.75 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | ETHUSD | 5m | 25 | -40.32 | -35.17 | -100.81 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | ETHUSD | 4h | 21 | -48.66 | -47.62 | -102.18 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| btc_bot_rafaelzioni | SOLUSD | 5m | 20 | -50.68 | -46.30 | -101.36 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| megalodon | BTCUSD | 1h | 25 | -41.57 | -38.54 | -103.91 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| dynamic_rr_btc15m | SOLUSD | 1d | 6 | 2.33 | 2.73 | 1.40 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| williams_vix_fix | BTCUSD | 1h | 21 | -52.14 | -47.86 | -109.50 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| williams_vix_fix | BTCUSD | 1d | 28 | -48.19 | -47.63 | -134.93 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| williams_vix_fix | ETHUSD | 1d | 27 | -41.96 | -41.52 | -113.29 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| williams_vix_fix | SOLUSD | 5m | 29 | -36.14 | -29.91 | -104.82 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| williams_vix_fix | SOLUSD | 15m | 21 | -51.23 | -47.02 | -107.59 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |
| williams_vix_fix | SOLUSD | 1h | 23 | -44.05 | -42.78 | -101.31 | 0 | n/a | n/a | 0.00 | IS_INSUFFICIENT_SAMPLE |

## Explicit callouts

### Overfit: strong IS, dead OOS (13 combinations) -- NOT an edge

| Strategy | Symbol | TF | IS n | IS exp net | OOS n | OOS exp net |
|---|---|---|---|---|---|---|
| dynamic_rr_btc15m | ETHUSD | 15m | 417 | 17.10 | 180 | -11.88 |
| dynamic_rr_btc15m | BTCUSD | 1h | 117 | 15.79 | 43 | -19.34 |
| squeeze_momentum_lazybear | ETHUSD | 4h | 111 | 13.79 | 62 | -23.54 |
| smart_money_concepts_luxalgo | ETHUSD | 15m | 344 | 12.90 | 146 | -1.98 |
| squeeze_momentum_lazybear | SOLUSD | 4h | 125 | 12.13 | 52 | -16.86 |
| supertrend | SOLUSD | 4h | 77 | 11.44 | 39 | -8.83 |
| megalodon | ETHUSD | 4h | 180 | 8.82 | 87 | -7.85 |
| macd_custom_chrismoody | SOLUSD | 4h | 266 | 5.44 | 125 | -0.38 |
| megalodon | SOLUSD | 1h | 822 | 3.74 | 406 | -4.47 |
| supertrend | ETHUSD | 15m | 1312 | 3.74 | 561 | -6.86 |
| supertrend | SOLUSD | 1h | 333 | 2.96 | 162 | -1.79 |
| supertrend | BTCUSD | 1h | 366 | 1.66 | 162 | -1.30 |
| macd_custom_chrismoody | BTCUSD | 4h | 332 | 0.12 | 134 | -0.88 |

Every row above looked profitable in-sample and lost money (net) out-of-sample. These are labeled OVERFIT and must not be reported as edges.

### Strategy 01 (BTC bot) -- thin-sample risk across the ENTIRE matrix

Not one of its 15 symbol x timeframe combinations reaches the 30-trade OOS minimum (max OOS count observed: 14, on ETHUSD 1h). The weekly-pivot short signal and the zero-threshold long signal are both structurally rare events (roughly one per week per symbol at best) -- this doesn't scale up with lower timeframes the way most technical signals do, since the entry rate is capped by calendar weeks, not bar count. **No combination of this strategy can be OOS-validated on the data available; every result should be treated as directional/anecdotal, not evidence of an edge, regardless of how good IS looks.**

### Strategy 04 (SMC, swing tier) -- does the high trade count survive cost drag?

| Symbol | TF | IS exp net | IS exp gross | Cost drag (IS) | OOS exp net | OOS exp gross | Cost drag (OOS) | Label |
|---|---|---|---|---|---|---|---|---|
| BTCUSD | 1h | 28.63 | 32.68 | 4.05 | 41.10 | 45.14 | 4.05 | CONSISTENT |
| ETHUSD | 15m | 12.90 | 17.88 | 4.99 | -1.98 | 2.94 | 4.92 | OVERFIT |
| ETHUSD | 1h | 63.99 | 66.75 | 2.75 | 5.75 | 8.59 | 2.84 | CONSISTENT |

Cost drag per trade is modest in dollar terms ($2-4/trade typical) but on the smaller-expectancy OOS rows (e.g. ETHUSD 1h: gross 8.59 -> net 5.75, a 33% haircut) it consumes a meaningful fraction of the edge -- high trade count amplifies total drag even when per-trade drag looks small (2249 total trades pooled for this strategy). **Sensitivity to the swing-pivot approximation (documented in Phase 4): since pivot confirmation uses the standard fractal definition rather than the original 848-line `leg()` algorithm, the exact bars flagged as swing breaks -- and therefore this strategy's trade count and cost-drag total -- would likely shift somewhat under a line-for-line reproduction. The CONSISTENT label on BTCUSD/ETHUSD 1h should be read as 'this general mechanic looks real on this data', not as validation of the exact trade count reported here.**

### Strategy 08 (Williams VixFix) -- structurally undead OOS, not just weak

All 4942 trades across all 15 combinations were entered within roughly the first 2 months after each symbol's listing date (verified directly: max entry timestamp per symbol is 2023-12-19 for BTCUSD, 2024-04-13 for ETHUSD, 2024-04-09 for SOLUSD -- against listings of 2023-12-18, 2024-02-05, 2024-04-08 respectively). The indicator's adaptive Bollinger/percentile bands calibrate to recent WVF history; the only values that ever cleared those bands occurred during each symbol's early, thin-liquidity post-listing volatility (peak WVF observed: 25.3 on ETHUSD vs. a typical 0.05-1.5 in later, calmer regimes). Combined with unrestricted stacking (see the critical finding above), the early volatility burst produced enough simultaneous positions to blow through the $1000 capital base and trigger permanent liquidation within that same window on every symbol. **This strategy is not merely OOS-weak -- it cannot be OOS-tested at all on this data, and its IS results are themselves an artifact of stacking into a single early volatility event, not a repeatable signal.**
