# Strategy 02 Spec — CM_MacD_Ult_MTF (Custom MACD)

**Source Pine file:** `specs/pine/MACD custome.rtf`
**Original author:** ChrisMoody (header comment, updated 4-10-2014)
**Pine declaration:** `study(title="CM_MacD_Ult_MTF", shorttitle="CM_Ult_MacD_MTF")`

> **Line-number caveat:** The source was delivered as RTF and converted to plain
> text with `textutil`. Line numbers below are approximate and refer to the
> *logical* sequence of statements in the converted text (RTF conversion can
> collapse or shift blank lines). Where precision matters, the exact code is
> quoted verbatim.

---

## 1. One-paragraph summary

This is a **multi-timeframe MACD indicator**, not a trading strategy. It is
declared with `study()`, produces **no orders**, and defines **no entry, exit,
stop, or position-sizing logic**. It computes a classic MACD from the close:
`macd = EMA(close,12) − EMA(close,26)`, a signal line `signal = SMA(macd,9)`
(note: an **SMA**, not the conventional EMA), and a histogram `hist = macd −
signal`. It then optionally re-fetches those three series through
`security()` on a user-chosen timeframe (default 60 min, or the current chart
resolution) and only **plots** them — colouring the MACD line, drawing a
4-colour histogram, and placing dots where the MACD line crosses the signal
line. Any tradable rule (e.g. "go long on bullish cross") must be supplied by
us; the script itself only visualises MACD state.

---

## 2. EXACT entry conditions (long and short)

**There are NO entry conditions in the script.** It is a `study()` with no
`strategy.entry`, `strategy.order`, `buy`, `sell`, or `alertcondition` calls.

The only crossover-related construct present is a **plotting** call that marks
MACD/signal crosses with dots (line ~46):

```pine
plot(sd and cross(outMacD, outSignal) ? circleYPosition : na, title="Cross", style=circles, ...)
```

`cross()` here is **non-directional** — it fires on both up-crosses and
down-crosses and does not by itself define long vs short. The script also
computes two boolean state flags used only for **colouring** (lines ~35–36):

```pine
macd_IsAbove = outMacD >= outSignal   // MACD at or above signal
macd_IsBelow = outMacD < outSignal    // MACD below signal
```

The building blocks a downstream strategy would use, exactly as defined:

- `source = close` (line ~11)
- `fastLength = 12` (`input(12, minval=1)`, line ~20)
- `slowLength = 26` (`input(26, minval=1)`, line ~20)
- `signalLength = 9` (`input(9, minval=1)`, line ~21)
- `fastMA = ema(source, fastLength)` → `ema(close, 12)` (line ~23)
- `slowMA = ema(source, slowLength)` → `ema(close, 26)` (line ~24)
- `macd = fastMA − slowMA` (line ~26)
- `signal = sma(macd, signalLength)` → **`sma(macd, 9)`** (line ~27) — SMA, not EMA
- `hist = macd − signal` (line ~28)
- `outMacD = security(tickerid, res, macd)` (line ~30) — see Section 5
- `outSignal = security(tickerid, res, signal)` (line ~31)
- `outHist = security(tickerid, res, hist)` (line ~32)

Comparison operators are exactly `>=` (`macd_IsAbove`) and `<` (`macd_IsBelow`);
the cross uses Pine's `cross()` (either direction). **No threshold, no
zero-line filter, and no direction assignment for trading exists in the code.**
Deriving long/short rules from these primitives is deferred to Section 7
(Ambiguities), not invented here.

---

## 3. EXACT exit conditions

**NO NATIVE STOP — fallback stop will apply per CLAUDE.md.**

There are also **no signal exits, no take-profits, and no trailing logic** in
the script. Being a `study()`, it contains no `strategy.exit`,
`strategy.close`, stop, target, or trailing-stop construct of any kind. All
exit behaviour must come from our engine.

---

## 4. Position sizing / pyramiding in the script

**None present.** Because the script is a `study()` and not a `strategy()`,
there is:

- no `strategy(...)` header, so **no** `initial_capital`, `default_qty_type`,
  `default_qty_value`, `percent_of_equity`, `pyramiding`, `commission_type`, or
  `commission_value` settings;
- no author-intended sizing or pyramiding to record.

Per CLAUDE.md we override sizing with risk-based rules regardless; here there is
simply nothing to override. (For the record: the author's inputs are all
display toggles — `useCurrentRes`, `resCustom`, `smd`, `sd`, `sh`,
`macd_colorChange`, `hist_colorChange` — plus the MACD lengths 12/26/9.)

---

## 5. Timeframe assumptions & repaint analysis

**Timeframe model.** The indicator is designed to run on the chart's timeframe
but can pull MACD from a different (typically higher) timeframe:

```pine
res = useCurrentRes ? period : resCustom
```
- `useCurrentRes = input(true, ...)` → **defaults to true**, i.e. by default
  `res = period` (the current chart resolution) (line ~12).
- `resCustom = input(title=..., type=resolution, defval="60")` → if the user
  unchecks `useCurrentRes`, MACD is pulled from the **60-minute** timeframe
  (line ~13).

**Repaint risks — 3 `security()` calls, all flagged:**

1. **REPAINT-RISK — `outMacD = security(tickerid, res, macd)`** (line ~30)
2. **REPAINT-RISK — `outSignal = security(tickerid, res, signal)`** (line ~31)
3. **REPAINT-RISK — `outHist = security(tickerid, res, hist)`** (line ~32)

   *Why:* This is Pine v1-era `security()` with **no `lookahead` argument and no
   `[1]` offset**. When `useCurrentRes = false` and `res` is a higher timeframe
   (default 60m), these calls return the **still-forming** HTF value on
   intermediate chart bars, so historical plots repaint as the HTF bar
   develops. Even when `useCurrentRes = true` (`res == period`, same timeframe),
   the `security()` wrapper is redundant but generally non-repainting.

   *Proposed non-repainting translation:* Compute MACD directly on the target
   timeframe series and, for any HTF variant, use only the **last fully closed
   HTF bar**, lagged by one HTF bar (equivalent to
   `security(..., lookahead=barmerge.lookahead_off)[1]` / "confirmed HTF bar
   only"). Never use the in-progress HTF value on the decision bar. For the
   default same-timeframe case, drop `security()` entirely and use `macd`,
   `signal`, `hist` as computed.

**Other repaint/lookahead vectors:** none — no `barstate.*`, no
`request.*` beyond the `security()` above, no `[n]` future indexing.
(The only historical reference is `outHist[1]`, a backward reference used for
histogram colour direction, which is safe.)

---

## 6. TradingView-specific features that don't map to Python

**Logic-affecting:** essentially none, because there is no trading logic. Items
to be aware of for a faithful MACD computation:

- **`sma(macd, 9)` for the signal line (line ~27).** TradingView's *default*
  MACD uses an EMA signal, but **this script explicitly uses SMA**. Our Python
  MACD must replicate SMA-of-MACD, not EMA, to match. This is a real numeric
  difference, not cosmetic.
- **`ema()` seeding.** Match TradingView EMA seeding/warmup (per CLAUDE.md rule
  5) for `ema(close,12)` and `ema(close,26)`.
- **`cross(outMacD, outSignal)`** — Pine `cross()` is bidirectional; if ever
  used for signals, split into `crossover`/`crossunder` for direction.

**Cosmetic-only (no logic impact, ignore for backtest):** all `plot(...)`
calls, `hline(0, ...)`, `style=circles/histogram/line`, `linewidth`, every
colour variable (`plot_color`, `macd_color`, `signal_color`, `circleYPosition`)
and the colour-selection booleans `histA_IsUp`, `histA_IsDown`, `histB_IsDown`,
`histB_IsUp`, and the display toggles `smd`, `sd`, `sh`, `macd_colorChange`,
`hist_colorChange`. None affect trade logic.

- No `strategy.exit`, no `alertcondition`, no `bar_index` tricks, no
  `plotshape`-driven order logic present.

---

## 7. AMBIGUITIES (do not resolve silently)

1. **No trading strategy exists.** The source is a pure `study()` indicator with
   zero entry/exit/stop/sizing logic. The single largest ambiguity is: *what is
   the intended strategy?* Options a downstream author might mean — none stated
   in code:
   - Long on MACD-line crossing **above** signal (`crossover(outMacD, outSignal)`),
     short on crossing **below** (`crossunder`)?
   - Only trade crosses on one side of the zero line?
   - Use histogram sign/turn (`outHist` vs `outHist[1]`) as the trigger?
   This must be specified by the user before Phase 4; do not assume the classic
   cross rule by default.
2. **Direction of the `cross()` dot signal.** The script's only crossover call is
   non-directional. If it is chosen as the signal, we must confirm the mapping
   (up-cross → long, down-cross → short) rather than inferring it.
3. **Signal line is SMA, not EMA.** Confirm we should faithfully use `sma(macd,9)`
   (as written) rather than the conventional `ema(macd,9)`. They diverge
   numerically and would change any cross timing.
4. **Timeframe intent.** Default `useCurrentRes=true` means MACD on the chart
   timeframe. But `resCustom` defaults to `"60"`. For the 5m/15m/1h backtests in
   CLAUDE.md, do we (a) compute MACD on each backtest timeframe directly, or (b)
   treat this as an HTF-confirmation variant using a fixed 60m MACD? Both are
   plausible readings of the author's dual-mode design.
5. **`macd_IsAbove` uses `>=` (inclusive).** If the state flag were ever used as
   a trading condition, the equality case (`outMacD == outSignal`) is counted as
   "above". Confirm whether `>=` vs `>` matters for our chosen signal.
6. **HTF alignment / lag choice.** Given the repaint fix in Section 5, confirm
   the exact lag convention for any HTF variant (confirmed HTF bar lagged by one)
   so signal timing is reproducible.

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: primary plotted marker = the "Cross" dot (`cross(outMacD, outSignal)`), split by
  direction: `crossover(outMacD, outSignal)` → long, `crossunder(outMacD, outSignal)` → short.
  The `macd_IsAbove`/`macd_IsBelow` color-state flags, any zero-line filter, and any
  histogram-turn trigger are **Phase-7 variants**, not the base entry.
- EXIT: opposite cross (crossunder closes/reverses a long, crossover closes/reverses a short)
  OR fallback stop (2×ATR), whichever first.
- Timeframe mode: base case uses the script's own default (`useCurrentRes=true`) — MACD
  computed directly on each backtest timeframe (5m/15m/1h), no HTF re-fetch. The
  `resCustom="60"` HTF-confirmation mode becomes a **Phase-7 variant**.
- Bug ruling: N/A (no flagged bug in this script).

| # | Ambiguity | Status |
|---|---|---|
| 1 | No trading strategy exists — which rule? | **RESOLVED** — MACD/signal-line cross |
| 2 | Direction of `cross()` dot | **RESOLVED** — crossover=long, crossunder=short |
| 3 | SMA vs EMA signal line | **RESOLVED** — replicate as coded (SMA(9)); not a flagged bug |
| 4 | Timeframe intent (chart-TF vs 60m HTF) | **RESOLVED** — base = chart timeframe; HTF = Phase-7 variant |
| 5 | `macd_IsAbove` inclusive `>=` | Moot — base entry uses `crossover`/`crossunder`, not `IsAbove`/`IsBelow` |
| 6 | HTF alignment/lag choice | Moot for base — Phase-7 HTF variant only |

**Residual for this strategy:** none.
