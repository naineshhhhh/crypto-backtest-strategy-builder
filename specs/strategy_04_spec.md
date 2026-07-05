# Strategy 04 — Smart Money Concepts [LuxAlgo] (contract spec)

> Source: `specs/pine/Smart Money Concepts [LuxAlgo].rtf` (converted with `textutil` to plain
> text, 848 lines). Line numbers below refer to that converted text and are reliable (the RTF
> converted cleanly to a normal `//@version=5` Pine listing); where a reference is to a logical
> block rather than a single line it is written as "line ~NNN".
>
> **This is an `indicator()`, NOT a `strategy()`** (declared line 5:
> `indicator('Smart Money Concepts [LuxAlgo]', ... overlay = true, ...)`). It plots market
> structure (BOS/CHoCH), order blocks, fair value gaps, equal highs/lows, premium/discount
> zones and MTF levels. It contains **no entry, exit, stop, target, or sizing logic of its own.**
> Everything in Section 2 is an explicit *derivation* from the indicator's own internal boolean
> event flags (the `alerts` UDT, lines 156–172, and the `alertcondition` calls, lines 827–846),
> not an author-declared trading strategy.

---

## 1. One-paragraph summary

Smart Money Concepts detects discretionary "smart money" price-action structures and marks them
on the chart. Its engine tracks swing pivots (lookback 50) and faster "internal" pivots
(lookback fixed at 5), and each time the candle **close crosses a stored pivot level** it stamps
the event as a **BOS** (Break of Structure — a break in the direction of the prevailing trend,
i.e. trend continuation) or a **CHoCH** (Change of Character — the first break against the
prevailing trend, i.e. a reversal). Around those breaks it also records **order blocks** (the
extreme candle inside the leg that produced the break) and monitors their later **mitigation**,
detects three-bar **fair value gaps (FVG)**, **equal highs/lows**, and derives **premium/discount
zones** from the trailing range. As an indicator it only raises boolean alerts; a tradeable
interpretation (used here) is to treat a **bullish structure break (BOS/CHoCH) as a long trigger
and a bearish structure break as a short trigger**, with order-block mitigation and FVG formation
as optional confluence/alternative triggers.

---

## 2. EXACT entry conditions (DERIVED — see banner above)

**Derivation statement:** The script declares no entries. The conditions below are derived
one-to-one from the indicator's own internal event booleans set inside `displayStructure()`
(lines 551–612), `deleteOrderBlocks()` (lines 481–500) and `drawFairValueGaps()` (lines
634–649), and exposed as `alertcondition`s (lines 827–846). No new logic is introduced; each
candidate maps to exactly one flag the script itself computes.

### 2.0 Shared primitives (all referenced by the triggers)

- **Leg / pivot detection** — `leg(size)` (lines 337–346):
  `newLegHigh = high[size] > ta.highest(size)`, `newLegLow = low[size] < ta.lowest(size)`.
  Returns `BEARISH_LEG(0)` / `BULLISH_LEG(1)`. A pivot is confirmed with a **`size`-bar lag**
  (the pivot sits at `bar_index[size]`, `time[size]`, price `high[size]`/`low[size]`).
  `startOfNewLeg/startOfBullishLeg/startOfBearishLeg` (lines 351–361) fire on `ta.change(leg)`.
- **Pivot storage** — `getCurrentStructure(size, equalHighLow, internal)` (lines 409–457) writes
  the confirmed pivot into `swingHigh/swingLow` (swing) or `internalHigh/internalLow` (internal)
  UDTs (`currentLevel`, `lastLevel`, `crossed=false`, `barTime`, `barIndex`).
- **Invocation (line 782–783):** swing pivots use `getCurrentStructure(swingsLengthInput, false)`
  with **`swingsLengthInput = 50`** (input, line 95, `minval 10`); internal pivots use
  `getCurrentStructure(5, false, true)` — **internal size is hard-coded to 5** (line 783).
- **Structure-break engine** — `displayStructure(internal)` (lines 551–612), run for internal
  (line 789) and swing (line 792).
- **Trend state:** `internalTrend.bias` and `swingTrend.bias` (`BULLISH=+1`, `BEARISH=-1`,
  init `0`; UDTs lines 251–253). Updated to `BULLISH` on a bullish break (line 579) and
  `BEARISH` on a bearish break (line 604).
- **Confluence filter** — `internalFilterConfluenceInput` (input `false`, line 85). When true,
  `bullishBar`/`bearishBar` (lines 555–557) gate internal breaks by candle body-vs-wick geometry:
  `bullishBar = high - max(close,open) > min(close,open - low)` and the bearish mirror. Off by
  default.

### 2.1 LONG entry candidates

**Candidate L1 — Internal bullish structure break (primary; internal size = 5).**
Fires when, in `displayStructure(internal=true)` (line 568):
`ta.crossover(close, internalHigh.currentLevel) and not internalHigh.crossed and extraCondition`
where for internal `extraCondition = internalHigh.currentLevel != swingHigh.currentLevel and
bullishBar` (line 565; `bullishBar` is `true` unless the confluence filter is on).
On fire: `internalTrend.bias := BULLISH`, and the tag is chosen `t_rend.bias == BEARISH ? CHoCH :
BOS` (line 569), setting exactly one of:
- `currentAlerts.internalBullishCHoCH` (prior internal trend was bearish → reversal), line 572, **or**
- `currentAlerts.internalBullishBOS` (prior internal trend not bearish → continuation), line 573.

**Candidate L2 — Swing bullish structure break (swing size = 50).**
Same crossover in `displayStructure(internal=false)` against `swingHigh.currentLevel` (line 568),
`extraCondition = true` for swing (line 565). Sets `currentAlerts.swingBullishCHoCH` /
`swingBullishBOS` (lines 575–576). `swingTrend.bias := BULLISH`.

**Candidate L3 — Bullish order-block mitigation (optional confluence / mean-reversion).**
In `deleteOrderBlocks()` (line 493):
`bullishOrderBlockMitigationSource < eachOrderBlock.barLow and eachOrderBlock.bias == BULLISH`
sets `currentAlerts.internalBullishOrderBlock` / `swingBullishOrderBlock` (lines 496–498).
`bullishOrderBlockMitigationSource = orderBlockMitigationInput == CLOSE ? close : low`
(line 313; default `HIGHLOW` → uses `low`). NOTE the semantic ambiguity flagged in §7:
this event means price traded **below** a bullish OB (OB removed/invalidated), despite the
alert string "Bullish Internal OB Breakout".

**Candidate L4 — Bullish FVG formation (optional).**
In `drawFairValueGaps()` (line 641):
`bullishFairValueGap = currentLow > last2High and lastClose > last2High and barDeltaPercent >
threshold and newTimeframe` → `currentAlerts.bullishFairValueGap := true` (line 645). See §5 for
the `request.security(..., lookahead_on)` repaint issue on `currentHigh/currentLow/last2High/...`.

### 2.2 SHORT entry candidates (exact mirrors)

**Candidate S1 — Internal bearish structure break (size = 5).** Line 593:
`ta.crossunder(close, internalLow.currentLevel) and not internalLow.crossed and extraCondition`,
internal `extraCondition = internalLow.currentLevel != swingLow.currentLevel and bearishBar`
(line 590). Tag `t_rend.bias == BULLISH ? CHoCH : BOS` (line 594). Sets
`currentAlerts.internalBearishCHoCH` / `internalBearishBOS` (lines 597–598). `internalTrend := BEARISH`.

**Candidate S2 — Swing bearish structure break (size = 50).** Same crossunder vs
`swingLow.currentLevel`, `extraCondition = true` (line 590). Sets `swingBearishCHoCH` /
`swingBearishBOS` (lines 600–601). `swingTrend := BEARISH`.

**Candidate S3 — Bearish order-block mitigation (optional).** Line 487:
`bearishOrderBlockMitigationSource > eachOrderBlock.barHigh and eachOrderBlock.bias == BEARISH`,
`bearishOrderBlockMitigationSource = orderBlockMitigationInput == CLOSE ? close : high`
(line 311; default `HIGHLOW` → `high`). Sets `internalBearishOrderBlock` / `swingBearishOrderBlock`
(lines 490–492).

**Candidate S4 — Bearish FVG formation (optional).** Line 642:
`bearishFairValueGap = currentHigh < last2Low and lastClose < last2Low and -barDeltaPercent >
threshold and newTimeframe` → `currentAlerts.bearishFairValueGap` (line 648).

### 2.3 Order-block construction parameters (needed if L3/S3 are used)

- OB stored in `storeOrdeBlock()` (lines 507–525) at the extreme parsed bar of the break leg:
  for a bullish break, the bar with min `parsedLow` in `[pivot.barIndex, bar_index)`; for bearish,
  the bar with max `parsedHigh` (lines 513–518).
- `parsedHigh/parsedLow` (lines 321–323) are swapped on high-volatility bars:
  `highVolatilityBar = (high - low) >= 2 * volatilityMeasure` (line 319);
  `parsedHigh = highVolatilityBar ? low : high`, `parsedLow = highVolatilityBar ? high : low`.
- `volatilityMeasure = orderBlockFilterInput == ATR ? ta.atr(200) : ta.cum(ta.tr)/bar_index`
  (lines 315–317; input default `ATR`, line 102).
- Display counts: internal `= 5`, swing `= 5` (`internalOrderBlocksSizeInput`,
  `swingOrderBlocksSizeInput`, lines 99, 101; range 1–20). Storage keeps up to 100 (line 523).

### 2.4 Entry timing / fill rule (per CLAUDE.md, not from Pine)

All structure-break triggers are `ta.crossover`/`ta.crossunder` **on `close`** → the boolean is
known **at bar N close**. Per CLAUDE.md rule 1, decision on bar N close, **fill at bar N+1 open**.
The FVG/OB flags are likewise close-confirmed on the chart timeframe (subject to §5 caveats).

---

## 3. EXACT exit conditions

**The script defines NO exit, NO stop-loss, NO take-profit, and NO trailing stop.** There is no
`strategy.exit`, `strategy.close`, stop level, target level, or trailing-stop variable anywhere
in the file (it is an `indicator()`; searched the whole listing). The only "trailing" construct
is `trailing`/`updateTrailingExtremes()` (lines 709–713) which trails the running high/low purely
to draw strong/weak high-low lines and premium/discount zones — it is **not** a trailing stop.

- **Stop-loss:** **NO NATIVE STOP — fallback stop will apply per CLAUDE.md** (2 × ATR(14) or the
  configured fixed %, taking the tighter of native-vs-fallback; here there is no native, so the
  fallback binds on every trade).
- **Take-profit:** none defined.
- **Signal-based exit (derivation candidate only, mirrors §2):** the natural in-script exit for a
  long is the **opposite structure break** — a bearish CHoCH/BOS on the same tier (internal for
  L1, swing for L2), i.e. `internalTrend`/`swingTrend` flipping to `BEARISH` (lines 604 / 601).
  Symmetric for shorts. This is a derived interpretation, not author-declared; it is listed as an
  ambiguity in §7 (#7) because the script never states which tier's flip closes a position.

---

## 4. Position sizing / pyramiding

**N/A — indicator only, no sizing logic.** There is no `strategy()` declaration, no
`strategy.entry`, no `qty`, `pyramiding`, `default_qty_*`, or `strategy.risk.*` anywhere in the
file. Sizing is supplied entirely by the backtest engine per CLAUDE.md ($50 risk, qty =
$50 / stop_distance, notional cap $6,250).

---

## 5. Timeframe assumptions, HTF data, barstate, repaint analysis

### Timeframe assumptions
- Runs on the **chart timeframe**. CLAUDE.md targets 5m / 15m / 1h (with 4h/1d HTF variants).
- **Warmup:** `ta.atr(200)` (line 315) needs ~200 bars; swing lookback 50 (line 95); internal
  lookback 5. Exclude at least the first ~200 bars from signals.
- Optional MTF inputs: FVG timeframe (`fairValueGapsTimeframeInput`, default `''` = chart, line
  116) and Daily/Weekly/Monthly level overlays (lines 121–129, all default **off**).

### `request.security()` / HTF / barstate / repaint inventory

1. **REPAINT-RISK — FVG `request.security` with `barmerge.lookahead_on` (line 635).**
   `request.security(syminfo.tickerid, fairValueGapsTimeframeInput, [close[1],open[1],time[1],
   high[0],low[0],time[0],high[2],low[2]], lookahead = barmerge.lookahead_on)`. With
   `lookahead_on`, if `fairValueGapsTimeframeInput` is set to a **higher** timeframe, this pulls
   the HTF bar's *final* values before that HTF bar has closed → forward-looking bias in
   `currentHigh/currentLow/last2High/last2Low` and hence in L4/S4.
   *Non-repainting translation:* compute the FVG **on the chart timeframe only** from the 3-bar
   pattern using bars that are already closed (`high[2]`, `low[2]`, `close[1]`, `high`, `low` at
   bar N); if an HTF FVG is wanted, request that HTF series with **`lookahead_off`** and only use
   values from HTF bars that have fully closed as of chart bar N. Never let an FVG appear on a bar
   before its third (completing) bar has closed.

2. **REPAINT-RISK — MTF level overlays `request.security` with `lookahead_on` (line 667),
   `drawLevels()`.** `[high[1],low[1],time[1],time]` on D/W/M. Cosmetic (draws prior-period
   high/low lines) and **not** used by any entry candidate, but it is forward-looking. If ever
   promoted to a signal input, translate to `lookahead_off` + last *closed* HTF period.

3. **REPAINT-RISK (structural) — swing/internal pivots are confirmed with a `size`-bar lag**
   (`leg()`, lines 337–346; pivots stamped at `bar_index[size]`). On the **realtime/forming**
   bar the current leg can still flip, so a pivot and any label drawn from it can appear, move, or
   vanish until `size` bars have elapsed. On closed historical bars the offset is deterministic
   (not a repaint). *Non-repainting translation:* only treat a pivot as existing once its `size`
   confirmation bars have fully closed; never backfill or relocate a pivot on later bars.

4. **REPAINT-RISK (event confirmation) — BOS/CHoCH triggers.** The break itself is
   `ta.crossover/crossunder(close, level)` evaluated at bar close (lines 568, 593), which is
   non-repainting *for the trigger bar*. The repaint exposure is indirect: the *level* being
   crossed comes from a lag-confirmed pivot (#3) and the BOS-vs-CHoCH label depends on the mutable
   `internalTrend/swingTrend` state. *Non-repainting translation:* count a BOS/CHoCH as confirmed
   only once its triggering bar has **closed** and its underlying pivot is already confirmed;
   never repaint or re-label historical breaks when later structure forms.

5. **REPAINT-RISK — order-block detection/mitigation on the realtime bar.** `deleteOrderBlocks()`
   (lines 481–500) evaluates mitigation using the **current bar's** `close`/`high`/`low` (via the
   mitigation sources, lines 311–313), so on a forming bar an OB can flip to "mitigated" and back
   intrabar. *Non-repainting translation:* evaluate OB creation and mitigation only on closed bars
   (decision at close, fill next open). Note the box *drawing* is deferred to
   `barstate.islastconfirmedhistory or barstate.islast` (line 803) — cosmetic only.

6. **`barstate.*` usages:**
   - `barstate.isfirst` (line 302) — one-time allocation of OB boxes. Cosmetic.
   - `barstate.islastconfirmedhistory or barstate.islast` (line 803) — defers OB box drawing to
     the last bar. Cosmetic (drawing only), no logic effect on the flags.
   - `barstate.islastconfirmedhistory or (barstate.isrealtime and newBar)` (line 814) — gates MTF
     level drawing; combined with `varip currentBarIndex/lastBarIndex/newBar` (lines 293–295,
     810–812). Realtime-recalculation construct; affects only the (cosmetic, lookahead) MTF lines.

7. **`ta.cum` running statistics (evolve over the whole series):**
   `ta.cum(ta.tr)/bar_index` (line 317, RANGE order-block filter) and the FVG auto-threshold
   `ta.cum(math.abs(...))/bar_index * 2` (line 639). Not a lookahead repaint, but these are
   **path-dependent, growing averages** — their value at a given bar depends on all prior bars, so
   an IS-tuned run and a full-history run give slightly different thresholds at the same
   timestamp. Flag for IS/OOS reproducibility (compute causally, bar-by-bar).

8. **`modeInput` HISTORICAL vs PRESENT** (line 76) — PRESENT deletes older drawings
   (lines 373–374, 396–398, 471–473). Cosmetic only; does not change any boolean flag.

---

## 6. TradingView-specific features that don't map to Python

Focusing on logic-affecting behavior (drawing objects — `label`, `line`, `box`, `plotcandle`,
zones, MTF lines, EQH/EQL — are cosmetic and ignored for the backtest):

1. **`request.security(..., barmerge.lookahead_on)`** (lines 635, 667) — the only genuinely
   logic-affecting TV construct. Must be reimplemented causally (see §5 #1, #2). This is the
   single most important item to get right.
2. **`varip` variables + `barstate.isrealtime`/`newBar`** (lines 293–295, 810–814) — TV's
   realtime-vs-historical dual execution model. In a bar-closed Python backtest there is no
   "realtime forming bar", so this collapses to "evaluate once per closed bar"; only the (ignored)
   MTF overlays depend on it.
3. **`ta.crossover`/`ta.crossunder`** (lines 568, 593) — direct pandas equivalent
   (`prev<=level & curr>level`); must seed correctly and respect warmup so the first cross isn't
   spurious.
4. **`ta.atr(200)`, `ta.tr`, `ta.cum`, `ta.highest`, `ta.lowest`, `ta.change`, `ta.highest/lowest`
   inside `leg()`** — map to Python indicators; ATR must use **Wilder's smoothing** per CLAUDE.md
   rule 5, and `ta.highest(size)`/`ta.lowest(size)` include the current bar (window of `size`
   bars ending at the current bar) — replicate that window exactly.
5. **UDT arrays & `array.slice/indexof/binary_search_rightmost/unshift/pop`** (order-block and
   MTF machinery, lines 507–525, 679–687) — plain data-structure work in Python; no TV magic, but
   the OB "extreme parsed bar" selection and the `parsedHigh/Low` volatility swap (lines 319–323)
   must be reproduced precisely if L3/S3 are implemented.
6. **`alertcondition`** (lines 827–846) — TV alert plumbing; in Python these become the boolean
   signal columns directly. (Note the copy-paste bug in the alert *messages* — swing BOS/CHoCH
   strings say "Internal…", lines 832–833 — affects text only, not the flags.)

---

## 7. AMBIGUITIES (do not resolve silently — for user decision)

1. **Which flag is THE entry?** The indicator emits four structure-break families
   (internal-BOS, internal-CHoCH, swing-BOS, swing-CHoCH) per direction, plus OB-mitigation and
   FVG-formation. It never declares which one(s) constitute an entry. Options span from "internal
   CHoCH only (reversal)" to "any swing BOS (continuation)" to combinations. Needs a decision.
2. **Internal (size 5) vs swing (size 50) tier.** Internal breaks are frequent/noisy; swing
   breaks are rare/strong. Which tier drives entries (and whether both run as separate variants)?
3. **BOS vs CHoCH selection.** Both come from the same crossover; the label depends only on prior
   trend (CHoCH = first counter-trend break = reversal; BOS = continuation). Trade reversals,
   continuations, or both? Also §7-#15 edge case below.
4. **Order-block event semantics.** The alert is named "…OB Breakout / Price broke … OB"
   (lines 837–840) but the code (`deleteOrderBlocks`, lines 487–500) fires when price trades
   **beyond and invalidates** the OB (bullish OB when `low`/`close` drops **below** its low). Is
   this an entry (fade), an invalidation/exit, or unused? The name and the code disagree.
5. **OB used as a zone vs. as an event.** SMC practice enters on price **returning into** an
   order block (mitigation *tap*), but the script only exposes the *removal* event, not a
   "price re-entered the OB box" event. Reconstructing a "tap the OB" entry would be **new logic**
   (not in the script) — flag before building.
6. **FVG: formation vs fill.** The alert fires on FVG **formation** (lines 645, 648). The
   `deleteFairValueGaps()` fill event (line 627: `low < fvg.bottom` bullish / `high > fvg.top`
   bearish) raises **no alert**. Which is the intended trigger — form or fill? (Fill is the
   common SMC entry but is not surfaced as a flag.)
7. **Exit definition.** No native exit exists (§3). If "opposite structure break" is used as the
   exit, which tier's flip closes the position (same tier as entry? swing only?) and does a CHoCH
   vs a BOS matter for exiting? Undefined by the script.
8. **Confluence filter default off** (`internalFilterConfluenceInput=false`, line 85). Include the
   body/wick `bullishBar`/`bearishBar` gate (lines 555–557) on internal breaks, or leave off?
9. **`extraCondition` for internal breaks** requires `internalHigh.currentLevel !=
   swingHigh.currentLevel` (line 565). This suppresses internal breaks that coincide with a swing
   level. Keep this exact suppression in the Python port? (Edge: exact float equality.)
10. **FVG timeframe.** Default `''` (chart). If left chart-TF the `lookahead_on` is largely benign;
    any HTF choice introduces the §5-#1 lookahead. Which timeframe should the backtest use, and is
    a non-repainting HTF FVG variant wanted?
11. **Order-block filter method & `parsedHigh/Low` volatility swap** (lines 317–323). ATR(200) vs
    cumulative-mean-range, plus the counter-intuitive swap of high/low on high-volatility bars —
    is this intended behavior to replicate exactly (it materially moves OB boundaries)?
12. **Auto-threshold path dependence** for FVG (line 639) and RANGE OB filter (line 317) use
    growing cumulative means → values differ between a from-scratch run and a resumed run at the
    same bar. Acceptable, or freeze thresholds? (IS/OOS reproducibility concern.)
13. **`ta.highest(size)`/`ta.lowest(size)` window semantics in `leg()`** (lines 339–340) include
    the current bar and compare against `high[size]`/`low[size]`; the resulting pivot-confirmation
    lag (exactly `size` bars) must be matched. Confirm the intended off-by-one/window definition.
14. **One-shot per pivot (`not p_ivot.crossed`, lines 568, 593).** A given pivot level can trigger
    a break **once**; `crossed` resets only when a new pivot replaces the level (line 425/446). So
    repeated pokes above the same level do not re-fire. Confirm this is the intended single-shot
    behavior for entries (affects trade count).
15. **Trend init = 0 edge case.** `internalTrend/swingTrend` start at `0` (line 251). The first
    ever bullish break tags `t_rend.bias == BEARISH ? CHoCH : BOS` → with bias `0` it becomes
    **BOS** (not CHoCH); first bearish break similarly becomes BOS. Is the very first classified
    break intended as BOS, and should it be tradeable given no established trend yet?
16. **Simultaneous multi-tier / multi-signal bars.** Internal and swing breaks (or a break + an
    OB mitigation + an FVG) can fire on the same bar and same direction. De-duplicate to one
    entry, or allow stacking? CLAUDE.md permits multiple concurrent positions in backtests, so
    stacking must be an explicit choice.
17. **Direction conflicts / position management.** A bullish internal break can occur while swing
    trend is bearish (and vice-versa). If both tiers are traded, how are opposing simultaneous
    signals reconciled (net, ignore, hedge)? Undefined by an indicator that has no positions.
18. **Equal highs/lows, premium/discount zones, strong/weak high-low, MTF levels** — the script
    computes these (lines 384–402, 744–761, 717–733, 666–700) but they are context/visual, not
    breakout events. Are any of them intended as *filters* on the entries (e.g., only long in the
    discount zone), or ignored entirely? Currently treated as ignored context.

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: **CONFIRMED (ruling D, 2026-07-05) — the SWING-tier (lookback 50) structure break
  (BOS/CHoCH)** is the primary entry, both labels counted as valid entries since they're the
  same underlying crossover event tagged only by prior trend state.
- Internal-tier breaks (size=5), order-block mitigation, and FVG formation are all **Phase-7
  variants/confluence layers**, not base entries.
- EXIT: opposite-direction swing structure break OR fallback stop (2×ATR), whichever first.
- Bug ruling: N/A.

| # | Ambiguity | Status |
|---|---|---|
| 1 | Which flag is the entry? | **RESOLVED (ruling D)** — swing BOS/CHoCH |
| 2 | Internal vs swing tier | **RESOLVED (ruling D)** — swing = primary; internal = Phase-7 variant |
| 3 | BOS vs CHoCH selection | **RESOLVED** — trade both; same event, labeled by prior trend |
| 4 | Order-block event semantics | **RESOLVED** — OB is a Phase-7 confluence variant, not base |
| 5 | OB zone vs event | Moot for base — Phase-7 concern only |
| 6 | FVG formation vs fill | Moot for base — Phase-7 concern only |
| 7 | Exit definition | **RESOLVED** — same tier as entry (swing), opposite direction |
| 8 | Confluence filter default off | Moot for base — only affects internal tier |
| 9 | `extraCondition` suppression | Moot for base — only affects internal tier |
| 10 | FVG timeframe | Moot for base — Phase-7 concern only |
| 11 | OB filter method / volatility swap | Moot for base — Phase-7 concern only |
| 12 | Auto-threshold path dependence | Moot for base — Phase-7 concern only |
| 13 | `ta.highest/lowest` window semantics in `leg()` | Not a decision — replicate exactly as coded |
| 14 | One-shot per pivot | Not a decision — replicate exactly as coded |
| 15 | Trend init=0 → first break always BOS | Not a decision — replicate exactly as coded |
| 16 | Simultaneous multi-tier signals | Moot for base — only one tier (swing) active |
| 17 | Direction conflicts between tiers | Moot for base — only one tier (swing) active |
| 18 | EQH/EQL, premium/discount as filters | **RESOLVED** — ignored/context-only for base; possible Phase-7 filter |

**Residual for this strategy:** none. All rulings finalized (D applied 2026-07-05).
