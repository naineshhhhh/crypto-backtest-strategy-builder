# Strategy 11 — Fib Extension Breakout

> Contract spec for the crypto backtesting project. Source: `specs/pine/strategy_11_fib_extension_breakout.pine`
> (Pine v5 `strategy`, provided verbatim). True `strategy` — entries/stops/targets author-declared.
>
> **STATUS: Phase-1 spec. Ambiguities in §7 are OPEN and awaiting your ruling — no code yet.**

---

## 1. Summary

A **momentum-continuation breakout**. After an impulse leg A→B (via `pivothigh/pivotlow(5,5)`),
price retraces to a point **C** inside the **0.382–0.618** zone; a close **beyond B** in the
original impulse direction triggers entry. Stop sits just past C (buffered by ½·ATR); there are
**two targets** — a **1.272 extension (partial close, default 50%)** and a **1.618 extension**
(remainder). 1-at-a-time (`position_size==0` gated). Long and short (mirror).

---

## 2. Entry conditions

### Parameters (inputs)
| Var | Default | Meaning |
| --- | --- | --- |
| `pivotLeft` / `pivotRight` | `5` / `5` | pivot lookback/lookforward |
| `retrLo` | `0.382` | shallow retrace bound for C |
| `retrHi` | `0.618` | deep retrace bound for C |
| `ext1` | `1.272` | target-1 extension |
| `ext2` | `1.618` | target-2 extension |
| `atrLen` | `14` | ATR length (stop buffer) |
| `atrMult` | `0.5` | ATR stop-buffer multiplier |
| `partialPct` | `50` | **% of qty closed at target 1** |

### Core series
```
ph = pivothigh(high,5,5); pl = pivotlow(low,5,5)
on ph:  A = nz(pl[1], A);  B = ph;  C = na;  waitingBreakoutLong  = true,  waitingBreakoutShort = false
on pl:  A = nz(ph[1], A);  B = pl;  C = na;  waitingBreakoutShort = true,  waitingBreakoutLong  = false
legRange = |A - B|
// While waiting long, track deepest low inside [B-legRange*0.618, B-legRange*0.382] as C (min low);
// while waiting short, track highest high inside the mirrored band as C (max high).
longBreakout  = waitingBreakoutLong  and not na(C) and close > B
shortBreakout = waitingBreakoutShort and not na(C) and close < B
```

### Orders
```
if longBreakout  and position_size==0:  entry ExtLong;  waitingBreakoutLong  = false
if shortBreakout and position_size==0:  entry ExtShort; waitingBreakoutShort = false
```

---

## 3. Exit conditions

```
longStop = C - ATR*0.5           longTgt1 = B + legRange*(1.272-1)   longTgt2 = B + legRange*(1.618-1)
(short mirror off B with + ATR buffer)

if position_size>0:  exit ExtLongExit1(stop=longStop[1], limit=longTgt1[1], qty_percent=partialPct)
                     exit ExtLongExit2(stop=longStop[1], limit=longTgt2[1])
```
- **Stop (native):** `C ∓ 0.5·ATR`. → `Signal.stop`. Engine applies tighter-of 2×ATR as always.
- **Two take-profits (partial scale-out):** 50% at 1.272 ext, remainder at 1.618 ext. → see §7.1.
- Exit levels are referenced as `[1]` (prior-bar) and the source series are `na` except on the
  breakout bar — persistence is ambiguous, see §7.3.

---

## 4. Position sizing / pyramiding

Pine header sizing ignored (project engine owns it). `position_size==0` gate **is** present →
1-at-a-time, never flips (re-arms only on the next confirmed pivot). The **partial exit** does not
map to the engine's whole-position, one-row-per-trade model — §7.1.

---

## 5. Timeframe assumptions & repaint audit

- **Timeframe:** chart-native; 5m/15m/1h. %/structure-based ⇒ cross-symbol OK.
- **HTF / `barstate`:** NONE.
- **Pivots:** `(5,5)` — confirmed `pivotRight` bars late; non-repainting **iff** built causally
  (see strategy_10 §5/§7.6 — same requirement here).
- **Warmup:** needs A, B and a C inside the zone before any breakout; `A` in particular is often
  never set (see §7.2), pushing first valid trade late or never.
- **REPAINT-RISK count: 0**, conditional on causal pivots and the `[1]`-exit interpretation (§7.3).

---

## 6. TradingView-specific features that don't map to Python

Cosmetic: `plot(B...)`, `plot(C..., style=circles)`, `initial_capital`, `commission_*`,
`percent_of_equity`. `qty_percent` / two-`strategy.exit` scale-out is a real engine-semantics
question (§7.1), not cosmetic.

---

## 7. AMBIGUITIES (rulings applied 2026-07-11 — see §8)

1. **Partial / scale-out exit (THE big one — analog of strategy_09's points-TP issue).**
   The script closes `partialPct=50%` at the 1.272 target, the rest at 1.618, via two
   `strategy.exit` calls. The project engine is **whole-position, one row per trade** (CLAUDE.md
   Analysis Layer); the existing 8-strategy dataset shows `target`-type exits *never fire at all*.
   **Ruling needed:** (a) collapse to a single target — 1.272 (T1) *or* 1.618 (T2) *or* a
   blended/weighted target — and log one trade; (b) actually implement partial exits (two trade-log
   rows / a `qty_fraction` column, larger engine change — and per CLAUDE.md the engine is
   single-authored in the main session, not here); or (c) trail: T1, then move stop to breakeven,
   exit remainder at T2. This is the decisive ruling for this strategy.
2. **`A = nz(pl[1], A)` — impulse start is almost never set (likely bug).** `A` is meant to be the
   swing that started the impulse, but it reads `pl[1]` (a pivot-low value on the *bar before* the
   pivot-high confirms) — which is `na` on essentially every bar, so `nz(..., A)` keeps the stale
   prior `A` (initially `na`). Result: `legRange` is frequently `na`/wrong and breakouts never
   arm. **Ruling needed:** honor the literal Pine (accept few/no trades), or repair `A` to the
   last confirmed opposite pivot (`lastSwingLow`/`lastSwingHigh`), which is the evident intent?
3. **`[1]`-indexed exit levels with `na` gaps.** `longStop`/`longTgt*` are `na` except on the
   breakout bar, yet exits are placed **every** in-position bar using `longStop[1]` etc. In Pine a
   re-issued `strategy.exit` with `na` retains the prior level; the net effect is "use the breakout
   bar's stop/targets, held constant." **Ruling needed:** confirm the engine should capture
   stop = `C−0.5·ATR` and the two targets **at the entry bar** and hold them fixed for the trade
   (my read), rather than literally re-deriving `[1]` each bar.
4. **Stop-and-reverse vs 1-at-a-time.** Gate is `position_size==0`, so it's 1-at-a-time and does
   not flip. But `waitingBreakout*` is only cleared on entry and only re-armed by the *next* pivot
   — so after an exit the strategy is idle until a fresh pivot. **Ruling needed:** confirm "no
   re-entry into the same leg after exit" is intended (I read yes).
5. **Same-bar dual pivot / `nz(ph[1])` symmetry.** Same edge as strategy_10 §7.7. **Ruling
   needed:** tie-break policy.
6. **Cross-symbol scope.** As strategy_10 §7.1 — run all three symbols? *(My read: yes.)*
7. **Causal pivot implementation + known-answer test.** As strategy_10 §7.6. **OPEN.**

---

## 8. Resolution status — RULINGS APPLIED 2026-07-11

| # | Ambiguity | Ruling |
|---|---|---|
| 1 | Partial / scale-out exit model | **RESOLVED** — collapse to a **single target @ 1.272 extension** (T1); log one trade. `partialPct` and the 1.618 (T2) leg are dropped (no partials, no engine change) |
| 2 | `A = nz(pl[1], A)` stale-impulse bug | **RESOLVED** — **repair to intent**: `A` = last confirmed *opposite* pivot (`lastSwingLow` for an up-impulse, `lastSwingHigh` for a down-impulse), not `pl[1]`/`ph[1]` |
| 3 | `[1]` exit levels / `na` persistence | **RESOLVED** — capture stop = `C ∓ 0.5×ATR` and target = 1.272 ext **at the breakout/entry bar**, held fixed for the trade (engine re-anchors the distance to the fill) |
| 4 | 1-at-a-time / no same-leg re-entry | **RESOLVED** — yes: 1-at-a-time **per symbol** (self-track, no flip); no re-entry until a fresh pivot re-arms `waitingBreakout*` |
| 5 | Same-bar dual pivot tie-break | **RESOLVED** — last-writer-wins, mirroring Pine statement order |
| 6 | Cross-symbol scope | **RESOLVED** — all 3 symbols × 5m/15m/1h |
| 7 | Causal pivot impl + unit test | **RESOLVED** — causal streaming pivot + known-answer test (shared with strategy_10/12) |

**Baseline (v1)** = single-target (1.272) breakout, `A` repaired to intent, 0.382–0.618 retrace zone for C,
stop `C∓0.5·ATR`. Native stop → `Signal.stop`; engine tighter-of 2×ATR applies. **Ready for implementation.**

**Variant v2 (ruling change 2026-07-12):** single whole-position target at the **1.618** extension
instead of 1.272 — everything else from ruling #1 unchanged (still one target, no partials; `A`
repaired). Rationale: 1.272 sits very close to B, giving a structurally low R:R (~0.3); 1.618 tests
whether a further target improves it. Logged as a **distinct strategy** `fib_extension_breakout_v2_1618`
(class `FibExtensionBreakoutV2_1618`) so the v1 (1.272) result is retained for comparison; the v1
ruling in row #1 stays as-is.
