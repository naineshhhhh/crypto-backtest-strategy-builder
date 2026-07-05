# Strategy 08 — Williams Vix Fix (CM_Williams_Vix_Fix)

> Contract spec for the crypto backtesting project. Source: `specs/pine/williams fix vix.rtf`
> (Pine v1-style `study`, converted via `textutil`). RTF conversion collapses the original
> editor line numbering, so all line references below are **logical/sequential** ("line ~N")
> counted from the converted plain text, and several are given as **code-block quotes** to be
> unambiguous. Treat exact line numbers as unreliable; the quoted code is authoritative.

---

## 1. Summary

The Williams Vix Fix (WVF) is a **synthetic VIX proxy** designed to detect capitulation /
volatility spikes and thereby flag potential market **bottoms** without needing an actual VIX
feed. It measures how far price has fallen from its recent highest close as a percentage:
`wvf = ((highest(close, 22) - low) / highest(close, 22)) * 100`. A large WVF value means price
is deep below its recent high (fear / washout). The script then wraps the WVF series in its own
**Bollinger Bands** (SMA-20 ± 2·stdev) and a **percentile-of-range** filter, and paints the WVF
histogram **green (lime)** on bars where WVF pokes above its own upper Bollinger band OR above a
percentile-based range-high threshold. Those green bars are the intended "capitulation / possible
bottom" flags. It is published as an **indicator only** — it has no `strategy.entry`/`strategy.exit`
calls, no stops, and no sizing.

---

## 2. Entry conditions

**IMPORTANT — this is an indicator (`study`), not a `strategy`.** There are **no
`strategy.entry` calls** anywhere in the source. The only trade-relevant boolean the script
computes is the histogram **color condition**. The entry logic below is therefore a
**DERIVATION from the script's own boolean signal**, explicitly flagged as such — it is not an
author-declared strategy.

### Parameters (inputs), with references
| Var | Value | Meaning | Ref |
| --- | ----- | ------- | --- |
| `pd`   | `22`   | Lookback for `highest(close, pd)` in the WVF formula ("LookBack Period Standard Deviation High") | line ~2 |
| `bbl`  | `20`   | Bollinger Band length applied to WVF | line ~3 |
| `mult` | `2.0`  | Bollinger Band stdev multiplier (minval 1, maxval 5) | line ~4 |
| `lb`   | `50`   | Lookback period for the percentile range | line ~5 |
| `ph`   | `0.85` | Highest-percentile factor for `rangeHigh` | line ~6 |
| `pl`   | `1.01` | Lowest-percentile factor for `rangeLow` | line ~7 |
| `hp`   | `false`| Cosmetic: show the range-high/low plot | line ~8 |
| `sd`   | `false`| Cosmetic: show the stdev (upper band) line | line ~9 |

### Core series (references)
```
wvf       = ((highest(close, pd) - low) / (highest(close, pd))) * 100   // line ~11
sDev      = mult * stdev(wvf, bbl)                                       // line ~13
midLine   = sma(wvf, bbl)                                                // line ~14
lowerBand = midLine - sDev                                              // line ~15
upperBand = midLine + sDev                                              // line ~16
rangeHigh = (highest(wvf, lb)) * ph                                     // line ~18
rangeLow  = (lowest(wvf, lb)) * pl                                      // line ~19
col       = wvf >= upperBand or wvf >= rangeHigh ? lime : gray          // line ~22
```

### DERIVED candidate LONG entry
- **Signal bar condition (the "green bar"):** `wvf >= upperBand OR wvf >= rangeHigh`
  (directly from the `col` expression, line ~22). This is a capitulation flag.
- The Vix Fix is a **bottom-detector**, so the natural derived trade is a **LONG** reversal:
  enter long in response to a green (capitulation) bar. Per project no-lookahead rules, the
  green condition is evaluated on bar N's close and the fill executes at bar N+1 open.
- Two plausible triggers exist (both are derivations — see AMBIGUITIES #1):
  - (a) enter on the green bar itself, or
  - (b) enter on the **first bar where the signal turns OFF** after being ON (WVF rolling back
    down through the band = confirmation the spike is fading). The script does NOT specify
    which; it only colors bars.

### SHORT entry
- **None derivable from the script.** The WVF construction (highest close minus low) only spikes
  on downside washouts; it has no symmetric upside/"greed" signal. There is **no short logic**
  in the source. Any short variant would be an invention and is therefore **out of scope** for
  this spec (noted, not defined here).

---

## 3. Exit conditions

- **Signal exits:** None defined. The script has no exit logic of any kind.
- **Stop-loss:** **NO NATIVE STOP — fallback stop will apply per CLAUDE.md** (2 × ATR(14),
  computed by the engine on every entry; effective stop = tighter of native vs fallback, and
  since there is no native stop, the fallback binds).
- **Take-profit:** None defined in the script.
- **Trailing logic:** None defined in the script.

There are no `strategy.exit`, `strategy.close`, stop, limit, or target statements anywhere in the
source (it is a `study` with only `plot` calls).

---

## 4. Position sizing / pyramiding

**N/A — indicator only, no sizing logic.** The script contains no `strategy(...)` declaration,
no `qty`, no `pyramiding`, no position management. Sizing is fully delegated to the project
engine (risk-based: $50 risk / stop distance, notional cap $6,250, per CLAUDE.md).

---

## 5. Timeframe assumptions & repaint audit

- **Timeframe:** No timeframe is hard-coded; the indicator runs on the chart's native
  resolution. Backtest on 5m / 15m / 1h per project spec.
- **`request.security()` / higher-timeframe data:** **NONE.** No multi-timeframe calls exist.
- **`barstate.*`:** **NONE.**
- **Other repaint sources:** **NONE that repaint.** All functions used —
  `highest(close, pd)`, `low`, `highest(wvf, lb)`, `lowest(wvf, lb)`, `stdev`, `sma` — operate
  on the current and past bars only, evaluated at bar close. Nothing references future bars or
  HTF data.
- **REPAINT-RISK count: 0.** The one thing to respect (not a repaint, but a no-lookahead rule):
  `highest`/`lowest`/`stdev`/`sma` and the `low` in the WVF formula must be taken **through bar
  N's close** and the trade filled at **bar N+1 open**. As long as the engine follows that
  convention, the indicator is fully causal. Warmup: at least `max(pd, bbl, lb) = 50` bars must
  elapse before signals are valid — exclude those warmup bars.

---

## 6. TradingView-specific features that don't map to Python

Nothing in this script affects LOGIC in a way that fails to translate. Everything remaining is
**cosmetic** and can be ignored by the backtester:
- `col = ... ? lime : gray` and all `plot(..., color=...)` calls — histogram coloring only.
- `hp` and `sd` inputs — toggle whether the range and upper-band lines are drawn; they gate
  `plot(...)` visibility (`hp and rangeHigh ? rangeHigh : na`), **not** any computation. The
  underlying `rangeHigh`, `rangeLow`, `upperBand`, `sDev` are always computed regardless.
- `style=histogram`, `style=line`, `linewidth`, `overlay=false` — all cosmetic.

Note: the `col` expression is the ONLY place `upperBand` and `rangeHigh` feed a boolean, so even
though the plots are cosmetic, the **thresholds themselves are load-bearing** for the derived
signal and must be reproduced exactly (SMA-20, 2·stdev over 20, percentile factors 0.85 / 1.01).

---

## 7. AMBIGUITIES (do not resolve silently — user decision required)

1. **Entry trigger definition.** The script only colors bars; it never states an entry. Is a
   long taken (a) on the green/capitulation bar itself, or (b) on the transition from green→gray
   (spike fading / confirmation)? Common trader usage favors (b), but the code does not say.
   Must be chosen explicitly before implementation.
2. **OR vs the two thresholds.** The green condition is `wvf >= upperBand OR wvf >= rangeHigh`.
   Should the derived strategy use the full OR (either threshold), or only one of them (e.g.
   Bollinger `upperBand` alone, or `rangeHigh` alone)? These fire on different bars; the choice
   changes trade count materially.
3. **Exit rule is entirely undefined.** With no native exit, what closes a long besides the
   fallback stop — a fixed target, an opposite/normalized WVF condition, a time stop, or
   band-based exit? Needs a user decision (spec currently leaves only the fallback stop).
4. **Direction.** Confirm long-only is acceptable. The indicator is structurally a
   bottom-detector with no symmetric short signal; the project allows shorts generally, but this
   script provides none. Should strategy 08 be long-only?
5. **`rangeLow` is computed but unused.** `rangeLow = lowest(wvf, lb) * pl` (line ~19) is never
   referenced in any boolean or plotted-with-logic path. Confirm it is dead code (cosmetic
   intent) and not an intended exit/filter that the author omitted.
6. **Percentile factors as multipliers.** `ph=0.85` and `pl=1.01` are applied as plain
   multipliers on `highest(wvf,lb)` / `lowest(wvf,lb)` — this is a scaled-extreme, not a true
   statistical percentile. Confirm we replicate the literal multiplier behavior (we will), not a
   "true percentile" reinterpretation.
7. **Data-source ambiguity for WVF.** WVF uses `close` for the rolling high and `low` for the
   drawdown leg. On crypto perps, confirm we use the same OHLC (mark vs last) the engine feeds
   all indicators, consistently — no separate source is specified in the script.

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: primary plotted marker = the `col` (green/gray) condition exactly as coded —
  `wvf >= upperBand OR wvf >= rangeHigh` — used as a **level/state** signal (enter on the green
  bar itself), not an edge/transition-confirmation variant, since the script paints the state
  live on every bar with no separate transition marker. The green→gray "fading" alternative
  becomes a **Phase-7 variant**.
- EXIT: opposite signal OR fallback stop — but this script has **no short/opposite signal by
  construction** (structurally long-only), so base-case exit relies entirely on the fallback
  stop (2×ATR).
- Bug ruling: N/A (no flagged bug in this script).

| # | Ambiguity | Status |
|---|---|---|
| 1 | Entry on green bar vs green→gray transition | **RESOLVED** — green bar itself (level/state) |
| 2 | OR vs single threshold | **RESOLVED** — use the full `OR` exactly as coded |
| 3 | Exit rule undefined | **RESOLVED** — fallback stop only (no opposite signal exists) |
| 4 | Long-only acceptable? | **RESOLVED** — yes, by construction |
| 5 | `rangeLow` unused/dead | Not a decision — confirmed dead code, no implementation impact |
| 6 | Percentile factors as multipliers | Not a decision — replicate exactly as coded (not a flagged bug) |
| 7 | Data-source consistency (mark vs last price) | **RESOLVED (ruling F, project-wide)** — mark-price candles feed indicators/backtests; last-price fetched and logged alongside for reconciliation |

**Residual for this strategy:** none. All rulings finalized (F applied 2026-07-05, project-wide).
