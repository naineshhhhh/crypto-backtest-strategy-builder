# Phase 3 — Adversarial Lookahead Audit

> Every place in `src/engine/` where information from bar N+1 or later could
> conceivably leak into a bar-N decision, and why each is safe. Decisions in
> scope: (a) entry signal generation, (b) sizing/stop/target computation,
> (c) exit triggers, (d) funding application, (e) trade-log labeling.

## 1. Indicator precomputation (ATR over the whole series upfront)

`self.atr = atr_wilder(...)` is computed once, over the entire bars array,
before the loop starts. **Looks** risky (whole-series precompute) but is safe:
Wilder's RMA is a strictly causal recursion — `atr[i]` depends only on
`atr[i-1]` and `TR[i]`, and `TR[i]` depends only on `high[i], low[i], close[i],
close[i-1]`. By induction, `atr[i]` is a pure function of bars `0..i` only.
Precomputing the array is a vectorization, not a data leak — it's mathematically
identical to computing it incrementally bar-by-bar inside the loop.

## 2. `BarContext` index bounds

`context.close/high/low/open` read `arrays[...][i]`; `context.closes(n)` /
`highs(n)` / `lows(n)` slice `[max(0, i-n+1) : i+1]`. The upper bound is always
`i+1` (exclusive) — index `i+1` is structurally unreachable through this
object, no matter how large a window a strategy requests. This is the primary
lookahead-prevention mechanism in the engine.

## 3. Signal uses bar i's own close — is that itself a leak?

No. CLAUDE.md rule 1: "decisions on bar N may only use data through bar N's
close." The signal check happens after bar i's OHLC is fully known (we're
processing bar i sequentially), and it does not use bar i's own *open* to fill
(that would be same-bar, a real leak) — the fill happens one full iteration
later, using bar i+1's open.

## 4. Sizing distance/qty frozen at signal time, not recomputed at fill time

`pending_entry["decision_price"]` and `["atr_value"]` are captured from bar i
(the signal bar) and stored in a dict. The fill happens during the *next*
iteration (where the loop variable is now i+1), but `sizing.resolve_stop_and_size`
is called with the **frozen dict values**, never with the new iteration's own
`c` or `self.atr[i]`. Verified by direct code inspection: the sizing call site
only references `pending_entry[...]`, never the enclosing scope's live bar
variables. This is the subtlest point in the engine — worth re-checking on any
future refactor.

## 5. Intrabar stop/target check uses the bar's own H/L

Checking whether bar i's H/L crossed a stop/target level that was fixed at a
prior bar's entry is not a leak — the level was set using only past data, and
we're asking "did bar i (already fully known) touch it," using bar i's own
extremes. Never bar i+1's H/L for a bar-i decision.

## 6. Funding timestamp matching

`_funding_events_between(prev_ts, ts)` uses `index > prev_ts` and `index <= ts`
— strictly bounded by the *current* bar's own timestamp. A funding event dated
after `ts` can never be pulled in, regardless of how much future funding history
is preloaded into `self.funding` (the full funding series is loaded upfront,
same as indicators — safe for the same reason: access is timestamp-bounded at
the point of use, not by how much data exists in memory).

## 7. Liquidation equity check uses the current bar's close

Evaluated after intrabar stop/target checks, using bar i's own close (same-bar,
not future). **Separate, non-lookahead limitation worth flagging honestly**:
liquidation is checked once per bar at the close, not continuously intrabar —
a breach-and-recovery within the same bar would be missed. This is a fidelity
approximation (documented), not a temporal leak.

## 8. `is_oos_flag` uses the full dataset length

`split_idx = int(len(bars) * 0.7)` is computed from the total row count at
construction time. This does not feed back into any trading decision (entry,
exit, sizing, PnL) — it is a post-hoc label for analysis only. Knowing the
total data length in advance is unavoidable and harmless *for this purpose*
since it never influences the bar-by-bar walk-forward. Important distinction:
the engine cannot and does not enforce "don't tune parameters on OOS results" —
that discipline (CLAUDE.md rule 3) is a Phase 4/6+ process responsibility, not
a mechanical guarantee this engine provides.

## 9. Session/weekday/month/event-day labeling

Computed from `entry_ts` alone — a timestamp that has already occurred by the
time the trade is logged (logging only happens at exit, strictly after entry).
Pure calendar arithmetic on a known historical value. Safe.

## 10. Trade-log "notional" uses actual fill price, not the sizing-time estimate

The log is written in `_close_position`, which only ever runs at or after exit
— strictly after entry, strictly after the signal. Recording the true fill
price there is accurate historical reporting, not a leak, since it doesn't
feed back into any earlier decision.

## 11. Warmup gating

`if not np.isnan(self.atr[i])` gates the strategy call entirely — no signal
can be generated while ATR is unseeded (bars 0-12, 0-indexed), so no position
can ever open on a NaN-derived stop distance. Implements CLAUDE.md rule 5.

## 12. Off-by-one check on the deferred-fill mechanism

Traced explicitly: signal decided in iteration i, stored in `pending_entry`,
consumed at the *start* of iteration i+1 using that iteration's `open`. The
guard `i + 1 < n` additionally prevents a signal on the last bar from creating
an unfillable pending entry.

## 13. Concurrent/stacked positions

Each `Position` carries its own entry price, qty, stop, fees, funding, MAE/MFE
— no cross-position state sharing that could introduce a temporal leak between
independently-opened positions.

## 14. Pure helper functions (`costs.py`, `sizing.py`)

`apply_slippage`, `taker_fee`, `funding_cost`, `resolve_stop_and_size` take only
explicit scalar arguments — no access to bars, context, or any mutable engine
state. Structurally incapable of seeing anything, past or future.

## Forward-looking risk for Phase 4 (not a Phase-3 bug, but a governance note)

The engine's safety guarantee holds only as long as strategy implementations
use *only* the `BarContext` object handed to `on_bar`. Nothing stops a
carelessly-written Phase-4 strategy from holding its own reference to the full
bars DataFrame (e.g., via a constructor argument) and reading ahead. Two
mitigations for Phase 4:
- Convention: strategy modules should only ever receive `BarContext`, never
  the raw bars DataFrame.
- Any indicator a strategy precomputes over the full series (mirroring the
  ATR pattern here) must be verified causal — no `.shift(-k)`, no
  `rolling(..., center=True)`. The known-answer unit test CLAUDE.md rule 5
  mandates per indicator serves double duty here: a lookahead bug typically
  shows up as a numeric mismatch against the hand-computed reference at the
  warmup boundary.

## Summary

No lookahead bias found in the Phase 3 engine. One documented, non-lookahead
fidelity limitation (liquidation checked once per bar at close, not
continuously intrabar). One process note for Phase 4 (strategy modules must
only consume `BarContext`).
