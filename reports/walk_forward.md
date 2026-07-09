# Walk-Forward Validation — dynamic_rr_btc15m & smart_money_concepts_luxalgo

Scope: each strategy on its single validated session, cap=1 (`max_concurrent_positions=1`),
`fixed_scaled` sizing (risk $50/trade, notional cap = 0.25 × 25 × realized equity,
recomputed every entry). No parameters are tuned per window — these are fixed,
already-specified strategies, so this test is a robustness/consistency check across
time, not a re-optimization.

## Data note: why these trade counts differ from earlier reports

The per-trade logs used here (`reports/trades_{strategy}_fixed_scaled.parquet`) were
regenerated fresh with `sizing_mode=fixed_scaled` explicitly, because the previously
saved `reports/trades_*_capped.parquet` files predate the sizing-mode amendment and
were effectively built under `fixed_static`-like sizing (fixed $6,250 notional cap,
never recomputed). Under that old sizing, the BTCUSD/5m sub-backtest for **both**
strategies hit the total-equity liquidation backstop in **Feb 2024** and stopped
trading for the remaining ~2.4 years of the window — silently truncating those runs.
Under `fixed_scaled`, the notional cap shrinks with realized equity during a drawdown,
which is exactly what prevented that liquidation this time (zero liquidations across
all 15 symbol×timeframe combos for both strategies now). That's why the session-filtered
trade counts here (1,421 and 1,133) are ~3.5x larger than the walk-forward-relevant
counts implied by the earlier `monthly_breakdown.csv` / `cap_effect_comparison.md` —
this is the intended effect of the sizing amendment, not a bug. One architectural
caveat carried over unchanged from the existing multi-instance engine: "current
equity" for sizing is tracked independently per symbol×timeframe sub-backtest (each
starts at the same $1,000), not as one shared portfolio equity curve across all 15
combos — this was already true before this change and is out of scope here.

## Window scheme

**6-month train / 2-month test, rolled forward by 2 months.** The "train" segment is
not fit to anything (no tunable parameters); it only pushes the first reported window
past the thinnest, earliest slice of history. Test windows tile the remainder of the
~2.7-year span back-to-back. Chosen because: (a) at each session's typical trade rate
(~35-65 session-qualifying trades/month), a 2-month window comfortably clears the
≥30-trade minimum-sample rule almost every time, while (b) still giving enough
independent windows (12 full + 1 partial tail) to judge whether the edge is spread out
or lucky, rather than either 1 giant window (no information on consistency) or
month-sized windows (too many would fail the sample-size floor, as seen in the earlier
monthly breakdown).

## dynamic_rr_btc15m — session = Sydney,Tokyo (00:00–06:00 UTC)

Data span: 2023-12-20 → 2026-07-04.

| # | Window | Trades | Net Expectancy $/trade | Total P&L $ | Win % | Status |
|---|---|---|---|---|---|---|
| 1 | 2024-06-20 → 2024-08-20 | 99 | -9.53 | -943.06 | 11.1 | NEG |
| 2 | 2024-08-20 → 2024-10-20 | 100 | 31.48 | 3148.35 | 23.0 | POS |
| 3 | 2024-10-20 → 2024-12-20 | 101 | 17.03 | 1719.85 | 24.8 | POS |
| 4 | 2024-12-20 → 2025-02-20 | 99 | -3.85 | -380.94 | 13.1 | NEG |
| 5 | 2025-02-20 → 2025-04-20 | 88 | 0.60 | 53.11 | 23.9 | POS |
| 6 | 2025-04-20 → 2025-06-20 | 87 | 1.85 | 160.79 | 13.8 | POS |
| 7 | 2025-06-20 → 2025-08-20 | 102 | -7.18 | -732.09 | 12.7 | NEG |
| 8 | 2025-08-20 → 2025-10-20 | 102 | 18.14 | 1850.61 | 12.7 | POS |
| 9 | 2025-10-20 → 2025-12-20 | 109 | -2.14 | -233.49 | 14.7 | NEG |
| 10 | 2025-12-20 → 2026-02-20 | 92 | 27.38 | 2518.87 | 14.1 | POS *(contains Jan 2026)* |
| 11 | 2026-02-20 → 2026-04-20 | 82 | -4.93 | -403.98 | 15.9 | NEG |
| 12 | 2026-04-20 → 2026-06-20 | 131 | 8.95 | 1172.73 | 20.6 | POS |
| 13 | 2026-06-20 → 2026-07-04 | 29 | -10.70 | -310.26 | 13.8 | INSUFFICIENT_SAMPLE |

### Verdict — dynamic_rr_btc15m

1. **7 net-positive / 5 net-negative** of 12 sufficient-sample windows.
2. **Spread, not carried by Jan-2026.** Best window (#2, +$3148.35, 39.7% of the
   $7930.73 total) predates Jan-2026 entirely. Removing it leaves +$4782.38; removing
   the top 2 (#2 and the Jan-2026 window #10) still leaves +$2263.51 across the other
   10 windows. The most recent window (#12) is positive and outside the Jan spike.
3. **Verdict: ROBUST.** No single window is load-bearing, and the peak isn't the
   recent/suspicious one. Mean window expectancy +$6.48/trade (stdev $13.31) — a real,
   if modest, edge distributed across the timeline.

## smart_money_concepts_luxalgo — session = London,NewYork (13:00–16:00 UTC)

Data span: 2023-12-19 → 2026-07-04.

| # | Window | Trades | Net Expectancy $/trade | Total P&L $ | Win % | Status |
|---|---|---|---|---|---|---|
| 1 | 2024-06-19 → 2024-08-19 | 68 | 33.18 | 2256.01 | 30.9 | POS |
| 2 | 2024-08-19 → 2024-10-19 | 91 | 11.91 | 1083.65 | 17.6 | POS |
| 3 | 2024-10-19 → 2024-12-19 | 71 | 0.77 | 54.77 | 11.3 | POS |
| 4 | 2024-12-19 → 2025-02-19 | 82 | 1.82 | 149.33 | 17.1 | POS |
| 5 | 2025-02-19 → 2025-04-19 | 78 | 8.94 | 697.12 | 15.4 | POS |
| 6 | 2025-04-19 → 2025-06-19 | 59 | -10.88 | -642.03 | 10.2 | NEG |
| 7 | 2025-06-19 → 2025-08-19 | 78 | 8.56 | 667.74 | 15.4 | POS |
| 8 | 2025-08-19 → 2025-10-19 | 83 | 9.51 | 789.18 | 22.9 | POS |
| 9 | 2025-10-19 → 2025-12-19 | 64 | -13.43 | -859.47 | 9.4 | NEG |
| 10 | 2025-12-19 → 2026-02-19 | 109 | 23.90 | 2605.41 | 11.0 | POS *(contains Jan 2026)* |
| 11 | 2026-02-19 → 2026-04-19 | 81 | -11.18 | -905.36 | 11.1 | NEG |
| 12 | 2026-04-19 → 2026-06-19 | 86 | -2.83 | -243.78 | 14.0 | NEG |
| 13 | 2026-06-19 → 2026-07-04 | 16 | -3.45 | -55.20 | 18.8 | INSUFFICIENT_SAMPLE |

### Verdict — smart_money_concepts_luxalgo

1. **8 net-positive / 4 net-negative** of 12 sufficient-sample windows (a better
   win-window ratio than dynamic_rr_btc15m by count alone).
2. **Concentrated, and Jan-2026 IS carrying the result.** Best window IS the Jan-2026
   window (#10, +$2605.41, 46.1% of the $5652.57 total). Removing it leaves only
   +$3047.17 — under half the total survives. Removing the top 2 (#10 and #1) leaves
   just **+$791.16 spread across the other 10 windows** (~$79/window — effectively
   flat). The three most recent non-Jan windows (#9, #11, #12) are all negative,
   suggesting the non-Jan edge is decaying, not persisting.
3. **Verdict: FRAGILE** (not NOISE — early windows #1–#5 were consistently positive
   and the mean is positive). Despite the superficially better win-window ratio, ~46%
   of total P&L sits in one window, the edge collapses to near-flat once the top 2
   windows are removed, and the most recent non-Jan windows are negative. Combined with
   the pre-existing caveat that this strategy's fractal-pivot detection only
   approximates the original 848-line indicator (already flagged as "the weaker and
   less certain of the two" edges in `reports/cap_effect_comparison.md`), this does not
   clear the bar for being called a robust edge.

## Bottom line

| | dynamic_rr_btc15m | smart_money_concepts_luxalgo |
|---|---|---|
| Net-positive windows | 7 / 12 | 8 / 12 |
| Best single window | +$3148.35 (Aug–Oct 2024, **not** Jan-2026) | +$2605.41 (Jan-2026, 46% of total) |
| Survives removing best window? | Yes, comfortably (+$4782) | Yes, barely (+$3047, <50% of total) |
| Survives removing top 2 windows? | Yes (+$2264) | Barely (+$791, ~flat) |
| Recent (non-peak) windows | Mixed, most recent is positive | Most recent 3 (excl. Jan) are negative |
| **Verdict** | **ROBUST** | **FRAGILE** |
