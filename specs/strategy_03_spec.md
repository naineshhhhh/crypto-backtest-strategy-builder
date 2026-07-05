# Strategy 03 — Megalodon "BTC Indicator" — Contract Spec

> Source: `specs/pine/Megalodon.rtf` (Pine v4). Converted with
> `textutil -convert txt`. The RTF holds clean source; the converted text is ~41
> logical lines. Line numbers below are **sequential/logical** (`line ~N`) counted
> from the converted plain text, not TradingView editor line numbers — treat them
> as approximate. Where precision matters, the exact code is quoted.
>
> **CRITICAL FRAMING:** This is a Pine `study(...)` (an **indicator**), *not* a
> `strategy(...)`. It declares **no** `strategy.entry`, `strategy.exit`,
> `strategy.close`, stop, take-profit, sizing, pyramiding, commission, or
> `initial_capital`. It computes one oscillator value (`total_daily`), plots it,
> and paints the chart background green/red based on two thresholds. All "entry /
> exit" semantics below are the **implied** trading interpretation of the
> green (buy) / red (sell) background zones — the script itself never opens or
> closes a position. Anything that requires choosing *how* those zones become
> trades is recorded in Section 7 (Ambiguities), not invented here.

---

## 1. One-paragraph summary

Megalodon computes a single custom oscillator, `total_daily`, intended for the
**daily BTC chart**. On every bar it sweeps a family of trailing lookback windows
(from ~364 bars down to 6 bars, stepping by 7) and, for each window, measures
where the current close sits relative to that window's high–low range using
Fibonacci 0.382 / 0.618 retracement bands. Each window contributes a scaled score
(a value centered on 50000, pushed up when price is in the upper "sell" retracement
zone and down when in the lower "buy" zone); these are averaged and rescaled into a
final oscillator roughly bounded around ±100 via `fib_new = (100 - average) * -1`.
The chart background turns **green** when the oscillator is deeply negative
(`total_daily <= buy_below`, default −61.8 → oversold / accumulate) and **red**
when it is less negative / rising (`total_daily >= sell_above`, default −38.2 →
distribute). It is a mean-reversion / range-position gauge; the buy/sell zones are
purely visual (background color), with no order logic attached.

---

## 2. EXACT entry conditions (implied — no order code exists)

There are **no** `strategy.entry` calls. The only buy/sell classification in the
script is the background-color logic (`line ~38`):

```
color_new = total_daily <= buy_below ? color.new(color.green,78)
          : total_daily >= sell_above ? color.new(color.red,78)
          : color.new(color.gray,100)
```

Inputs (`line ~7–8`):
- `buy_below`  = `input(defval = -61.8, minval = -100, maxval = 100)` — "Buy Below Initial Trigger"
- `sell_above` = `input(defval = -38.2, minval = -100, maxval = 100)` — "Sell Above Initial Trigger"

**Implied LONG (buy) condition:** `total_daily <= buy_below` (default: `total_daily <= -61.8`).

**Implied SHORT (sell) condition:** `total_daily >= sell_above` (default: `total_daily >= -38.2`).

Note the two thresholds do **not** bracket zero: `sell_above (-38.2) > buy_below (-61.8)`.
The neutral (gray) band is `-61.8 < total_daily < -38.2`. Everything at or above
−38.2 is "sell", everything at or below −61.8 is "buy".

### The oscillator `total_daily` — exact computation

`total_daily = security(syminfo.tickerid, "", calculate_fib())` (`line ~36`). The
second arg `""` = current chart resolution (no HTF resample). `calculate_fib()`
is defined `line ~10–34`:

Per-bar procedure:
- Initialize (`line ~11–19`): `fib_gradual_increase_sum = 0.0`, `fib_average_count = 0`.
  (`fib_price_close = nz(close)`, `fib_price_high = nz(high)`, `fib_price_low = nz(low)`.
  `return_fib`, `fib_counter_for_reduction_of_total_value1`,
  `fib_value_color_increase_sum`, `fib_gradual_increase_average_total` are declared
  but **never used** — dead variables.)
- Loop (`line ~20`): `for i = 365 to 7` (i decreases 365 → 7 inclusive; ~359 iterations).
  - `fib_lookback_days = (i - 1)` (`line ~22`) → ranges 364 down to 6.
  - Guard (`line ~23`): `if (fib_lookback_days < bar_index)` — window only used once
    enough history exists. Early bars therefore average fewer windows.
  - `fib_average_count := fib_average_count + 1` (`line ~24`).
  - `fib_maximum = highest(fib_price_high, fib_lookback_days)` (`line ~25`) — highest
    high over the last `fib_lookback_days` bars (**includes current bar**).
  - `fib_minumum = lowest(fib_price_low, fib_lookback_days)` (`line ~26`).
  - `max_min_difference = fib_maximum - fib_minumum` (`line ~27`).
  - `fib_price_of_sell_618 = fib_maximum - (max_min_difference * 0.382)` (`line ~28`).
  - `fib_price_of_buy_618  = fib_maximum - (max_min_difference * 0.618)` (`line ~29`).
  - Zone classifier (`line ~30`), exact:
    ```
    fib_value = fib_price_close >= (fib_maximum - (0.382) * max_min_difference) ? 1
              : fib_price_close <= (fib_maximum - (0.618/100) * max_min_difference) ? -1
              : 0
    ```
    i.e. `+1` if close is at/above the 0.382 band (upper "sell zone"); `-1` if close
    is at/below the `(0.618/100)=0.00618` band (see Ambiguity #1 — this is
    `0.618/100`, NOT `0.618`); else `0`.
  - Score (`line ~31`), exact:
    ```
    fib_gradual_increase_average =
        fib_value == 1  ? (((((fib_price_close - fib_price_of_sell_618) / max_min_difference * 100) * 2617.801) + 100000) / 2)
      : fib_value == -1 ? (((((fib_price_of_buy_618 - fib_price_close) / max_min_difference * 100) * -2617.801) + 100000) / 2)
      : 50000
    ```
  - Accumulate (`line ~32`): `fib_gradual_increase_sum := fib_gradual_increase_sum + fib_gradual_increase_average`.
- After loop:
  - `fib_average_total = fib_gradual_increase_sum / (fib_average_count * 1000)` (`line ~33`).
  - `fib_new = (100 - fib_average_total) * -1` (`line ~34`) — this trailing expression
    is the function's **return value** (Pine returns the last expression).

So `total_daily = fib_new` on each bar.

---

## 3. EXACT exit conditions

- **Signal exits:** none defined. No `strategy.close`, `strategy.exit`, or crossover
  exit logic exists. (One could interpret a flip from buy-zone to sell-zone as an
  exit, but the script does not state this — see Ambiguity #4.)
- **Stop-loss:** none. **NO NATIVE STOP — fallback stop will apply per CLAUDE.md**
  (fallback = tighter of {native, 2×ATR(14) or fixed %}; here only the fallback exists).
- **Take-profit:** none defined.
- **Trailing logic:** none defined. (The oscillator internally uses trailing
  `highest`/`lowest` windows, but that is indicator math, not a trade trailing stop.)

---

## 4. Position sizing / pyramiding in the script

**None present.** Because this is a `study()`, there is no `strategy()` header and
therefore:
- No `default_qty_type` / `percent_of_equity` / fixed qty.
- No `pyramiding` setting.
- No `initial_capital`.
- No `commission_type` / `commission_value` / `slippage`.

Author intent on sizing is therefore **unspecified**. Per CLAUDE.md we OVERRIDE
with risk-based sizing regardless ($50 risk/trade, qty = $50 / stop_distance,
$6,250 notional cap, fallback 2×ATR stop). Record: the source contributes *nothing*
to sizing.

---

## 5. Timeframe assumptions & repaint analysis

**Timeframe assumption:** The oscillator is named `total_daily`, the loop comment
says *"Going in term of every 7 days starting at 30 days look back"*, and lookbacks
run to ~364 with `max_bars_back=366`. This strongly implies the intended chart is
the **1-day** timeframe, where "lookback_days" == bars == days. On any other
timeframe the "days" become "bars" and the Fibonacci windows no longer correspond to
days (see Ambiguity #5). For our backtest (5m/15m/1h), the windows are bar-counts,
not calendar days.

Repaint / non-determinism surface:

1. **`security(syminfo.tickerid, "", calculate_fib())`** (`line ~36`) — REPAINT-RISK
   (low, but flag). Second arg `""` means *same* resolution as the chart, so no HTF
   resampling and no classic HTF repaint. Because the whole expression is evaluated
   on the chart timeframe with no future offset, the value on a **closed** bar is
   final. *Proposed translation:* drop the `security()` wrapper entirely and compute
   `calculate_fib()` directly on the confirmed bar series (`""` security is a no-op on
   the same timeframe). Use each bar's *closed* OHLC only; no lag needed since there
   is no HTF.

2. **`highest(fib_price_high, N)` / `lowest(fib_price_low, N)`** (`line ~25–26`) —
   these windows **include the current bar's** high/low, and `fib_value` compares the
   current `close` against a range that contains the current bar. On a *closed* bar
   this is NOT lookahead (all values are finalized at close). *Proposed translation:*
   compute rolling max(high)/min(low) over the last N bars **inclusive of the signal
   bar**, evaluate signal at that bar's close, and (per CLAUDE.md) fill at next bar
   open. No future data is used.

3. **`bar_index` guard `if (fib_lookback_days < bar_index)`** (`line ~23`) —
   WARMUP-RISK (not repaint). The number of averaged windows (`fib_average_count`)
   grows as `bar_index` grows, so `total_daily`'s scale/level is unstable until
   `bar_index > 364`. *Proposed translation:* exclude the warmup region — do not emit
   signals until at least 365 bars of history exist (`bar_index >= 365`); mirror the
   exact `fib_lookback_days < bar_index` inclusion rule so early-bar values match
   TradingView, but treat pre-warmup bars as no-signal.

4. **`max_bars_back=366`** (`line ~5`) — engine must retain ≥ 366 bars of history to
   reproduce the deepest window. Not a repaint, a buffer requirement.

5. **`nz(close)/nz(high)/nz(low)`** (`line ~11,14,15`) — null-coalescing to 0 on
   missing data. On contiguous crypto candle data this is inert; only matters at the
   very first bar / gaps. Replicate by treating NaN OHLC as 0 (or, better, exclude
   gap bars — note deviation if we do).

No `barstate.*`, no `request.security` HTF pull, no `[ ]` future-referencing,
no `calc_on_every_tick`, no intrabar/`lookahead` flags are present.

---

## 6. TradingView-specific features that don't map to Python (logic-affecting only)

- **`study()` vs `strategy()`** — the single most important non-mapping item: there
  are **no** order primitives to translate. Our engine must supply *all* entry/exit
  execution around the raw oscillator; the Pine gives only a scalar + a color rule.
- **`security(tickerid, "", expr)`** — TradingView's data-request semantics; with `""`
  it is effectively identity on the chart timeframe. Maps to: just evaluate the
  expression on the loaded series (see Section 5.1).
- **Return-by-last-expression** in `calculate_fib()` — Pine returns the value of the
  final line (`fib_new`), even though `return_fib` was declared. Python must return
  `fib_new`, not the unused `return_fib` (=0.0). Getting this wrong yields all-zero
  output.
- **Cosmetic only (ignore for logic):** `plot(total_daily)` (`line ~40`),
  `bgcolor(color_new)` (`line ~41`), and the `color.new(...)` transparency args — these
  do not affect signal values, only display. The green/red *thresholds* inside
  `color_new` DO matter (they are the only buy/sell definition) and are captured in
  Section 2.
- **Integer `for` loop `365 to 7`** — descending loop is standard; maps directly to a
  Python range. No Pine-specific quirk beyond inclusive bounds (365…7 inclusive).

---

## 7. AMBIGUITIES (do not resolve silently — flag for user)

1. **Asymmetric / likely-buggy Fibonacci constant in `fib_value` (`line ~30`).** The
   *sell* side uses `0.382 * max_min_difference` (a proper 38.2% retracement), but the
   *buy* side uses `(0.618/100) * max_min_difference` = `0.00618 *` range — i.e. 0.618
   **percent**, not 61.8%. Meanwhile `fib_price_of_buy_618` (`line ~29`) is computed
   with the *correct* `0.618`. So the `-1` classification threshold sits almost at the
   window high (0.618% below max), making the "buy zone" trigger extremely often and
   asymmetrically vs the sell zone. Is the `/100` intentional or a typo for `0.618`?
   This materially changes every signal. **Needs user decision.**

2. **No order/entry semantics at all.** The script only paints backgrounds. Do we
   trade the zones as (a) enter-long-on-first-bar-that-enters-green-zone /
   enter-short-on-red, (b) hold-while-in-zone (stateful), or (c) something else? The
   Pine does not say. **Needs user decision on how zones → trades.**

3. **Thresholds don't straddle zero and default oscillator range is unverified.**
   `buy_below=-61.8`, `sell_above=-38.2` are both negative; the theoretical range of
   `fib_new` after the `(100 - avg)*-1` transform is not obviously ±100 and depends on
   the (possibly buggy) score formula and `2617.801` magic constant. We should verify
   the empirical range of `total_daily` on real BTC daily data before trusting the
   −61.8 / −38.2 cutoffs. **Flag for validation, not silent assumption.**

4. **Exit definition undefined.** With no exit code, does a position exit when the
   oscillator leaves the buy zone, when it enters the opposite zone, only on the
   fallback stop, or on a flip? Not stated. **Needs user decision** (interacts with #2).

5. **Intended timeframe.** Names/comments imply a **daily** chart ("days" lookbacks),
   but CLAUDE.md targets 5m/15m/1h (+ optional 4h/1d). On sub-daily timeframes the
   windows are bar-counts, not days, so the indicator's meaning shifts. Do we (a) run
   as-authored per-timeframe (T1 "as-is"), (b) restrict to 1d, or (c) rescale the
   lookback to preserve ~day semantics? **Needs user decision.**

6. **Magic constant `2617.801`** (`line ~31`) has no derivation in the source and is
   applied with opposite signs on the two branches. We will port it verbatim, but its
   correctness/intent is unverifiable from the code. **Flag.**

7. **`fib_value == 0` (neutral) contributes `50000`** to the sum (`line ~31` else
   branch), which after `/1000` scaling and the final transform pushes the oscillator
   toward a fixed baseline. Whether the author intended neutral windows to anchor the
   average at 50 (→ transformed) or to be excluded is unclear. We port as-written but
   note it drives the resting level of the oscillator. **Flag.**

8. **Loop bound `for i = 365 to 7`** yields `fib_lookback_days` of 364…6 in steps of 1
   (not "every 7 days" as the comment claims). The comment says "every 7 days" and
   "30 days look back", neither of which matches the actual code (step 1, up to 364).
   Trust the **code** (step 1, 364…6) over the comment, but flag the mismatch in case
   the author's true intent was a step of 7. **Needs user confirmation.**

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: primary plotted marker = the `bgcolor` zone (the only signal the script produces).
  Base entry = the bar where `total_daily` **crosses into** a zone (transitions to ≤
  `buy_below` for long, or to ≥ `sell_above` for short) — edge-triggered, not continuous
  re-entry while already inside the zone.
- EXIT: opposite signal (crossing into the other zone) OR fallback stop (2×ATR), whichever
  first.
- Bug ruling: **the `0.618/100` vs `0.618` asymmetry in `fib_value`'s buy-zone threshold is
  replicated exactly as coded**, per your ruling. Logged as a suspected bug; a "fixed" version
  (using `0.618` symmetric with the sell side) becomes a **Phase-7 variant**.

| # | Ambiguity | Status |
|---|---|---|
| 1 | `0.618/100` asymmetry | **RESOLVED** — replicate as-is; fixed version = Phase-7 variant |
| 2 | No order semantics (zones→trades) | **RESOLVED** — edge-triggered zone entry |
| 3 | Thresholds don't straddle zero / unverified range | Not a decision — use coded defaults, verify empirical range at Phase 2/4 |
| 4 | Exit definition | **RESOLVED** — opposite zone OR fallback stop |
| 5 | Intended timeframe (daily-named, run on 5m/15m/1h) | **RESOLVED (ruling E)** — base (T1) reuses the coded parameters unmodified on 5m/15m/1h (bar-counts, not calendar days); per-timeframe re-tuning is a **Phase-7 variant** |
| 6 | Magic constant `2617.801` | Not a decision — replicate as coded |
| 7 | Neutral zone contributes 50000 to sum | Not a decision — replicate as coded |
| 8 | Loop-bound vs comment mismatch | Already resolved in spec — trust code over comment |

**Residual for this strategy:** none. All rulings finalized (E applied 2026-07-05).
