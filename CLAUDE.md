# Crypto Backtesting & Strategy Builder

Backtest 8 TradingView Pine strategies on Delta Exchange India historical data (Python),
then evolve them: (T1) run as-is across timeframes, (T2) permute/combine, (T3) derive new
patterns. All results must survive out-of-sample validation before being called "edges".

## Non-Negotiable Rules (read every session)

1. **No lookahead bias — ever.** Decisions on bar N may only use data through bar N's close.
   Fills execute at bar N+1 open. Never use a bar's high/low/close to trigger an intrabar
   action decided on that same bar unless modeling a stop/limit whose level was set earlier.
2. **Costs always modeled.** Taker fee (config, default 0.05%), slippage (config, default
   2 bps BTC / 3 bps ETH / 5 bps SOL), funding on positions held across funding timestamps.
   Every trade log row carries THREE PnL columns: `pnl_gross`, `pnl_net_fees`,
   `pnl_net_all` (fees + slippage + funding).
3. **OOS validation is mandatory.** Chronological split: first 70% in-sample (IS), last 30%
   out-of-sample (OOS). Anything tuned/selected/discovered on IS must be reported with its
   OOS result side by side. Never present an IS-only number as a finding.
4. **Minimum sample rule.** Any slice-level claim (session, weekday, event-day, combo)
   requires ≥ 30 trades in that slice, else label it `INSUFFICIENT_SAMPLE`.
5. **Every indicator gets a known-answer unit test** (hand-computed or reference values).
   Match TradingView semantics: Wilder's smoothing for RSI/ATR, proper EMA seeding, warmup
   bars excluded from signals.
6. **Raw data is immutable.** Never edit/overwrite raw candle parquet files; corrections go
   in the loader layer. Incremental updates only append.
7. **Ask before assuming.** If a Pine script is ambiguous, STOP and list the ambiguity for
   the user instead of guessing.

## Trading Spec

- Instruments: BTCUSD, ETHUSD, SOLUSD perpetuals on Delta Exchange **India**
  (`https://api.india.delta.exchange`).
- Timeframes to backtest: 5m, 15m, 1h. HTF confirmation (4h/1d) allowed as a variant.
- History: maximum available per symbol×timeframe, up to 3 years. Report actual coverage.
- Accounting currency: **USD**.
- Capital: $1,000. Long and short. Multiple concurrent positions allowed in backtests
  (the live "1 position at a time" rule is FUTURE-ONLY — note it, don't implement it).
- Position sizing (risk-based, `sizing_mode` in `config/backtest.yaml`, THREE options):
  1. Stop: EVERY trade always has one — no stopless trades, ever, in any mode. The
     fallback stop (2 × ATR(14), config; alternative: fixed %) is computed on every
     entry. Effective stop = the TIGHTER of {strategy's native stop, fallback}, so the
     fallback is a permanent max-loss backstop even when a script defines its own stop.
     Never invent stops inside Pine logic; fallback lives locally in the engine.
  2. Current equity (all modes) = **realized balance only** = starting capital + sum of
     `pnl_net_all` of CLOSED trades. Floating PnL of open positions is never used for
     sizing (it IS still used, separately, by the existing total-equity liquidation
     backstop below — the two checks are independent).
  3. `fixed_static` (baseline only, kept for comparison): risk $50/trade; notional cap
     fixed at $6,250 (computed once off the $1,000 starting capital, never recomputed).
  4. `fixed_scaled` (**default**): risk $50/trade; notional cap =
     `notional_cap_pct_of_buying_power` (0.25) × `leverage` (25) × current equity,
     **recomputed at every entry**. Identical to `fixed_static` at account inception
     ($1,000 equity → same $6,250 cap) and scales with realized P&L afterward.
  5. `percent_equity`: risk = 5% × current equity (also recomputed every entry); same
     equity-scaled notional cap as `fixed_scaled`.
  6. Qty = risk_amount / stop_distance_usd. If qty notional exceeds the mode's notional
     cap, clamp to cap — that trade then risks less than its target risk amount, which
     is accepted; the trade log records whether this clamp bound (`cap_binding`).
  7. Equity floor: if realized equity ≤ 0, stop opening new trades (log the skip as
     `equity_floor_breached` in `engine.skipped_entries`); already-open positions are
     unaffected and continue to be managed by their stops/targets/the liquidation
     backstop as normal.
- Margin: model **cross margin**. Liquidation is simulated as a backstop
  (approx. wallet-balance exhaustion), but the strategy stop should almost always bind.
- Funding: applied at Delta's funding timestamps (8h) for positions held across them.

## Data Layer

- Source: Delta India only. Endpoint `GET /v2/history/candles`
  (params: symbol, resolution, start, end — unix seconds). Public data; no key needed,
  but rate limits apply (weight-based, 5-min window, 429 on breach). Paginate in
  time-window chunks, ~2000 candles/request; retry with backoff on 429.
- Storage: parquet under `data/raw/{symbol}/{timeframe}/`, partitioned by month.
  Dedup on timestamp. Also fetch funding-rate history and mark-price candles.
- Updater: `scripts/update_data.py` — one-time backfill, then incremental append from the
  last stored timestamp per symbol×timeframe. Detect and log gaps.
- Indicators are computed in Python at load time, never stored in raw files.

## Analysis Layer

- The **per-trade log is the centerpiece**: one row per trade with columns —
  strategy, variant, timeframe, symbol, direction, entry/exit ts & px, stop, qty, notional,
  equity_at_entry, notional_cap_at_entry, cap_binding (bool — did the notional clamp
  actually reduce this trade's size), 3 PnL columns, MAE/MFE, session
  (Sydney/Tokyo/London/NewYork, UTC-defined, SINGLE label from the ENTRY timestamp
  only — never exit/lifetime; overlaps resolved by the daily-cycle tiebreak
  Sydney>Tokyo>London>NewYork, see config/sessions.yaml), weekday, month,
  month_start/end flag, event_day flag (from `config/events.yaml`), is_oos flag.
- All slicing (blanket / session / weekday×month / event-day / interactions) = filters over
  this one table. Report conditional edges: P(win|A), P(win|B), P(win|A∧B) with sample sizes,
  so interaction effects (e.g. "post-event AND Friday") are distinguishable from single factors.
- Metrics priority: expectancy/trade → profit factor → max drawdown → win rate →
  **trade count** → Sharpe. Always show trade count next to any metric.
- Outputs: per-trade CSV/parquet, equity curves (PNG + HTML), master comparison table
  (strategy × timeframe × symbol, IS vs OOS side by side).
- Sizing-mode comparison (per `sizing_mode`, in addition to the standard metrics above):
  % of trades where `cap_binding` was true, and max effective leverage
  (`notional / equity_at_entry`) ever reached. For `fixed_static` specifically, report how
  high effective leverage drifted during the worst drawdown — that drift is the reasoning
  for why `fixed_scaled` is the default over `fixed_static`.

## Engine

- Hand-rolled **event-driven** engine: iterate bars, signals on close, fills next-bar open
  (with slippage), stops/TPs checked intrabar against H/L with conservative tie-break
  (if a bar touches both stop and target, assume STOP hit first).
- One shared engine + one `Strategy` interface. All 8+ strategies implement the same
  interface. Never write per-strategy backtest loops.
- vectorbt may be added LATER for parameter sweeps only, and any vectorbt result must be
  reconciled against the event engine on a sample before trusted.

## Repo Layout

```
crypto-backtest-strategy-builder/
├── CLAUDE.md
├── .env                # secrets — NEVER commit; read-only Delta key only
├── config/             # fees, slippage, sizing, sessions, events.yaml
├── data/raw/           # immutable parquet
├── src/
│   ├── data/           # delta client, updater, loaders
│   ├── indicators/     # RSI, EMA, ATR, ... each with known-answer tests
│   ├── engine/         # event-driven backtester, costs, sizing, margin
│   ├── strategies/     # one module per strategy, common interface
│   ├── analysis/       # trade-log slicing, conditional edges, OOS compare
│   └── report/         # equity curves, comparison tables
├── specs/              # plain-English strategy contracts (Phase 1 output)
├── tests/
└── scripts/            # update_data.py, run_backtest.py, run_matrix.py
```

## Workflow & Ops

- Python 3.11+, `python-dotenv`, pandas, pyarrow, requests, pytest, matplotlib/plotly.
- Trading API keys never enter this repo. Data work uses a read-only key at most.
- Write unit tests alongside every module; run `pytest` before declaring a phase done.
- Phase gates: do NOT advance phases without explicit user approval.
  Phases: 0 scaffold → 1 strategy specs (specs only, no code) → 2 data layer →
  3 engine → 4 strategies → 5 validation/OOS → 6 reporting/analysis →
  7 T2 combinations → 8 T3 discovery. T2/T3 findings require OOS + min-sample to be reported.
- Use subagents only for parallel READ work (e.g., analyzing the 8 Pine scripts
  simultaneously). The engine and data layer are single-authored in the main session.

## Change Control Log

- **2026-07-12 — strategy_11 ruling change as a NEW VARIANT: `fib_extension_breakout_v2_1618`
  (single target @ 1.618 ext, vs v1's 1.272). v1 retained for comparison.** Ruling #1's
  single whole-position target moved 1.272 → **1.618**; everything else unchanged (one
  target, no partials; `A` repaired to the last opposite pivot). Implemented as a distinct
  strategy (`FibExtensionBreakoutV2_1618` subclass in
  `src/strategies/strategy_11_fib_extension_breakout.py`, `name="fib_extension_breakout_v2_1618"`)
  so the v1 (1.272) result in `matrix_capital100k_tc2.csv` is untouched. Spec note added to
  `specs/strategy_11_spec.md` §8. Re-run under the current OC/TC-2% / R-5%-of-TC model, $100k,
  OOS-reset ON, ruled scope BTC/ETH/SOL × 5m/15m/1h (9 combos):
  `scripts/matrix_fib_extension_v2_1618.py` → `reports/matrix_fib_extension_v2_1618.csv`.
  **Result (OOS Edge = win_dec×R:R − 1):** v2 improves Edge in **9/9 combos** (mean OOS Edge
  **−0.70 vs v1 −0.83**; R:R ~0.48–0.67 vs v1 ~0.29–0.39) — but **both variants remain
  net-negative; 0 positive-Edge combos for either.** Win% trades off (v2 higher on 5m/15m,
  lower on 1h). Gate: 0 liquidations. **Not surfaced in the app** — comparison/record only;
  app still shows v1. No cherry-pick: full IS/OOS table in `matrix_fib_extension_v2_1618.csv`.

- **2026-07-12 — MCPT/SL-0.25% model RETIRED; OC/TC-2% / R-5%-of-TC adopted as the
  SINGLE active lens. Strategy set narrowed to the 4 new Fibonacci/structure strategies
  (10-13); strategies 1-9 retired from view.** The 2026-07-10 $100k MCPT-5% / SL-0.25%
  lens is retired (like the $1k and $10k-static lenses before it) and is now the only
  lens the app shows.
  | Lever | Value |
  |---|---|
  | `capital_usd` (Overall Capital, OC) | 100,000 |
  | Trading Capital (TC) | **2% of current realized equity**, recomputed each entry |
  | risk per trade | 5% of TC = **0.10% of equity** (~$100 at inception) → `percent_equity`, `risk_pct_equity=0.001` |
  | notional cap | 6.25 × TC = **0.125 × equity** → `notional_cap_pct=0.005` × `leverage=25` |
  | fallback stop | 2×ATR(14); effective = tighter-of(native, fallback) |
  | IS/OOS | 70/30 chronological, **OOS equity-reset ON** (OOS starts fresh at $100k, does not inherit IS's decayed/compounded balance) |
  **Reason:** further refined risk model — smaller risk fraction (TC 2% vs the retired
  MCPT 5%) — and focus narrowed to the 4 new Fibonacci-based strategies; prior 9 retired
  from view. Because cap (12.5% of equity) < equity always, notional can never exceed
  equity. **Liquidation gate PASSED: 0 liquidations, 0 combos with notional>equity across
  all 30 combos.**
  **Strategies 10-13** (`specs/strategy_1[0-3]_spec.md`, rulings applied 2026-07-11):
  10 `fib_retracement_continuation`, 11 `fib_extension_breakout` (single target @1.272; `A`
  repaired to the last opposite pivot), 12 `fib_confluence_reversal` (guards: swing `range>0`,
  target-beyond-entry), 13 `inside_candle_breakout_15m` (15m-only baseline). New modules under
  `src/strategies/` + `src/strategies/fib_common.py` (causal `StreamingPivot` + `PositionTracker`);
  known-answer tests `tests/test_fib_pivots.py`. Scope: 10/11/12 = BTC/ETH/SOL × 5m/15m/1h;
  13 = BTC/ETH/SOL × 15m. **strategy_10 is 1-at-a-time PER SYMBOL** (BTC/ETH/SOL trade
  independently — each engine instance is one symbol×timeframe — never account-wide netting).
  **Engine change (additive, default-off):** `BacktestEngine(oos_equity_reset=False)` — when
  True, realized equity (for sizing + liquidation/floor) is scoped to the current IS/OOS
  regime by each trade's entry side, so OOS starts fresh at `initial_capital`. Default keeps
  the pre-existing single continuous curve → **all existing lenses/results unchanged**; test
  `tests/test_engine_oos_equity_reset.py`. Does NOT modify `config/backtest.yaml` or sizing
  defaults.
  **Run:** `scripts/matrix_capital100k_tc2.py` (standalone; engine params only) →
  `reports/matrix_capital100k_tc2.csv`, `reports/strategy_review_real_tc2.csv`,
  `reports/walk_forward_combo_tc2.csv`. **App rebuild:** canonical
  `reports/strategy_review_real.csv` + `walk_forward_combo.csv` regenerated from 10-13 only
  and copied to `~/ryoiki-tenkai-app/`; `generate_app.py` `STRATEGY_ORDER` + lens label +
  `STATUS` verdict map updated; re-rendered `strategy_review_app.html` (strategies=4, 70,269
  trades). **Clean display/data filter — strategies 1-9 code/data/parquets remain in the repo
  and git history, just not rendered.** (Logged here in CLAUDE.md; no `project-master-document.md`.)

- **2026-07-10 — SINGLE sizing model adopted: $100k / equity-scaled MCPT. $1k and
  $10k-static lenses RETIRED.** Earlier capital/SL allotment was reconsidered as a
  mistake; the app now shows this one lens only (Capital toggle removed).
  | Lever | Value |
  |---|---|
  | `capital_usd` | 100,000 |
  | MCPT (per-trade slice) | 5% of **current realized equity** (recomputed each entry, not frozen) |
  | risk per trade | 5% of MCPT = **0.25% of equity** (`percent_equity`, risk_pct_equity=0.0025) |
  | notional cap | 0.25×25×MCPT = **6.25×MCPT = 0.3125×equity** (notional_cap_pct=0.0125 × leverage 25) |
  | fallback stop | 2×ATR(14), qty = risk/stop_distance |
  **Reason:** refined risk model — equity-scaled capital slice instead of a static cap.
  Because both risk and cap scale with realized equity (cap always 31.25% of equity < equity),
  notional can never exceed equity. **Liquidation gate PASSED: 0 liquidations, 0 combos with
  notional>equity across all 135 combos** — confirms it does NOT reproduce the $10k static-cap
  bug. Script `scripts/matrix_capital100k_pctequity.py` (does not modify config or engine);
  outputs `reports/matrix_capital100k_pctequity.csv`, `reports/strategy_review_real_100k.csv`,
  `reports/walk_forward_combo_100k.csv`. App: `strategy_review_real.csv` / `walk_forward_combo.csv`
  rebuilt from this data; leaderboard now defaults to Edge Score sort. Old `$1k` and
  `$10k-static` datasets/scripts/lens code REMAIN in the repo (git history) for reference, just
  not surfaced. Note: metrics match the earlier fixed_scaled $1k lens (R:R/Edge are size-invariant),
  so the smart_money_concepts edge (BTCUSD 1h Edge +0.60 OOS, ETHUSD 1h +0.13, BTCUSD 15m +0.07)
  is confirmed real, not a sizing artifact. Logged in CLAUDE.md (no `project-master-document.md`).

- **2026-07-10 — New sizing LENS (ADDITIVE; existing fixed_scaled results untouched).**
  | Lever | Old | New |
  |---|---|---|
  | `capital_usd` | 1,000 | **10,000** |
  | `risk_per_trade_usd` | 50 (≈5% of capital) | 50 (**0.5% of capital**) |
  | notional cap basis | fixed_scaled (0.25×25×*current equity*) | **STATIC $6,250** (0.25×25×1,000 original base; NOT equity-scaled) |
  | fallback stop | 2×ATR(14) | unchanged |
  **Reason:** user found 5% risk/trade too aggressive. Implemented as `fixed_static`
  sizing at `initial_capital=10,000` via `scripts/matrix_capital10k_static.py` (does NOT
  modify `config/backtest.yaml` or the engine). Full 9×3×5 matrix, 70/30 IS/OOS. Outputs:
  `reports/matrix_capital10k_static.csv`, `reports/strategy_review_real_10k.csv`,
  `reports/walk_forward_combo_10k.csv`. Surfaced in the Ryoiki Tenkai app as a separate
  **Capital** toggle ($1k·5% vs $10k·0.5%); existing views unchanged.
  ⚠️ **Reintroduces a static (non-equity-scaled) notional cap — the shape of the sizing
  bug fixed 2026-07-07.** Result: **15 combos LIQUIDATED, 30 combos had trade notional >
  shrinking equity** during losing streaks (heavy-loser 5m/15m combos blow the $10k account
  in-sample → 0 OOS trades; treat those OOS slices as INSUFFICIENT_SAMPLE). Note: logged
  here in CLAUDE.md's Change Control Log because `project-master-document.md` does not exist.

- **2026-07-09 — Session tag is now a single label, entry-time only.** Replaces the
  previous overlap-flagged combined labels (e.g. `Sydney,Tokyo`). Each trade's
  `session` is derived from its ENTRY timestamp and resolved to exactly one session;
  genuine overlaps use the daily-cycle tiebreak Sydney>Tokyo>London>NewYork.
  Engine: `src/engine/sessions.py` (`sessions_for_timestamp` -> `session_for_timestamp`,
  priority-based), caller `src/engine/backtest.py`. Documented in `config/sessions.yaml`;
  known-answer test `tests/test_sessions_single.py`. Existing persisted trade-log
  parquets under `reports/` were re-tagged from `entry_ts` (no engine re-run — session
  is a pure function of entry time). No consumer parsed the old comma label, so no
  downstream parsing changed; slice granularity goes 7 labels -> 4.

- **2026-07-07 — Sizing spec amendment: `sizing_mode` (fixed_static / fixed_scaled /
  percent_equity).** `fixed_scaled` is now the default, replacing the old single fixed-cap
  scheme (now kept only as `fixed_static`, baseline-only). Current equity for all modes is
  realized-only (closed trades' `pnl_net_all`, no floating PnL); an equity-floor gate stops
  new entries once realized equity ≤ 0. Trade log gained `equity_at_entry`,
  `notional_cap_at_entry`, `cap_binding`. Engine (`src/engine/sizing.py`,
  `src/engine/backtest.py`) and `config/backtest.yaml` updated; unit test added in
  `tests/test_engine_sizing_modes.py`. Full 15-combo matrix has NOT been re-run yet under
  the new modes — pending explicit go-ahead.
