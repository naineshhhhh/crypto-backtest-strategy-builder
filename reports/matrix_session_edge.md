# Phase 8 -- Session Edge Strategy Matrix

> `src/strategies/strategy_session_edge.py`: EMA(9)/EMA(20) crossover, entries
> hard-gated to the two Phase 6 VALIDATED session windows (00:00-06:00 UTC
> Sydney/Tokyo overlap, 13:00-16:00 UTC London/NewYork overlap). No native stop
> -- exit is opposite-cross (also session-gated, see module docstring) or the
> engine's fallback 2xATR(14) stop. 3 symbols x 3 timeframes (5m/15m/1h) = 9
> combinations, 70/30 chronological IS/OOS split. Ranked on `pnl_net_all`.
> Equity curves (PNG+HTML) in `reports/equity_curves_session_edge/`.

## Critical finding: the SAME stacking/liquidation dynamic from Phase 5 reappears here

**6 of 9 combinations show OOS = 0 trades.** Verified directly (not assumed):
5 of those 6 hit account liquidation within 1-6 months of the start of trading
data and never place another trade again -- the same "no margin gating on new
entries" engine limitation documented in Phase 5's `matrix_T1.md`. This
confirms that finding wasn't specific to Williams VixFix's level-triggered
design: a simple, edge-triggered EMA cross can produce the same failure mode
if the underlying signal is prone to firing repeatedly in short order. Here,
the mechanism is different but the outcome is identical -- EMA(9)/EMA(20) are
short, fast periods; confined to a narrow 3-6 hour session window, they can
cross back and forth (whipsaw) several times in a single session on 5m/15m
bars, and with no cap on concurrent positions, each whipsaw stacks another
$50-risk position on top of the last. Max drawdown in the table below exceeds
the $1000 capital base in dollar terms on every single row -- itself a symptom
of stacking, not a plausible single-position outcome.

**Read `return%`-adjacent figures with the same Phase 5 caveat: expectancy is
the reliable number, not drawdown or return.**

## Matrix (9 combinations)

| Symbol | TF | IS n | IS exp net | IS win% | IS PF | IS max DD | OOS n | OOS exp net | OOS win% | Label |
|---|---|---|---|---|---|---|---|---|---|---|
| BTCUSD | 5m | 154 | -6.54 | 20.1 | 0.62 | -1048.2 | 0 | n/a | n/a | NOT_PROFITABLE_IS |
| BTCUSD | 15m | 70 | -14.40 | 18.6 | 0.45 | -1260.8 | 0 | n/a | n/a | NOT_PROFITABLE_IS |
| BTCUSD | 1h | 230 | -4.39 | 17.4 | 0.88 | -2250.7 | 0 | n/a | n/a | NOT_PROFITABLE_IS |
| ETHUSD | 5m | 152 | -6.70 | 20.4 | 0.65 | -1343.2 | 0 | n/a | n/a | NOT_PROFITABLE_IS |
| ETHUSD | 15m | 1184 | 10.64 | 25.5 | 1.36 | -2459.8 | 556 | -6.43 | 22.1 | **OVERFIT** |
| ETHUSD | 1h | 316 | 25.64 | 30.7 | 1.91 | -1294.6 | 118 | -2.86 | 28.0 | **OVERFIT** |
| SOLUSD | 5m | 67 | -15.18 | 16.4 | 0.52 | -972.0 | 0 | n/a | n/a | NOT_PROFITABLE_IS |
| SOLUSD | 15m | 118 | -8.56 | 20.3 | 0.77 | -1453.0 | 0 | n/a | n/a | NOT_PROFITABLE_IS |
| SOLUSD | 1h | 265 | 13.14 | 29.1 | 1.44 | -1148.0 | 91 | 6.71 | 23.1 | **CONSISTENT** |

**Only 1 of 9 combinations (SOLUSD 1h) is CONSISTENT.** 6 of 9 never survive to
be judged on OOS at all (liquidated or unprofitable IS). 2 of 9 (ETHUSD 15m,
ETHUSD 1h) look attractive IS and lose money net OOS -- textbook overfit, same
pattern Phase 6 already warned about.

## Liquidation timing (why OOS=0 happens)

| Symbol | TF | Liquidation date | Trading data starts | Time to liquidation |
|---|---|---|---|---|
| BTCUSD | 5m | 2024-01-17 | 2023-12-18 | ~1 month |
| BTCUSD | 15m | 2024-01-21 | 2023-12-18 | ~1 month |
| BTCUSD | 1h | 2025-05-20 | 2023-12-18 | ~17 months (still well before the 2025-09-29 IS/OOS split) |
| ETHUSD | 5m | 2024-03-04 | 2024-02-05 | ~1 month |
| SOLUSD | 5m | 2024-04-22 | 2024-04-08 | ~2 weeks |
| SOLUSD | 15m | 2024-06-14 | 2024-04-08 | ~2 months |

Every liquidated combo dies well before its IS/OOS split date -- these are not
edge cases near the boundary, they are early, structural failures.

## Robustness comparison: session_edge vs. the two Phase 6 survivors

| | dynamic_rr_btc15m (Sydney/Tokyo slice) | smart_money_concepts_luxalgo (London/NY slice) | session_edge (this strategy) |
|---|---|---|---|
| Validated/Consistent combos | Edge validated (pooled across all combos where session applies) | Edge validated (pooled across all combos where session applies) | 1 of 9 individual combos |
| IS expectancy (validated slice) | 22.76 (n=283) | 11.70 (n=447) | 13.14 (n=265, SOLUSD 1h only) |
| OOS expectancy (validated slice) | 32.39 (n=77) | 23.52 (n=43) | 6.71 (n=91, SOLUSD 1h only) |
| Catastrophic failure mode | Not observed in the validated slice | Not observed in the validated slice | Liquidated on 5 of 9 combos within 1-17 months |
| Overfit combos | N/A (this was a within-strategy slice, not a separate per-combo matrix) | N/A | 2 of 9 (ETHUSD 15m, ETHUSD 1h) |

**Verdict: session_edge is LESS robust than the two validated survivors, not
more, despite being deliberately simpler.** Simplicity of indicator logic
(one EMA cross vs. the original strategies' fuller rule sets) did not translate
into robustness -- if anything it made things worse, because fewer filters
means more whipsaw-driven repeat entries within the narrow session windows,
which is exactly what feeds the uncontrolled-stacking failure mode. The one
surviving combo (SOLUSD 1h, expectancy 13.14 IS / 6.71 OOS) is directionally
consistent but weaker in magnitude than either of the two original validated
session edges, and it is one result out of nine rather than a pattern that
repeats across symbols/timeframes the way the original findings were expected
to (Phase 6 pooled across combos, but the per-combo instability seen here
suggests the pooled edges may also be concentrated in a subset of
symbol/timeframe combinations rather than uniform -- worth checking in a
future phase, not assumed here).

## What this phase does NOT establish

Per your instruction, no Phase 6-style slicing was re-run on this new
strategy's own results (the session gate already *is* the slice, by
construction). The stacking/liquidation issue remains an unresolved engine
limitation flagged in Phase 5 and reconfirmed here -- fixing it (e.g. margin-
aware entry gating, or a same-direction pyramiding cap) is still a design
decision for you, not something changed silently in this phase.
