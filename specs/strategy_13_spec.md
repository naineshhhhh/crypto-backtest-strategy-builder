# Strategy 13 — Inside Candle Breakout (15m)

> Contract spec for the crypto backtesting project. Source: `specs/pine/strategy_13_inside_candle_breakout_15m.pine`
> (Pine v5 `strategy`, provided verbatim). True `strategy` — entries/stops/targets author-declared.
>
> **STATUS: Phase-1 spec. Ambiguities in §7 are OPEN and awaiting your ruling — no code yet.**

---

## 1. Summary

An **inside-bar (volatility-contraction) breakout**, explicitly **designed for the 15-minute
chart** (name + a runtime warning if TF ≠ 15m). An inside bar is fully contained in the prior
"mother" bar's range. On the first inside bar the mother's high/low are latched; a **close beyond
the mother's range** (with an optional EMA(50) trend filter, default ON, and an oversized-range
filter) triggers entry. Stop = opposite side of the mother bar; target = **R-multiple × mother-bar
range** (default 2×). Pattern disarms after 10 bars or on entry. 1-at-a-time (`position_size==0`).

---

## 2. Entry conditions

### Parameters (inputs)
| Var | Default | Meaning |
| --- | --- | --- |
| `rMultiple` | `2.0` | target = `close ± motherRange × rMultiple` |
| `maxMotherRangeATRx` | `3.0` | reject mother bars wider than `ATR×3` |
| `atrLen` | `14` | ATR length |
| `useTrendFilter` | `true` | require close beyond EMA(50) in trade direction |
| `emaLen` | `50` | EMA length |
| `allowLongs` / `allowShorts` | `true` / `true` | direction gates |
| `requireTFis15` | `true` | show a warning label if chart TF ≠ `"15"` (cosmetic) |

### Core series
```
isInsideBar = high <= high[1] and low >= low[1]
// Arm on the FIRST inside bar of a run; mother = the bar before it (bar[1] of the inside bar):
if isInsideBar and not isInsideBar[1]:  motherHigh=high[1], motherLow=low[1], patternArmed=true, armedBar=bar_index
if patternArmed and (bar_index - armedBar) > 10:  patternArmed=false      // 10-bar staleness
motherRange = motherHigh - motherLow
rangeOk     = not na(motherRange) and motherRange <= ATR*maxMotherRangeATRx
trendOkLong = not useTrendFilter or close>ema(50)   (short mirror)
longBreakout  = patternArmed and rangeOk and close>motherHigh and allowLongs  and trendOkLong
shortBreakout = patternArmed and rangeOk and close<motherLow  and allowShorts and trendOkShort
```

### Orders
```
if longBreakout  and position_size==0:  entry InsideLong;  exit(stop=motherLow,  limit=longTarget);  patternArmed=false
if shortBreakout and position_size==0:  entry InsideShort; exit(stop=motherHigh, limit=shortTarget); patternArmed=false
```

---

## 3. Exit conditions

```
longStop = motherLow          shortStop = motherHigh
longTarget  = close + motherRange*rMultiple      shortTarget = close - motherRange*rMultiple
```
- **Stop (native):** opposite side of the mother bar → `Signal.stop` (engine tighter-of 2×ATR applies).
- **Take-profit:** `close ± motherRange × 2` → `Signal.target`. **Note:** this is 2× the *mother-bar
  range*, not 2× the trade's *actual risk* (`close − motherLow`, which is larger since `close >
  motherHigh`) — the realized reward:risk is therefore **< 2R** despite the `rMultiple` name (§7.2).

---

## 4. Position sizing / pyramiding

Pine header sizing ignored (project engine owns it). `position_size==0` gate present → 1-at-a-time,
no flip. `patternArmed` cleared on entry, so no immediate re-entry on the same pattern.

---

## 5. Timeframe assumptions & repaint audit

- **Timeframe:** **designed for 15m** (name + `requireTFis15` warning). Project standard is
  5m/15m/1h — scope decision needed, §7.1.
- **`request.security()` / HTF:** NONE. **`barstate.*`:** `barstate.islast` used **only** to draw
  the cosmetic TF-warning label — no logic/lookahead impact.
- **Inside-bar / breakout:** all causal (`high[1]`, `low[1]`, `close>motherHigh` at close);
  engine fills next-bar open. No pivots, no repaint. Purely bar-local + latched mother levels.
- **Warmup:** EMA(50) + ATR(14).
- **REPAINT-RISK count: 0.**

---

## 6. TradingView-specific features that don't map to Python

Cosmetic / ignorable: `label.new` TF-warning (via `barstate.islast`), `plotshape` inside-bar
marker, `plot(motherHigh/Low)`, `initial_capital`, `commission_*`, `percent_of_equity`. Logic is §2–§3.

---

## 7. AMBIGUITIES (rulings applied 2026-07-11 — see §8)

1. **Timeframe scope (the strategy_09-style scope question).** The script is named "15m" and
   raises a warning off 15m; the project otherwise runs 5m/15m/1h. **Ruling needed:** restrict T1
   to **15m only** (honor the design, analogous to strategy_09's BTC-only restriction), or run the
   full 5m/15m/1h set and report the 15m row as the baseline? *(My read: 15m-only baseline, others
   optional/flagged.)* Symbols are unrestricted (range/ATR-based ⇒ cross-symbol OK).
2. **"R-multiple" target is 2× range, not 2× risk.** `longTarget = close + 2×motherRange`, but risk
   = `close − motherLow` (≥ motherRange, since entry requires `close>motherHigh`). So the true R:R
   is below the nominal `rMultiple`, and it varies with how far past the mother high the breakout
   closed. **Ruling needed:** keep faithful to the Pine (target = k×range off `close`), or
   re-anchor the target to a true k×risk (`entry + k×(entry−motherLow)`)?
3. **Target/stop anchored to `close` vs engine fill.** Pine sets `longTarget = close + …` on the
   signal bar's close, but the engine fills at **next-bar open**. Stop is a fixed level
   (`motherLow`) so it's fill-agnostic; the target is `close`-relative. **Ruling needed:** compute
   the target off the Pine signal-bar `close` (literal) or off the engine's actual fill price
   (consistent with how sizing re-anchors)? Small but affects every trade's target.
4. **Mother-bar staleness vs breakout window.** Pattern disarms 10 bars after arming or on entry;
   a *second* inside bar within the run does **not** re-latch a new mother (guarded by `not
   isInsideBar[1]`). **Ruling needed:** confirm "first inside bar of a run only, 10-bar window" is
   intended (I read yes).
5. **Equality in inside-bar test.** `high<=high[1] and low>=low[1]` counts an *equal* high/low as
   inside. **Ruling needed:** keep inclusive, or require strict containment?
6. **Both-direction breakout on one bar is impossible** (a single close can't be both `>motherHigh`
   and `<motherLow`), so no long/short tie-break is needed here — noted for completeness.

---

## 8. Resolution status — RULINGS APPLIED 2026-07-11

| # | Ambiguity | Ruling |
|---|---|---|
| 1 | 15m-only vs full 5m/15m/1h scope | **RESOLVED** — **15m-only baseline** (all 3 symbols at 15m). 5m/1h optional/flagged, not part of the baseline matrix |
| 2 | "R-multiple" = 2× range vs 2× risk | **RESOLVED** — honor literal Pine: target = `close ± motherRange × rMultiple` (2× *range*, not 2× risk) |
| 3 | Target anchored to `close` vs fill | **RESOLVED** — engine handles it: the target *distance* (`motherRange×2`) is captured at the decision close and re-anchored to the fill by the engine (consistent with sizing); no strategy-side change needed |
| 4 | First-inside-bar / 10-bar window semantics | **RESOLVED** — yes: arm only on the first inside bar of a run (`isInsideBar and not isInsideBar[1]`); disarm after 10 bars or on entry |
| 5 | Inclusive vs strict inside-bar test | **RESOLVED** — inclusive, mirroring Pine (`high<=high[1] and low>=low[1]`) |
| 6 | Long/short same-bar tie-break | N/A — impossible by construction |

**Baseline** = 15m only, first-inside-bar breakout of the mother range, EMA(50) filter ON,
oversized-range filter (≤3×ATR), stop = opposite mother side, target = 2× mother range. Native stop →
`Signal.stop`; engine tighter-of 2×ATR applies. **Ready for implementation.**
