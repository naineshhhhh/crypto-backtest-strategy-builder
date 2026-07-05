# Strategy 07 — Squeeze Momentum Indicator [LazyBear]

> **Source:** `specs/pine/squeeze moemntum indicator.rtf` (converted via `textutil`).
> **Nature of source:** This is a Pine `study()` (an **indicator**), **NOT** a `strategy()`.
> It contains **no `strategy.entry`, `strategy.exit`, `strategy.close`, or any order calls.**
> All entry/exit rules below in Section 2 are an **explicitly-flagged derivation** from the
> indicator's own boolean/color signals, not author-declared trading logic.
>
> **Line-number caveat:** RTF→txt conversion strips original TradingView line numbering and
> may re-wrap long lines. Line references below (`line ~N`) are sequential positions in the
> converted plain text and are approximate; where a line wraps (the `val = linreg(...)`
> statement spans two physical lines) it is referenced as a code block instead.

---

## 1. One-paragraph summary

The Squeeze Momentum indicator identifies periods of low volatility ("the squeeze") by
detecting when Bollinger Bands contract **inside** Keltner Channels, and pairs that with a
momentum oscillator (a linear-regression value of price relative to a mid-range reference)
rendered as a colored histogram. A "squeeze" is ON while BBs sit inside the KCs (volatility
compressed, energy building); when the BBs expand back outside the KCs the squeeze "fires"
(releases), and the idea is that price then makes a directional move. The histogram's sign
(above/below zero) indicates momentum direction and its color intensity (brightening vs.
fading) indicates whether that momentum is accelerating or decelerating. The classic
discretionary usage is: wait for a squeeze to release, then trade in the direction the
momentum histogram is pointing. The script itself only *draws* these signals — it takes no
positions.

---

## 2. Entry conditions — **DERIVED (not author-declared)**

> ⚠️ The source defines **no entry orders**. The conditions below are candidate entries
> derived strictly from the indicator's own published boolean/color variables. They are
> presented as candidates because the script never states a trade trigger. Any choice among
> the variants is an interpretation and is also logged in Section 7 (Ambiguities).

### Indicators and exact parameters used by the script

All values are read verbatim from the code (do **not** substitute LazyBear "defaults" — these
ARE the coded values, and note the `mult` quirk below):

| Component | Param in code | Value | Source line |
| --- | --- | --- | --- |
| BB length | `length = input(20, "BB Length")` | 20 | line ~7 |
| BB mult factor (input) | `mult = input(2.0, "BB MultFactor")` | 2.0 | line ~8 |
| KC length | `lengthKC = input(20, "KC Length")` | 20 | line ~9 |
| KC mult factor | `multKC = input(1.5, "KC MultFactor")` | 1.5 | line ~10 |
| Use True Range for KC | `useTrueRange = input(true, ...)` | true | line ~12 |
| Momentum source | `source = close` | close | line ~15 |

**Bollinger Band computation (lines ~15–19):**
```
source = close
basis  = sma(source, length)            // SMA(close, 20)
dev    = multKC * stdev(source, length) // NOTE: uses multKC (1.5), NOT mult (2.0)
upperBB = basis + dev
lowerBB = basis - dev
```
> 🔴 **CRITICAL QUIRK — record exactly, do not "fix":** The BB deviation is
> `multKC * stdev(...)` = **1.5 × stdev**, i.e. it uses the *Keltner* multiplier (1.5).
> The declared `mult` input (2.0) is **never referenced anywhere in the script** — it is
> dead/unused. So the "Bollinger Band" here is a 1.5-sigma band, not the conventional
> 2.0-sigma band. This is the authentic behavior of the original LazyBear script. See
> Ambiguity #1.

**Keltner Channel computation (lines ~22–26):**
```
ma      = sma(source, lengthKC)                 // SMA(close, 20)
range   = useTrueRange ? tr : (high - low)      // true range (default)
rangema = sma(range, lengthKC)                  // SMA(TR, 20)
upperKC = ma + rangema * multKC                 // ma + 1.5 * SMA(TR,20)
lowerKC = ma - rangema * multKC
```

**Squeeze state booleans (lines ~28–30):**
```
sqzOn  = (lowerBB > lowerKC) and (upperBB < upperKC)   // BBs INSIDE KCs -> squeeze ON
sqzOff = (lowerBB < lowerKC) and (upperBB > upperKC)   // BBs OUTSIDE KCs -> squeeze OFF (fired)
noSqz  = (sqzOn == false) and (sqzOff == false)         // neither -> transitional/no squeeze
```

**Momentum value (histogram) — lines ~32–33 (statement wraps across two lines):**
```
val = linreg(source - avg( avg( highest(high, lengthKC), lowest(low, lengthKC) ),
                           sma(close, lengthKC) ),
             lengthKC, 0)
```
Decoded:
- Reference midline = `avg( avg(highest(high,20), lowest(low,20)), sma(close,20) )`
  = the average of {the midpoint of the 20-bar Donchian high/low range} and {SMA(close,20)}.
- De-meaned series = `close - reference midline`.
- `val` = `linreg(that series, 20, 0)` = value of a linear-regression fit over the last 20
  bars, evaluated at offset 0 (the current bar). Length = `lengthKC` = 20. Offset = 0.

**Momentum color logic (lines ~35–38):** four states, used only for plotting but they encode
momentum direction + acceleration:
```
val > 0 and val > val[1]  -> lime   (positive & rising  = strong up)
val > 0 and val <= val[1] -> green  (positive & falling = weakening up)
val < 0 and val < val[1]  -> red    (negative & falling = strong down)
val < 0 and val >= val[1] -> maroon (negative & rising  = weakening down)
```
(`nz(val[1])` is used so bar-1 has a defined prior value.)

### Derived candidate ENTRY rules

Because the author declared none, the following are the standard, minimal interpretations
built only from the variables above. **State chosen when implementing; see Ambiguities #2–#4.**

**Derived LONG entry (candidate):** on the bar where the squeeze *releases* into positive
momentum —
- `sqzOff` becomes true on this bar while it was `sqzOn` on the prior bar (a squeeze-fire
  transition), **AND**
- `val > 0` (momentum above zero, i.e. up-direction).

Alternative long trigger (Ambiguity #3): enter on momentum turning positive/brightening
(`val > 0 and val > val[1]`, i.e. color turns lime) regardless of squeeze transition.

**Derived SHORT entry (candidate):** on the bar where the squeeze *releases* into negative
momentum —
- `sqzOff` becomes true on this bar while it was `sqzOn` on the prior bar, **AND**
- `val < 0` (momentum below zero).

Alternative short trigger (Ambiguity #3): enter on `val < 0 and val < val[1]` (color turns
red).

> Per CLAUDE.md no-lookahead rule: all of `sqzOn`, `sqzOff`, `val`, `val[1]` are computed on
> **bar N close**; the derived signal is evaluated at bar N close and the fill executes at
> bar N+1 open. None of these use future data.

---

## 3. Exit conditions

- **Signal exits:** The script defines **NONE.** There is no `strategy.close`, no crossunder/
  crossover exit, no opposite-signal handling. (Derived candidate, flagged in Section 7:
  exit on momentum color flip against the position — e.g. long exits when `val` turns negative
  or when the histogram fades from lime→green→below zero. This is a derivation, not in code.)
- **Stop-loss:** **NO NATIVE STOP — fallback stop will apply per CLAUDE.md.** The script
  contains no stop of any kind (no ATR stop, no fixed %, no `strategy.exit(stop=...)`).
  Per CLAUDE.md §Position sizing: every trade gets the engine fallback stop (2 × ATR(14),
  config) locally; effective stop = tighter of {native, fallback}; here native = none, so the
  fallback binds on every trade.
- **Take-profit:** **NONE** defined in the script.
- **Trailing logic:** **NONE** defined in the script.

---

## 4. Position sizing / pyramiding

**N/A — indicator only, no sizing logic.** The script is a `study()` and places no orders;
there is no `strategy(pyramiding=...)`, no quantity, no `default_qty`, no `strategy.risk`
call. All sizing comes from the CLAUDE.md engine ($50 risk/trade, qty = $50 / stop_distance,
$6,250 notional cap).

---

## 5. Timeframe assumptions & repaint surface

- **Timeframe:** The indicator is timeframe-agnostic — it computes purely on the chart's own
  OHLC. No hardcoded timeframe. It will be backtested on 5m / 15m / 1h per CLAUDE.md.
- **`request.security()` / higher-timeframe data:** **NONE used.** No multi-timeframe calls.
- **`barstate.*`:** **NONE used.**
- **Other repaint-prone constructs:** **NONE.** No `security`, no `[future]` offsets, no
  `calc_on_every_tick` logic, no `varip`. The only historical reference is `val[1]`
  (previous-bar momentum), which is a *backward* reference and does **not** repaint.

**Repaint-risk assessment: 0 structural repaint risks found.**

Single caveat to model correctly (not a script repaint, a live-bar artifact common to all
indicators): `val`, `sqzOn`, `sqzOff` recompute on the *forming* (unclosed) bar in live
TradingView, so a signal can flicker intrabar and only becomes final at bar close. **Proposed
non-repainting translation:** evaluate every condition strictly on **closed bars only** (bar N
close), which the CLAUDE.md engine already enforces (signals on close, fill next-bar open).
No special handling beyond that is required.

---

## 6. TradingView-specific features that don't map to Python

None that affect **logic**. Specifically:

- `study(shorttitle=..., title=..., overlay=false)` — metadata/cosmetic only.
- `plot(val, color=bcolor, style=histogram, ...)` and `plot(0, color=scolor, style=cross,...)`
  — purely visual. The `bcolor`/`scolor` computations, however, **encode logic** (momentum
  direction + acceleration, and squeeze state) and must be reproduced as booleans/enums in
  Python even though their `plot()` sinks are cosmetic. They are captured in Section 2.
- Pine built-ins to replicate with TradingView-matching semantics (per CLAUDE.md §5 unit-test
  rule): `sma`, `stdev` (population stdev in Pine — n divisor, not n−1), `tr` (true range),
  `linreg` (Pine's `linreg(src, len, offset)` returns the regression line value at `offset`;
  offset 0 = current bar = `intercept + slope*(len-1)` per Pine's convention), `highest`,
  `lowest`, `avg`, `nz`, `iff`. Each needs a known-answer test. Note **`stdev` divisor** and
  **`linreg` offset convention** are the two easiest to get subtly wrong.

---

## 7. AMBIGUITIES (do not resolve silently — user decision required)

1. **`mult` (2.0) input is dead code; BB uses `multKC` (1.5).** The band called "Bollinger"
   is actually a 1.5-sigma band because `dev = multKC * stdev(...)`. Decision needed:
   (a) replicate the original exactly (use 1.5, honoring authentic LazyBear behavior — this is
   the faithful choice), or (b) "fix" it to use `mult`=2.0. Recommendation is (a) for fidelity,
   but must be confirmed. This directly changes when `sqzOn`/`sqzOff` fire.
2. **No trade logic exists at all.** The entire entry/exit set in Sections 2–3 is derived.
   User must confirm the strategy intent: is this "trade the squeeze release in momentum
   direction," "trade momentum color changes," or something else?
3. **Entry trigger definition.** Which is the intended entry: (a) the squeeze-release
   transition bar (`sqzOff` true this bar, `sqzOn` prior bar) gated by `val` sign, or
   (b) any bar where momentum flips sign / brightens (color turns lime/red), or (c) `sqzOff`
   true AND a same-bar momentum color change? Each yields materially different trade counts.
4. **Exit trigger definition.** No exit exists. Candidates: (a) momentum color flip against
   position, (b) `val` crosses zero, (c) next opposite entry signal (stop-and-reverse),
   (d) rely solely on the fallback stop + a fixed target. Must be chosen.
5. **"Squeeze fired" edge vs. level.** Should a signal require the *transition* into `sqzOff`
   (edge trigger, one bar), or is any bar with `sqzOff == true` (level/state) eligible? The
   code only exposes the state booleans, not an explicit transition flag.
6. **`noSqz` state handling.** `noSqz` (neither on nor off) can occur; the derived rules above
   ignore it. Confirm entries are only considered on true `sqzOff` transitions and not during
   `noSqz`.
7. **`linreg` offset/seed & warmup.** `linreg(..., lengthKC, 0)` needs Pine-exact semantics;
   plus the first ~20 bars (max of BB/KC/linreg length) are warmup and must be excluded from
   signals per CLAUDE.md §5. Confirm warmup bar count = 20 (or 20 + any extra the Python
   `linreg`/`stdev` seeding requires).
8. **Momentum zero-line tie-breaks.** Color logic uses `val > val[1]` vs `val <= val[1]`
   (green branch is `val >= 0` complement); exact `>=`/`<=` boundaries at equality matter only
   at rare ties but should be matched to the code (`iff(val > nz(val[1]), lime, green)` etc.).

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: primary plotted marker = the squeeze-release + momentum-sign event (`sqzOff` true
  this bar, `sqzOn` prior bar, gated by `val` sign) — matches the script's own stated "classic
  discretionary usage" in Section 1 ("wait for squeeze to release, then trade in the direction
  of momentum"). The alternative (momentum color-turn regardless of squeeze state) becomes a
  **Phase-7 variant**.
- EXIT: opposite signal (squeeze-release into the opposite `val` sign) OR fallback stop
  (2×ATR), whichever first.
- Bug ruling: **the dead `mult` (2.0) input / BB-uses-`multKC` (1.5) quirk is replicated exactly
  as coded**, per your ruling. Logged as a suspected bug; a "fixed" version (BB using its own
  declared `mult`=2.0) becomes a **Phase-7 variant**.

| # | Ambiguity | Status |
|---|---|---|
| 1 | `mult` dead code / BB uses `multKC` | **RESOLVED** — replicate as-is; fixed version = Phase-7 variant |
| 2 | No trade logic exists — intent? | **RESOLVED** — squeeze-release + momentum-direction |
| 3 | Entry trigger definition | **RESOLVED** — squeeze-release transition gated by `val` sign |
| 4 | Exit trigger definition | **RESOLVED** — opposite signal or fallback stop |
| 5 | Edge vs level (transition vs state) | **RESOLVED** — edge-triggered, matches "release" framing |
| 6 | `noSqz` state handling | **RESOLVED** — entries only on true `sqzOff` transitions |
| 7 | `linreg` warmup/seeding | Not a decision — covered by CLAUDE.md rule 5 |
| 8 | Color tie-break `>=`/`<=` | Moot — base entry uses `val` sign and `sqzOff`/`sqzOn`, not the color booleans |

**Residual for this strategy:** none.
