# Strategy 06 Spec — "Dynamic R:R Strategy - BTC 15m Optimized"

> Source Pine file: `specs/pine/luxalgo.rtf` (filename is misleading — the script's own
> `indicator()` title is **"Dynamic R:R Strategy - BTC 15m Optimized"**. It is NOT a
> LuxAlgo-brand indicator despite the `© LuxAlgo` header comment and the filename.
> Treat it as its own independent strategy.)
>
> **RTF/line-number caveat:** The source was converted from RTF via `textutil`. Line
> numbers below are logical/sequential references to the converted plain text and code
> quotes, not guaranteed exact editor line numbers. Where precision matters, exact code
> is quoted.

---

## 1. One-paragraph summary

This is a **trend-following, momentum-filtered signal generator** for BTC on the 15-minute
timeframe. It fires a **long** signal when a fast EMA crosses above a slow EMA while price is
above a long trend EMA and RSI confirms bullish momentum, and a **short** signal on the
mirror conditions. It is fundamentally a **visual "trade planner" indicator, not an
executing strategy**: on top of the entry signals it draws a Dynamic Risk:Reward map —
computing a stop-loss (ATR-based or swing-based), three take-profit levels at fixed R:R
ratios (1R/2R/3R), and a risk-based position size — but it only renders these levels for the
**most recent** signal on the last bar and never opens, closes, or scales any position in
code. Entries are surfaced via `plotshape` and `alert()`; there are no `strategy.*` calls.

---

## 2. EXACT entry conditions

The script is declared as `indicator(...)` (overlay), so these are **signal conditions**, not
`strategy.entry` orders. All indicators are computed on `close` of the current bar.

### Indicators & parameters (input defaults)

| Var | Indicator | Length / param | Default | Code (approx.) |
| --- | --------- | -------------- | ------- | -------------- |
| `emaFast`  | `ta.ema(close, emaFastLen)`   | `emaFastLen = 20`  | 20  | inputs ~line 18; calc ~line 55 |
| `emaSlow`  | `ta.ema(close, emaSlowLen)`   | `emaSlowLen = 50`  | 50  | inputs ~line 19; calc ~line 56 |
| `emaTrend` | `ta.ema(close, trendLen)`     | `trendLen = 200`   | 200 | inputs ~line 20; calc ~line 57 |
| `rsi`      | `ta.rsi(close, rsiLen)`       | `rsiLen = 14`      | 14  | inputs ~line 21; calc ~line 58 |
| `rsiOverbought` | RSI bullish threshold   | `input.int(60, minval=50)` | 60 | input ~line 22 |
| `rsiOversold`   | RSI bearish threshold   | `input.int(40, maxval=50)` | 40 | input ~line 23 |

### Long entry (`longSignal`), code ~line 61

```pine
bool longSignal = ta.crossover(emaFast, emaSlow) and close > emaTrend and rsi > rsiOverbought
```

ALL three must be true on the same bar N (evaluated at bar N close):
1. `ta.crossover(emaFast, emaSlow)` — EMA(20) crosses **above** EMA(50) on this bar
   (i.e. `emaFast[1] <= emaSlow[1]` and `emaFast > emaSlow`).
2. `close > emaTrend` — close strictly above EMA(200).
3. `rsi > rsiOverbought` — RSI(14) strictly greater than 60.

### Short entry (`shortSignal`), code ~line 62

```pine
bool shortSignal = ta.crossunder(emaFast, emaSlow) and close < emaTrend and rsi < rsiOversold
```

ALL three must be true on the same bar N:
1. `ta.crossunder(emaFast, emaSlow)` — EMA(20) crosses **below** EMA(50) on this bar.
2. `close < emaTrend` — close strictly below EMA(200).
3. `rsi < rsiOversold` — RSI(14) strictly less than 40.

### Enable gate
`useSignals = input.bool(true, ...)` (~line 17) gates only the **plotshape rendering**
(`plotshape(useSignals and longSignal, ...)`, ~lines 64–65) and the planner-capture block
(`if useSignals and (longSignal or shortSignal)`, ~line 74). NOTE: the `alert()` calls
(~lines 205–210) fire on `longSignal`/`shortSignal` **without** the `useSignals` gate. For
the backtest, treat `useSignals = true` (default), so this distinction is moot unless
someone disables signals.

Operators are strict `>` / `<` (no `>=`). RSI comparisons use the raw threshold ints 60/40.

---

## 3. EXACT exit conditions

### Native executing exits: NONE
Because this is an `indicator()` (not `strategy()`), there are **no `strategy.exit`,
`strategy.close`, signal-based flat, or trailing-stop executions anywhere in the code.** There
is no opposite-signal-closes-position logic, no time exit, and no bar-count exit. The script
never manages an open position.

### Stop-loss definition (planner value only — does NOT execute)
The script **does compute a stop-loss level**, but only as a drawn/planner value on the last
bar. Per CLAUDE.md, the engine's fallback stop always applies and the effective stop is the
tighter of {this planned stop, fallback}. Document the planned stop formula exactly:

`slMethod = input.string("ATR", options=["ATR","Swing High/Low"])` (default **"ATR"**),
`atrLength = 14`, `atrMult = 1.5`, `swingLookback = 5`.

Two branches (code ~lines 118–122, inside `if barstate.islast`):

- **ATR method** (default):
  ```pine
  finalSL := finalType == "Long" ? finalEntry - (finalATR * atrMult)
                                 : finalEntry + (finalATR * atrMult)
  ```
  i.e. Long stop = entry − 1.5 × ATR(14); Short stop = entry + 1.5 × ATR(14).
  `finalATR` = the ATR captured at the signal bar (`activeATR`, see §4) when auto-snapped,
  else `ta.atr(atrLength)` on the last bar.

- **Swing method**:
  ```pine
  finalSL := finalType == "Long" ? ta.lowest(low, swingLookback)
                                 : ta.highest(high, swingLookback)
  ```
  Long stop = lowest low of last 5 bars; Short stop = highest high of last 5 bars.
  When auto-snapped it instead uses the value captured at the signal bar
  (`activeSwingSL`, see §4). **Note `ta.lowest`/`ta.highest` over `swingLookback` INCLUDE the
  current bar** (Pine semantics), so the swing captured at the signal bar includes that bar's
  own low/high.

### Take-profit definition (planner values only — do NOT execute)
`riskDist = math.abs(finalEntry - finalSL)` (code ~line 125). Three fixed-ratio targets
(code ~lines 126–128):

```pine
tp1 = finalType=="Long" ? finalEntry + riskDist*tp1Ratio : finalEntry - riskDist*tp1Ratio
tp2 = finalType=="Long" ? finalEntry + riskDist*tp2Ratio : finalEntry - riskDist*tp2Ratio
tp3 = finalType=="Long" ? finalEntry + riskDist*tp3Ratio : finalEntry - riskDist*tp3Ratio
```

with `tp1Ratio = 1.0`, `tp2Ratio = 2.0`, `tp3Ratio = 3.0` (inputs ~lines 33–35). This is the
"Dynamic R:R" mechanic: **stop distance is derived (ATR or swing), and targets are that same
distance multiplied by the R-multiple.** So targets scale dynamically with volatility/swing
size, but the R:R ratios themselves are fixed constants.

There is **NO trailing logic** and **NO scale-out/partial-exit logic** in code — the three TPs
are drawn simultaneously; nothing decides which is the actual exit.

### Verdict for the engine
**NO NATIVE EXECUTING STOP OR TP — signal-only indicator; fallback stop will apply per
CLAUDE.md.** However, the script *does define a planned stop formula* (ATR 1.5× default,
swing alternative) which should be recorded as the strategy's intended native stop so the
engine can take the tighter of {planned stop, fallback}. See §7 for how to treat TP/exits.

---

## 4. Position sizing / pyramiding in the script

**We OVERRIDE all of this with CLAUDE.md risk-based sizing ($50 risk, qty = $50 / stop_dist,
$6,250 notional cap). Recorded here only as author intent.**

- Declared with **`indicator(...)`**, not `strategy(...)` — so there is **no**
  `strategy(pyramiding=…)`, no `initial_capital`, no `commission_*`, no `default_qty_*`, no
  `percent_of_equity`. None of those Pine `strategy()` settings exist here.
- No `strategy.entry` / `strategy.exit` / `strategy.close` calls anywhere. Signals are emitted
  only via `plotshape` (visual) and `alert()` (~lines 205–210, `alert.freq_once_per_bar_close`).
- Author's intended sizing (planner math, code ~lines 130–131, only on last bar):
  ```pine
  riskAmount = accountSize * (riskPct / 100)
  posSize    = riskDist > 0 ? (riskAmount / (riskDist * contractSize)) : 0
  ```
  with inputs `accountSize = 10000.0`, `riskPct = 1.0` (%), `contractSize = 1.0`
  (inputs ~lines 37–39). So intended risk = 1% of $10,000 = $100/trade, qty = riskAmount /
  (riskDist × contractSize). This is the **same risk-based shape** as CLAUDE.md but different
  constants — we use $50 risk and our own cap; ignore `accountSize`/`riskPct`/`contractSize`.
- Reward readout `riskAmount * tp3Ratio` (dashboard cell, ~line 200) is display only.

---

## 5. Timeframe assumptions & repaint analysis

### Hardcoded/implied timeframe assumptions
- Title and input group labels hardcode **"BTC 15m Optimized"** / "Swing Lookback (15m)"
  (~lines 8, 30). These are **cosmetic labels only** — no `timeframe.period` check or
  `request.security` locks the script to 15m. The EMA(20/50/200), RSI(14), ATR(14) lengths
  are **bar-count based**, so they are **not** intrinsically 15m and will mean different
  wall-clock spans on 5m/1h. The parameter *tuning* (e.g. atrMult 1.5 "Tight for BTC",
  RSI 60/40 thresholds) is claimed optimized for 15m BTC and **may not generalize** to
  5m/1h — flag for OOS per CLAUDE.md, but nothing forces a timeframe.
- No hardcoded symbol lock either (label says BTC; logic is symbol-agnostic).

### request.security / HTF / multi-timeframe
- **None.** There are **no `request.security()` calls, no `timeframe`/HTF inputs, and no
  higher-timeframe data.** So there is **no classic HTF repaint vector.**

### barstate.* usage — REPAINT-RISK
- **`if barstate.islast`** (~line 112) wraps the ENTIRE planner block: `finalType`,
  `finalEntry`, `finalATR`, `finalSL`, `riskDist`, `tp1/2/3`, `riskAmount`, `posSize`, and all
  drawing.
  - **REPAINT-RISK (visual/planner):** these values exist only on the live last bar and are
    recomputed each new bar; they do not form a per-bar historical series. They are **not**
    usable as historical exit signals as-is.
  - **Non-repainting translation:** ignore the `barstate.islast` planner block for execution.
    Instead compute, **at each signal bar N**, the stop from the ATR/swing captured on bar N
    (see the `activeATR`/`activeSwingSL` capture block below) and the TP levels from that
    stop distance. Apply the engine's next-bar-open fill and intrabar stop/TP checks per
    CLAUDE.md. The planner's last-bar math is only a preview and must not drive fills.
- The **signal capture** block (code ~lines 74–78) is NOT last-bar-gated and is the
  non-repainting path:
  ```pine
  if useSignals and (longSignal or shortSignal)
      activeTradeType := longSignal ? "Long" : "Short"
      activeEntry     := close
      activeATR       := ta.atr(atrLength)
      activeSwingSL   := longSignal ? ta.lowest(low, swingLookback) : ta.highest(high, swingLookback)
  ```
  This records entry=close, ATR, and swing SL **at the signal bar using only data through
  bar N** — no lookahead. This is the correct source for stop/TP construction.

### Other repaint/lookahead notes
- **`alert(..., alert.freq_once_per_bar_close)`** (~lines 205, 209) fires on bar close →
  non-repainting signal timing. Good.
- `ta.crossover/crossunder`, `ta.ema`, `ta.rsi`, `ta.atr` all confirm on bar close → no
  intrabar repaint of the entry signal itself.
- `ta.lowest(low, swingLookback)` / `ta.highest(high, swingLookback)` **include the current
  bar** — not lookahead, but be explicit in implementation that the swing window is
  bars N-4..N inclusive (5 bars).

**Repaint-risk count: 1** (the `barstate.islast` planner block; mitigated by using the
non-last-bar signal-capture path). No `request.security` repaint; no HTF.

---

## 6. TradingView-specific features that don't map to Python (logic-affecting only)

- **`barstate.islast`** — TV runtime concept (only the final realtime bar). Logic impact:
  the planner values are single-bar/last-bar only. In Python there is no "last bar" during a
  historical backtest; we compute stop/TP at each signal bar instead (see §5). This is the
  main logic-affecting TV feature.
- **`alert()` / `alert.freq_once_per_bar_close`** — TV alert engine. No Python equivalent; in
  backtest the signal itself (longSignal/shortSignal on bar close) is the trigger.
- **`autoSnap` / `tradeTypeInput` / `entrySource` / `manualEntry`** (~lines 26–30, 114–116) —
  interactive planner UI: `autoSnap` chooses whether to use the latest captured signal vs a
  manual direction/price. For the backtest these are **UI-only**; we always use the
  captured signal (equivalent to `autoSnap=true`, `entrySource="Last Price"`). Recording that
  they change *which* entry/direction the planner draws, but they do not add trading logic
  beyond selecting the captured signal — still, the manual/last-price branch is noted as an
  ambiguity in §7.
- Everything else (`plotshape`, `line`, `box`, `label`, `table`, colors, `format.mintick`,
  `chart.fg_color`) is **purely cosmetic** — no logic impact.

---

## 7. AMBIGUITIES (do not resolve silently — flagged for the user)

1. **Which take-profit is THE exit?** The script draws three TPs (1R/2R/3R) but contains **no
   logic selecting an exit or scaling out**. For Phase 4 we must decide: full exit at TP1?
   at TP3? scale 1/3 at each? or no TP and rely on opposite-signal / fallback stop? The code
   does not say.

2. **Is there an exit at all, or stop-only?** Since no `strategy.exit` exists, it is unclear
   whether the intended trade closes on TP hit, on stop hit, on an opposite signal, or is
   held indefinitely. Needs a decision (proposal: use the planned stop + a chosen TP, but this
   is not derivable from the code).

3. **SL method default vs alternative.** `slMethod` defaults to "ATR" (1.5×ATR14). Should the
   backtest run ATR only, or also test the "Swing High/Low" variant? Both are in the code as a
   user toggle; the "correct" one for backtesting is a choice.

4. **Swing SL includes the signal bar.** `ta.lowest(low, 5)` / `ta.highest(high, 5)` at the
   signal bar include that bar's own extreme. Confirm this is the intended stop window
   (bars N-4..N) rather than the prior 5 bars (N-5..N-1).

5. **Entry price vs engine fill.** Planner uses `activeEntry := close` (signal bar close) as
   entry, and computes stop/TP distances off that close. CLAUDE.md fills at bar N+1 open.
   Need to confirm: are stop/TP levels anchored to the signal-bar close (as coded) or
   recomputed off the actual N+1 open fill? R:R geometry shifts depending on choice.

6. **`contractSize` / inverse-contract semantics.** `posSize = riskAmount / (riskDist *
   contractSize)` with `contractSize=1.0` treats it as a linear/multiplier. Delta India BTC
   perp contract semantics (inverse vs linear, contract value) are not addressed by the
   script. We override sizing anyway, but flag that the author's qty units are undefined.

7. **RSI threshold asymmetry / regime.** Long needs RSI>60 AND fresh bullish EMA cross on the
   same bar; requiring RSI already >60 exactly at a fast/slow cross may be rare. Confirm this
   strict same-bar conjunction is intended (vs RSI filter checked with tolerance / prior bars).
   Not a code ambiguity per se, but a design point worth confirming before OOS interpretation.

8. **Timeframe generalization.** Labels claim 15m-BTC optimization but nothing enforces it.
   Confirm whether 5m/1h runs should reuse the exact same params (20/50/200, RSI 60/40, ATR
   1.5×) or whether these are meant to be re-tuned per timeframe (which would then require its
   own IS/OOS discipline).

9. **`autoSnap=false` manual path.** When not auto-snapping, the planner uses `tradeTypeInput`
   direction and `entrySource`/`manualEntry` price — a purely manual planning mode with no
   signal. Confirm this path is irrelevant to the backtest (assumed yes; we always use
   captured signals).

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: unchanged — `longSignal`/`shortSignal` are already the script's only plotted markers
  (EMA cross + trend filter + RSI).
- EXIT: base case = opposite signal OR **fallback stop only (2×ATR per config)**. The script's
  own planned stop (ATR×1.5 or 5-bar swing) is planner-only / non-executing (only computed
  inside `barstate.islast`), so per your ruling it does **not** get the tighter-of treatment
  given to Strategy 01 — it becomes a **Phase-7 variant** stop method instead. The three TP
  levels (1R/2R/3R) are likewise Phase-7 variants, not part of the base exit.
- Bug ruling: N/A.

| # | Ambiguity | Status |
|---|---|---|
| 1 | Which TP is the exit? | **RESOLVED** — none; TPs are Phase-7 variants |
| 2 | Is there an exit at all? | **RESOLVED** — yes, opposite signal or fallback stop |
| 3 | SL method: ATR vs Swing | **RESOLVED** — neither is native for base; base = fallback stop only; both = Phase-7 variants |
| 4 | Swing SL includes signal bar | Moot for base — swing method isn't in the base case |
| 5 | Entry price vs engine fill | Not a decision — governed by CLAUDE.md's next-bar-open fill rule |
| 6 | `contractSize` / sizing semantics | Not a decision — sizing fully overridden by CLAUDE.md engine |
| 7 | RSI threshold asymmetry / rarity | Not a decision — a design note, proceed as coded |
| 8 | Timeframe generalization (15m-tuned params on 5m/1h) | **RESOLVED (ruling E)** — base (T1) reuses the coded parameters (EMA 20/50/200, RSI 60/40, ATR mult 1.5) unmodified on 5m/15m/1h; per-timeframe re-tuning is a **Phase-7 variant** |
| 9 | `autoSnap=false` manual path | Not a decision — irrelevant to backtest, already assumed `autoSnap=true` |

**Residual for this strategy:** none. All rulings finalized (E applied 2026-07-05).
