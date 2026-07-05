# Strategy 05 — Supertrend (ATR trend-follow)

> Source: `specs/pine/Supertrend.rtf` (Pine v4). Converted with
> `textutil -convert txt`. The RTF converted cleanly to one Pine statement per
> line, so line numbers below are reliable, but I still cite them as "line ~N"
> plus a code quote in case whitespace/wrapping shifted anything.
>
> **CRITICAL CONTEXT:** the source is a `study(...)` (an *indicator*), **not** a
> `strategy(...)`. It contains **no** `strategy.entry`, `strategy.exit`,
> `strategy.close`, position sizing, stops, or targets. It only computes a trend
> state and emits `buySignal` / `sellSignal` booleans plus `alertcondition`s.
> Everything about how those signals become trades (entry, exit, flat-vs-reverse,
> sizing, stop) is therefore **not defined by the author** and is captured in
> Section 7 (Ambiguities) rather than invented here.

---

## 1. Summary

Supertrend is a single-indicator trend-following system built on ATR bands. It
places a lower band (`up = source − Multiplier×ATR`) and an upper band
(`dn = source + Multiplier×ATR`) around the price, ratchets each band in the
trend's favor so they never loosen, and holds a discrete `trend` state of +1
(uptrend) or −1 (downtrend). The trend flips to +1 when close crosses above the
prior upper band and to −1 when close crosses below the prior lower band. A
**Buy** signal fires on the bar where trend flips −1→+1; a **Sell** signal fires
on the bar where trend flips +1→−1. Defaults: ATR period 10, multiplier 3.0,
source = hl2, ATR computed with Wilder's smoothing.

---

## 2. EXACT entry conditions

The script defines *signals*, not orders. The two signal booleans are:

- **Buy signal (long):** `buySignal = trend == 1 and trend[1] == -1`
  — the current bar's trend is up AND the previous bar's trend was down (a −1→+1 flip). Line ~24:
  `buySignal = trend == 1 and trend[1] == -1`
- **Sell signal (short):** `sellSignal = trend == -1 and trend[1] == 1`
  — current trend down AND previous trend up (a +1→−1 flip). Line ~28:
  `sellSignal = trend == -1 and trend[1] == 1`

### Inputs / parameters (lines ~4–10)
| Input | Var | Type | Default | Line |
| ----- | --- | ---- | ------- | ---- |
| ATR Period | `Periods` | integer | **10** | ~4 `input(title="ATR Period", ... defval=10)` |
| Source | `src` | series | **hl2** | ~5 `input(hl2, title="Source")` |
| ATR Multiplier | `Multiplier` | float | **3.0** (step 0.1) | ~6 `input(... defval=3.0)` |
| Change ATR Calc Method? | `changeATR` | bool | **true** | ~7 `input(... defval=true)` |
| Show Buy/Sell Signals? | `showsignals` | bool | true | ~8 (cosmetic only) |
| Highlighter On/Off? | `highlighting` | bool | true | ~9 (cosmetic only) |

### Indicator computation (the full formula, lines ~11–23)
1. **ATR selection** (lines ~11–12):
   - `atr2 = sma(tr, Periods)` — simple moving average of true range.
   - `atr = changeATR ? atr(Periods) : atr2`.
   - Since `changeATR` defaults to **true**, the active ATR is Pine's `atr(Periods)`,
     which uses **RMA / Wilder's smoothing** (period 10). The `sma(tr, Periods)`
     branch is only used if the user flips `changeATR` to false.
   - Per CLAUDE.md Rule 5, ATR must use Wilder's smoothing — consistent with the default.
2. **Lower band `up`** (lines ~13–15):
   - `up = src − (Multiplier × atr)`
   - `up1 = nz(up[1], up)` (previous bar's `up`, seeded to current on first bar).
   - `up := close[1] > up1 ? max(up, up1) : up`
     — if the *previous* close was above the prior lower band, the lower band can
     only ratchet up (never down): take `max(up, up1)`; otherwise reset to raw `up`.
3. **Upper band `dn`** (lines ~16–18):
   - `dn = src + (Multiplier × atr)`
   - `dn1 = nz(dn[1], dn)`
   - `dn := close[1] < dn1 ? min(dn, dn1) : dn`
     — if previous close was below the prior upper band, the upper band can only
     ratchet down: take `min(dn, dn1)`; otherwise reset to raw `dn`.
4. **Trend state** (lines ~19–23):
   - `trend = 1`; `trend := nz(trend[1], trend)` (persist previous; seed +1).
   - `trend := trend == -1 and close > dn1 ? 1 : trend == 1 and close < up1 ? -1 : trend`
     — flip to **+1** when in downtrend AND current `close` > previous upper band `dn1`;
       flip to **−1** when in uptrend AND current `close` < previous lower band `up1`;
       otherwise hold.

**Comparison operators are exact:** strict `>` and `<` throughout (no `>=`/`<=`).
The trend test uses the **current bar close** against the **previous bar's** band
(`dn1`/`up1`), and the band ratchet uses the **previous bar close** (`close[1]`).

**Warmup:** ATR(10) needs ≥10 bars; exclude signals until ATR is fully seeded
(CLAUDE.md Rule 5). The very first bar seeds `trend = +1`, so the first genuine
signal is only meaningful after warmup.

---

## 3. EXACT exit conditions

**The script defines NO exits, NO stop-loss, NO take-profit, and NO trailing exit
orders.** It is an indicator; there is no `strategy.exit`, `strategy.close`, or
stop level anywhere in the source. The only recurring events are the opposite
signals themselves (`sellSignal` after a long, `buySignal` after a short).

- Signal exit: not defined as an order. Whether an opposite flip closes the
  current position (stop-and-reverse) or is a separate concept is **undefined** —
  see Section 7.
- Stop-loss: **NO NATIVE STOP — fallback stop will apply per CLAUDE.md**
  (2 × ATR(14) or fixed %, effective stop = tighter of native vs fallback; here
  there is no native stop, so the fallback stop is the *only* stop).
- Take-profit: none.
- Trailing logic: the *band* ratchets (Section 2, steps 2–3), but this drives the
  trend flip, not an exit order. There is no `strategy`-level trailing stop.

---

## 4. Position sizing / pyramiding

**None present.** Because the source is a `study(...)`, there is no
`strategy(...)` declaration and therefore **no** `default_qty_type`,
`default_qty_value`, `percent_of_equity`, `pyramiding`, `initial_capital`,
`commission_type`, `commission_value`, or `slippage` setting to record. The
author specified nothing about position size or scaling.

→ Sizing/stops are supplied entirely by our engine per CLAUDE.md: $50 risk/trade,
qty = $50 / stop_distance, $6,250 notional cap, fallback 2×ATR(14) stop.

---

## 5. Timeframe assumptions & repaint analysis

- **Declared timeframe:** none forced. `study(..., resolution="")` (line ~2) —
  empty resolution means the indicator runs on the **chart's** timeframe. We will
  backtest at 5m / 15m / 1h per CLAUDE.md.
- **`request.security()` / higher-timeframe data:** **NONE.** No `security` call
  exists. No HTF confirmation is built in.
- **`barstate.*`:** **NONE.**
- **`bar_index` tricks:** **NONE.**

### Repaint assessment
1. **Intrabar signal flicker (REPAINT-RISK — standard Supertrend behavior).**
   `trend`, `up`, `dn`, and hence `buySignal`/`sellSignal` are recomputed on every
   tick of the *forming* bar, so on a live chart the signal can appear then vanish
   before the bar closes. **Non-repainting translation:** evaluate the indicator
   only on **closed bars** (decision on bar N's confirmed close), and execute the
   fill at bar **N+1 open** — exactly the CLAUDE.md no-lookahead rule. On closed
   historical bars the Supertrend value is stable, so with this discipline it does
   **not** repaint. No lag beyond the standard N→N+1 fill is required.
2. **`resolution=""` input (LOW / conditional REPAINT-RISK).** The study exposes a
   resolution field; if a user ever set it to a higher timeframe, Pine would fetch
   HTF data (implicit `security`) and could repaint. As written (empty) this does
   not occur. **Translation:** ignore the field; run strictly on the native
   backtest timeframe. If an HTF variant is ever wanted, use only the last
   *confirmed* HTF bar (lag one HTF bar) per CLAUDE.md.

No other repaint vectors found.

---

## 6. TradingView-specific features not mapping to Python

Logic-affecting: **none.** The script has no `strategy.exit`/`strategy.close`
behaviors, no `calc_on_order_fills`, no `calc_on_every_tick`, no
`process_orders_on_close`. Items present but **cosmetic / non-logic** (safe to
ignore in Python):

- `plot(...)` / `plotshape(...)` for the up/down trend lines and Buy/Sell labels
  (lines ~23, ~25–27, ~29–31) — display only.
- `mPlot = plot(ohlc4, ...)` and the two `fill(...)` highlighter calls
  (lines ~32–36) — display only.
- `showsignals`, `highlighting`, `color.*`, `transp`, `precision=2`,
  `format=format.price` — display only.
- `alertcondition(buySignal, ...)`, `alertcondition(sellSignal, ...)`,
  `alertcondition(changeCond, ...)` where `changeCond = trend != trend[1]`
  (lines ~37–40) — these mirror the `buySignal`/`sellSignal`/flip booleans already
  captured in Section 2; they place no orders and add no new logic.

`nz(...)` seeding (`nz(up[1],up)`, `nz(dn[1],dn)`, `nz(trend[1],trend)`) must be
replicated in Python for first-bar / warmup behavior, but that is ordinary
series handling, not a TV-only feature.

---

## 7. AMBIGUITIES (do not resolve silently)

1. **Indicator vs strategy — no order semantics at all.** The source is a
   `study`, so it never states how a signal becomes a trade. We must decide (with
   user) how to translate `buySignal`/`sellSignal` into entries. Nothing below is
   assumed.
2. **Flat-between vs stop-and-reverse (always-in-market).** Supertrend is
   conventionally always-in-market (a sell flip closes the long AND opens a short,
   and vice-versa). But the script does not say this. Options: (a) SAR / always-in;
   (b) long-only, flat on sell; (c) enter on signal, exit only on fallback stop or
   opposite signal without reversing. This must be chosen explicitly.
3. **Does an opposite signal act as the exit?** Since no exit is coded, whether
   `sellSignal` closes an open long (and `buySignal` closes an open short) is
   undefined and depends on the choice in ambiguity #2.
4. **`changeATR` ATR method.** Default `true` → Wilder `atr()`. Do we lock to the
   default (Wilder, matches CLAUDE.md Rule 5) or expose the `false` branch
   (`sma(tr, Periods)`) as a variant? Assuming the default is reasonable but should
   be confirmed as a fixed choice for Phase 4.
5. **Source = hl2 default.** Should backtests keep `src = hl2`, or is `close`/other
   a permitted permutation (T2)? Default hl2 is used unless told otherwise.
6. **Initial trend seed = +1.** The code seeds `trend = 1` on the first bar, which
   can manufacture an artificial first flip. Confirm we simply suppress signals
   during warmup rather than treating the seed as a real long bias.
7. **Signal on same bar as fill vs next bar.** The Pine boolean is true on the
   flip bar's close; CLAUDE.md mandates next-bar-open fills. Confirm we always fill
   at N+1 open (no same-bar-close entry), including for the SAR reversal case.
8. **Which symbols/timeframes constitute the base run.** Not a script issue but
   the script forces none; base = 5m/15m/1h on BTC/ETH/SOL per CLAUDE.md unless
   narrowed.

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: unchanged — `buySignal`/`sellSignal` (trend flip) are already the script's only
  plotted markers.
- EXIT: opposite signal OR fallback stop, whichever first. Since `buySignal`/`sellSignal` are
  defined as the trend-flip event itself, an opposite signal both closes the current position
  and opens the new one on the same bar — this ruling naturally resolves the flat-vs-SAR
  question in favor of **stop-and-reverse (always-in-market)**.
- Bug ruling: N/A.

| # | Ambiguity | Status |
|---|---|---|
| 1 | No order semantics at all | **RESOLVED** — buy/sell signal = entry |
| 2 | Flat-between vs stop-and-reverse | **RESOLVED** — stop-and-reverse (see above) |
| 3 | Opposite signal as exit? | **RESOLVED** — yes |
| 4 | `changeATR` method (Wilder vs SMA) | **RESOLVED** — base uses script default (Wilder); SMA-ATR = Phase-7 variant |
| 5 | Source = hl2 vs close | **RESOLVED** — base uses script default (`hl2`); `close` = Phase-7 variant |
| 6 | Initial trend seed = +1 | Not a decision — replicate as coded, exclude warmup per CLAUDE.md rule 5 |
| 7 | Signal-bar vs fill-bar timing | Not a decision — governed by CLAUDE.md's next-bar-open fill rule |
| 8 | Base symbols/timeframes | Not a decision — already specified by CLAUDE.md |

**Residual for this strategy:** none.
