# Strategy 12 — Fib Confluence Reversal

> Contract spec for the crypto backtesting project. Source: `specs/pine/strategy_12_fib_confluence_reversal.pine`
> (Pine v5 `strategy`, provided verbatim). True `strategy` — entries/stops/targets author-declared.
>
> **STATUS: Phase-1 spec. Ambiguities in §7 are OPEN and awaiting your ruling — no code yet.**

---

## 1. Summary

A **two-scale fib-confluence reversal**. It computes retracement levels from a **short** swing
(`pivots 5,5`) and a **long** swing (`pivots 15,15`). When a short-swing level lands within a
tolerance (**0.35% of price**) of a long-swing level, that price band is a **confluence zone**. A
reversal candle (**pin bar or engulfing**) that wicks into the zone triggers a counter-trend
entry. Stop beyond the zone (± 0.75·ATR); target is the nearest short-swing structure
(recent short-swing high for longs, low for shorts). 1-at-a-time (`position_size==0` gated).

---

## 2. Entry conditions

### Parameters (inputs)
| Var | Default | Meaning |
| --- | --- | --- |
| `pivotLeftShort` / `pivotRightShort` | `5` / `5` | short-swing pivots |
| `pivotLeftLong` / `pivotRightLong` | `15` / `15` | long-swing pivots |
| `fibLevel` | `0.618` | primary fib level checked |
| `fibLevelAlt` | `0.5` | alternate fib level checked |
| `tolerancePct` | `0.35` | confluence tolerance, **% of price** |
| `atrLen` | `14` | ATR length |
| `atrMult` | `0.75` | ATR stop-buffer multiplier |

### Core series
```
shortHigh/shortLow = last confirmed pivothigh/pivotlow(5,5)
longHigh /longLow  = last confirmed pivothigh/pivotlow(15,15)
shortRange = shortHigh-shortLow;  longRange = longHigh-longLow
// Buy-side (support) levels from each swing's HIGH, at 0.618 and 0.5:
shortFibDn/A = shortHigh - shortRange*{0.618,0.5};  longFibDn/A = longHigh - longRange*{0.618,0.5}
// Sell-side (resistance) levels from each swing's LOW, mirror.
tol(px) = px * tolerancePct/100
confluenceBuyZone  = any |shortFibDn{,A} - longFibDn{,A}| <= tol(close)   // 4-way OR
confluenceSellZone = any |shortFibUp{,A} - longFibUp{,A}| <= tol(close)
buyZonePrice  = (shortFibDn + longFibDn)/2      // NB: always the 0.618 pair (see §7.2)
sellZonePrice = (shortFibUp + longFibUp)/2
```

### Signal
```
bullPinBar = lowerWick > body*1.5 and close>open;   bearPinBar = upperWick > body*1.5 and close<open
bullEngulf = close>open and close[1]<open[1] and close>open[1] and open<close[1]  (bear mirror)
touchedBuyZone  = low  <= buyZonePrice + tol(close)  and low  >= buyZonePrice - shortRange*0.3
touchedSellZone = high >= sellZonePrice - tol(close) and high <= sellZonePrice + shortRange*0.3
longCondition  = confluenceBuyZone  and touchedBuyZone  and (bullPinBar or bullEngulf) and not na(buyZonePrice)
shortCondition = confluenceSellZone and touchedSellZone and (bearPinBar or bearEngulf) and not na(sellZonePrice)
```

---

## 3. Exit conditions

```
longStop = buyZonePrice - ATR*0.75      shortStop = sellZonePrice + ATR*0.75
longTarget = shortHigh                  shortTarget = shortLow
if longCondition  and position_size==0:  entry ConflLong;  exit(stop=longStop,  limit=longTarget)
if shortCondition and position_size==0:  entry ConflShort; exit(stop=shortStop, limit=shortTarget)
```
- **Stop (native):** zone ∓ 0.75·ATR → `Signal.stop` (engine tighter-of 2×ATR applies).
- **Target:** recent short-swing high (long) / low (short) → `Signal.target`. **May be on the
  wrong side of entry** — see §7.3.

---

## 4. Position sizing / pyramiding

Pine header sizing ignored (project engine owns it). `position_size==0` gate present → 1-at-a-time,
no flip. No re-entry management beyond that.

---

## 5. Timeframe assumptions & repaint audit

- **Timeframe:** chart-native; 5m/15m/1h. Tolerance and levels are %/structure-based ⇒ cross-symbol OK.
- **HTF / `barstate`:** NONE.
- **Pivots:** two scales, `(5,5)` and `(15,15)` — the long swing confirms **15 bars late**;
  non-repainting only if built causally (as strategy_10 §5). Longer warmup than 10/11.
- **Warmup:** needs one confirmed pivot high AND low at *each* scale before ranges are non-`na`;
  ATR(14).
- **REPAINT-RISK count: 0**, conditional on causal pivots.

---

## 6. TradingView-specific features that don't map to Python

Cosmetic: `plot(..., style=circles)` zone markers, `initial_capital`, `commission_*`,
`percent_of_equity`. Logic is §2–§3.

---

## 7. AMBIGUITIES (rulings applied 2026-07-11 — see §8)

1. **"Swing" is ill-defined; `shortRange`/`longRange` can be negative.** `shortHigh` and `shortLow`
   are simply the *most recent* confirmed pivot high and pivot low — they need not bracket a
   coherent swing and may print in either order. If the last low is above the last high,
   `shortRange<0` and every derived fib level (and the `-shortRange*0.3` touch band) inverts into
   nonsense. **Ruling needed:** define a swing properly (e.g. require high-then-low or low-then-high
   adjacency / `range>0`), or accept the literal last-high/last-low reading and just guard
   `range>0`? This governs whether the zones mean anything.
2. **Zone price ignores which pair triggered confluence.** `confluenceBuyZone` is a 4-way OR over
   {0.618, 0.5}×{short, long}, but `buyZonePrice` is **hard-wired to the 0.618 pair**
   `(shortFibDn+longFibDn)/2`. If confluence fired on the 0.5 (alt) levels, the traded zone is a
   *different* price than the levels that actually confluenced. **Ruling needed:** price the zone
   from the specific pair that satisfied the tolerance (intent), or keep the literal 0.618-only
   midpoint?
3. **Target may be on the wrong side of entry (needs a fallback, like strategy_09).** For a long,
   `longTarget = shortHigh`; if the most recent short-swing high is *below* the entry, the limit is
   already through → instant/degenerate exit (or engine rejects it). No validity check exists.
   **Ruling needed:** add a fallback (skip the trade / use an R-multiple target / require
   `target>entry`)? Same shape as strategy_09's "stop `na`/wrong-side → fixed-stop fallback."
4. **Touch-band lower bound `buyZonePrice - shortRange*0.3`.** Ties the allowed wick depth to
   `shortRange` (which can be tiny or negative — see §7.1). **Ruling needed:** keep as-is or
   normalize (e.g. ATR-based band)?
5. **Cross-symbol scope.** Run all three symbols? *(My read: yes — everything is %/structure.)*
6. **Causal two-scale pivots + known-answer test.** As strategy_10 §7.6, for both `(5,5)` and
   `(15,15)`. **OPEN.**
7. **Same-bar dual pivot tie-break** at either scale. As strategy_10 §7.7. **OPEN.**

---

## 8. Resolution status — RULINGS APPLIED 2026-07-11

| # | Ambiguity | Ruling |
|---|---|---|
| 1 | "Swing" definition / negative range | **RESOLVED** — swing = most-recent confirmed pivot high & pivot low at each scale, **guarded `range > 0`**: when `shortRange ≤ 0` or `longRange ≤ 0`, no zone/entry that bar (skip) |
| 2 | Zone price vs triggering fib pair | **RESOLVED** — honor literal Pine: `buyZonePrice = (shortFibDn+longFibDn)/2` (the 0.618 pair), regardless of which pair satisfied confluence. ⚠️ **Geometry-affecting; kept literal per "yes to the rest" — flagged for review, easy to switch to "price from the triggering pair" if desired** |
| 3 | Target wrong-side-of-entry fallback | **RESOLVED** — **require target beyond entry**: skip the trade if `longTarget ≤ entry` (long) / `shortTarget ≥ entry` (short); no degenerate instant-exit trades (analog of strategy_09's stop fallback) |
| 4 | `shortRange`-scaled touch band | **RESOLVED** — keep literal Pine band (`buyZonePrice − shortRange×0.3`); well-defined under the `range>0` guard (#1) |
| 5 | Cross-symbol scope | **RESOLVED** — all 3 symbols × 5m/15m/1h |
| 6 | Causal two-scale pivots + unit test | **RESOLVED** — causal streaming pivot at (5,5) and (15,15) + known-answer test |
| 7 | Same-bar dual pivot tie-break | **RESOLVED** — last-writer-wins per scale, mirroring Pine statement order |

**Baseline** = 0.618/0.5 two-scale confluence (tol 0.35% of price), pin-bar/engulfing trigger,
zone∓0.75·ATR stop, short-swing structure target (guarded beyond entry). Native stop → `Signal.stop`;
engine tighter-of 2×ATR applies. **Ready for implementation** (with #2 flagged for possible revisit).
