# Strategy 01 Spec — "BTC bot" by RafaelZioni

> Source: `specs/pine/BTC bot by RafaelZioni.rtf` (Pine Script v4, `strategy("BTC bot", ...)`).
> Converted with `textutil -convert txt`. The RTF is short (~55 logical lines) and converts
> cleanly to a single flat block, so line numbers below are **approximate/sequential**
> ("line ~N") and are backed by verbatim code quotes. Treat the quotes, not the numbers,
> as authoritative.

---

## 1. One-paragraph summary

"BTC bot" is an overlay strategy that mixes a **smoothed-RSI oscillator** with **weekly
(higher-timeframe) classic pivot levels** to time entries, then scales out of positions at
four staged take-profit levels with a single shared percentage stop. The **long** signal
fires when a custom RSI-derived oscillator (`cc`) crosses above zero. The **short** signal
("sell") fires when the *previous bar's* close crosses above the weekly R3 resistance pivot.
Position size defaults to 100% of equity with `pyramiding=1`, and the author gates trade
direction with a `Strategy Direction` input that **defaults to long-only** (so short entries
are disabled unless the operator changes the input). Exits are managed entirely by four
`strategy.exit` orders that take profit at +3%/+5%/+7%/+10% and stop out at -15%.

---

## 2. EXACT entry conditions

### Shared inputs / indicator construction

- **Higher timeframe** (line ~11): `higherTF = input("W", type=input.resolution)` → weekly by default.
- **Weekly pivot source series** (lines ~12–14), fetched via `security(... , lookahead=true)`:
  ```
  pc = security(syminfo.tickerid, higherTF, close[1], lookahead=true)
  ph = security(syminfo.tickerid, higherTF, high[1],  lookahead=true)
  pl = security(syminfo.tickerid, higherTF, low[1],   lookahead=true)
  ```
  These are the previous weekly bar's close/high/low. (See Section 5 for repaint handling.)
- **Pivot levels** (lines ~16–24):
  ```
  PP := (ph + pl + pc) / 3
  R1 := PP + (PP - pl)
  S1 := PP - (ph - PP)
  R2 := PP + (ph - pl)
  S2 := PP - (ph - pl)
  factor = input(2)
  R3 := ph + factor * (PP - pl)
  S3 := pl - 2 * (ph - PP)
  ```
  Only **R3** is used by the entry logic. `PP, R1, R2, S1, S2, S3` are computed but **never
  referenced** in any entry/exit condition (dead code for logic purposes — see Ambiguity 8).
- **Smoothed-RSI oscillator** (lines ~26–32):
  ```
  length = input(21)
  p  = close
  vrsi = rsi(p, length)          // Wilder RSI of close, length 21
  pp   = ema(vrsi, length)       // EMA(21) of the RSI
  d    = (vrsi - pp) * 5
  cc   = (vrsi + d + pp) / 2
  ```
  Note the identifier `pp` (EMA of RSI) is distinct from `PP` (pivot); Pine is case-sensitive.

### LONG entry (line ~33 / ~37–38)

```
low1 = crossover(cc, 0)
l = low1
if l
    strategy.entry("buy", strategy.long)
```

- **Condition:** `crossover(cc, 0)` — true on the bar where `cc` crosses from ≤ 0 to > 0.
  Formally: `cc[1] <= 0 and cc > 0`.
- `cc = (vrsi + 5*(vrsi - pp) + pp) / 2`, where `vrsi = rsi(close, 21)` and `pp = ema(vrsi, 21)`.
- Order id: `"buy"`, direction `strategy.long`.
- (Threshold of `0` on an RSI-derived value flagged in Ambiguity 1.)

### SHORT entry (line ~35 / ~39–40)

```
sell = crossover(close[1], R3)
s = sell
if s
    strategy.entry("sell", strategy.short)
```

- **Condition:** `crossover(close[1], R3)` — true when the **previous bar's close** crosses
  from ≤ R3 to > R3. Formally: `close[2] <= R3[1] and close[1] > R3`.
  (Because the crossover argument is `close[1]`, the comparison is lagged one bar relative to
  the current bar; R3 is the current-bar value of the weekly R3 pivot.)
- Order id: `"sell"`, direction `strategy.short`.
- Note: this opens a **short** when price crosses **above** a resistance pivot (counter-trend
  / fade behavior). Recorded as written; see Ambiguity 2.

### Direction gate (lines ~8–10)

```
strat_dir_input = input(title="Strategy Direction", defval="long", options=["long","short","all"])
strat_dir_value = strat_dir_input == "long"  ? strategy.direction.long
                : strat_dir_input == "short" ? strategy.direction.short
                :                               strategy.direction.all
strategy.risk.allow_entry_in(strat_dir_value)
```

- **Default is `"long"`**, so `strategy.risk.allow_entry_in(strategy.direction.long)` **blocks
  all short entries** unless the operator sets the input to `"short"` or `"all"`. The `"sell"`
  short entry above is therefore inert under default settings (see Ambiguity 3).
  **Ruling C (2026-07-05): base backtest overrides this to `"all"` — both long and short entries
  are enabled for the base case**, not the shipped long-only default.

---

## 3. EXACT exit conditions

There are **NO separate signal-based exits** (no `strategy.close` on an opposing indicator
cross). All exits are handled by four `strategy.exit` bracket orders (lines ~48–51):

```
per(pcnt) =>
    strategy.position_size != 0 ? round(pcnt / 100 * strategy.position_avg_price / syminfo.mintick) : float(na)

stoploss = input(title=" stop loss",     defval=15, minval=0.01)
los = per(stoploss)
q1 = input(title=" qty_percent1", defval=25, minval=1)
q2 = input(title=" qty_percent2", defval=25, minval=1)
q3 = input(title=" qty_percent3", defval=25, minval=1)
tp1 = input(title=" Take profit1", defval=3,  minval=0.01)
tp2 = input(title=" Take profit2", defval=5,  minval=0.01)
tp3 = input(title=" Take profit3", defval=7,  minval=0.01)
tp4 = input(title=" Take profit4", defval=10, minval=0.01)
strategy.exit("x1", qty_percent = q1, profit = per(tp1), loss = los)
strategy.exit("x2", qty_percent = q2, profit = per(tp2), loss = los)
strategy.exit("x3", qty_percent = q3, profit = per(tp3), loss = los)
strategy.exit("x4",                   profit = per(tp4), loss = los)
```

- **`per(pcnt)` helper:** converts a *percent of average entry price* into a **number of ticks**:
  `round( pcnt/100 * strategy.position_avg_price / syminfo.mintick )`. Returns `na` when flat.
  So `profit`/`loss` in each `strategy.exit` are distances expressed in ticks that equal the
  stated percentage of the entry price.
- **Take-profit ladder (staged scale-out):**
  - `x1`: close **25%** (`q1`) of the position at **+3%** (`tp1`).
  - `x2`: close **25%** (`q2`) at **+5%** (`tp2`).
  - `x3`: close **25%** (`q3`) at **+7%** (`tp3`).
  - `x4`: close the **remaining 25%** (no `qty_percent` → all remaining) at **+10%** (`tp4`).
- **Stop-loss:** every exit order uses the **same** `loss = los = per(15)` = **15% of entry
  price** below (long) / above (short) the average entry. This is a **hard native stop**.
- **Direction-aware:** `strategy.exit` automatically applies profit above / loss below for
  longs and mirrored for shorts.

**Native stop present?** — **YES. The script defines a native stop: a fixed 15%-of-entry-price
stop (`loss = per(15)`) attached to all four exit orders.** (Per CLAUDE.md, the local fallback
stop of 2×ATR(14) is still computed and the *tighter* of {native 15%, fallback} binds; do not
edit the Pine logic.)

- **Trailing logic:** NONE. No `trail_points` / `trail_offset` / `trail_price` is used.

---

## 4. Position sizing / pyramiding (author intent — we OVERRIDE per CLAUDE.md)

From the `strategy(...)` header (line ~5) and inputs:

- `initial_capital = 10000`
- `default_qty_type = strategy.percent_of_equity`, `default_qty_value = 100` → each entry
  sizes to **100% of current equity**.
- `pyramiding = 1` → at most **1 open entry per direction** (no stacking of adds).
- `calc_on_order_fills = false`, `slippage = 0`.
- `commission_type = strategy.commission.percent`, `commission_value = 0.075` → **0.075%
  commission** per order.
- Scale-out quantities: 25% / 25% / 25% / remaining (via `qty_percent` on `strategy.exit`).
- Direction gate defaults to **long-only** (Section 2).

> Per CLAUDE.md we replace all of the above sizing with risk-based sizing ($50 risk/trade,
> qty = $50 / stop_distance, $6,250 notional cap, cross margin). Recorded here only to
> capture author intent. Note the author's 0.075% commission ≈ 7.5 bps, higher than our
> default 0.05% taker fee — our config value governs, not the script's.

---

## 5. Timeframe assumptions & repaint analysis

- **Chart/base timeframe:** unspecified by the script; per CLAUDE.md we backtest 5m/15m/1h.
- **Higher timeframe:** **Weekly (`"W"`)** via the `higherTF` input, used only to build pivots.
- `barstate.*`: **not used.** `calc_on_order_fills = false`.

### `security()` / HTF calls — REPAINT-RISK items

Three HTF fetches, all with `lookahead=true`:

1. **REPAINT-RISK — `pc = security(syminfo.tickerid, higherTF, close[1], lookahead=true)`** (line ~12)
2. **REPAINT-RISK — `ph = security(syminfo.tickerid, higherTF, high[1],  lookahead=true)`** (line ~13)
3. **REPAINT-RISK — `pl = security(syminfo.tickerid, higherTF, low[1],   lookahead=true)`** (line ~14)

**Nuance:** the combination `security(..., <series>[1], lookahead=barmerge.lookahead_on)` is the
*documented TradingView idiom for a NON-repainting previous-HTF-bar value* — the `[1]` offset
plus `lookahead_on` deterministically returns the **prior, fully-closed** weekly bar. On its own,
`lookahead=true` **without** the `[1]` offset would repaint (leak the still-forming bar). So this
code is on the safe side of the idiom, but it still must be translated deliberately and verified.

**Proposed non-repainting translation:** compute weekly pivots from the **last fully-closed
weekly candle only** (the weekly bar whose close timestamp ≤ current intraday bar's open), and
**lag by one completed weekly period** — i.e., during week *W* use pivots derived from week
*W−1*'s H/L/C. Assert in a unit test that no intraday bar ever consumes H/L/C of an unclosed
weekly bar (no lookahead into the current week).

- **`close[1]` in the short signal** (`crossover(close[1], R3)`, line ~35): uses the previous
  *intraday* bar's close — a backward reference, **not** a repaint. Preserve the one-bar lag.

---

## 6. TradingView-specific features that don't map cleanly to Python (logic-affecting only)

- **`strategy.exit` staged scale-outs (x1–x4).** Four partial exits with per-order
  `qty_percent` and a shared stop. Our event engine must support **partial position exits**
  and multiple simultaneous bracket orders on one position. If a bar's H/L hits several TP
  levels (or a TP and the stop) in one bar, apply the CLAUDE.md conservative tie-break
  (**stop assumed hit first**), and resolve TP levels in ascending order for the touched side.
  `x4` with no `qty_percent` = "all remaining" — must close whatever quantity is left.
- **`strategy.exit` profit/loss are in TICKS** (via `per()` and `syminfo.mintick`), tied to
  `strategy.position_avg_price`. In Python, translate to price offsets: `stop = entry*(1∓0.15)`,
  TP levels `entry*(1±0.03/0.05/0.07/0.10)` (mirrored for shorts). No literal tick rounding
  needed beyond matching exchange tick size if we want parity.
- **`strategy.risk.allow_entry_in(...)`** — a direction filter; implement as an entry gate,
  not decoration. Default long-only must be honored (or explicitly overridden per variant).
- **`pyramiding = 1`** — cap of one entry per direction; enforce in the engine's position state.
- **`strategy.percent_of_equity` / `default_qty_value = 100`** — sizing directive; **overridden**
  by our risk-based sizing (Section 4), but noted so we don't accidentally reintroduce it.
- **Cosmetic-only (ignore for logic):** `overlay = true`. No `plot`, `label`, `alertcondition`,
  or `bar_index` tricks are present in this script.

---

## 7. AMBIGUITIES (do not resolve silently — flagged for the user)

1. **Long threshold `crossover(cc, 0)`.** `cc` is derived from RSI (0–100) via
   `cc=(vrsi+5*(vrsi-pp)+pp)/2`; it generally oscillates well above 0 and crosses zero only in
   extreme RSI collapses. Is a threshold of **0** intended (rare long signals), or is it a
   proxy for a different level (e.g., a momentum/zero-line on a de-meaned series)? Cannot be
   determined from the code — confirm intended long-entry frequency before implementation.
2. **Short direction vs. resistance breakout.** The `"sell"` short fires when `close[1]` crosses
   **above** R3 resistance (`crossover(close[1], R3)`). This is a counter-trend fade; verify
   this is intended and not an inverted sign (e.g., author may have meant crossunder / a support
   level). Recorded as written; not changed.
3. **Default long-only gate.** `Strategy Direction` defaults to `"long"`, disabling the short
   entry entirely. Which configuration do we backtest — long-only (as shipped), short-only, or
   `"all"`? This materially changes results and must be specified per variant.
4. **`lookahead=true` semantics.** Confirm the `security(...,[1], lookahead_on)` idiom resolves
   to the prior fully-closed weekly bar in our loader, exactly (Section 5). Needs a
   known-answer alignment test against Delta weekly candles before trusting.
5. **Stop = 15% of entry.** The native stop is a flat 15% of entry price (very wide). Confirm we
   report the strategy honestly with the wide native stop while the tighter CLAUDE.md fallback
   (2×ATR / fixed %) actually binds — and clarify whether the 15% should ever be the binding
   stop in any reported variant.
6. **Partial-exit accounting under risk-based sizing.** Our sizing sets one qty from a single
   stop distance, but the script scales out in 25% tranches at 4 TPs. Confirm how the trade log
   records staged exits (one trade row vs. four) and how MAE/MFE and PnL columns attribute to a
   scaled-out position.
7. **Pivot factor asymmetry.** `R3 = ph + factor*(PP-pl)` uses `factor=input(2)`, but
   `S3 = pl - 2*(ph-PP)` hard-codes `2`. Only R3 is used, so S3 is moot here, but confirm the
   hard-coded `2` vs input is intentional (in case S-side is later enabled).
8. **Unused pivots.** `PP, R1, R2, S1, S2, S3` are computed but never used in entry/exit logic.
   Confirm they are inert (safe to omit) and not intended to feed a filter the author dropped.
9. **Commission mismatch.** Script sets 0.075% commission; our fee config default is 0.05%
   taker + slippage/funding. Confirm we use our config (not the script's) for all reported PnL.
10. **Base timeframe unspecified.** The script names no chart timeframe; we run 5m/15m/1h.
    Confirm which base timeframes constitute the "as-is" (T1) baseline for this strategy.

---

## 8. Resolution status (rulings applied)

**Rulings applied:**
- ENTRY: unchanged — this script already declares explicit `strategy.entry` calls (not derived),
  so "primary plotted marker" = the coded long/short conditions as-is (`cc` crosses 0;
  `close[1]` crosses R3).
- EXIT: base case = opposite signal OR fallback stop, **except this strategy keeps its native
  stop** per your ruling — effective stop = tighter of {15% native, 2×ATR fallback}. The
  4-tranche TP ladder (x1–x4) is now a **Phase-7 variant**, not part of the base exit; base
  exit fires in full on (a) the opposite `strategy.entry` signal or (b) the stop, whichever
  comes first.
- Bug ruling: N/A (no flagged bug in this script).

| # | Ambiguity | Status |
|---|---|---|
| 1 | `cc` zero-threshold intent/frequency | **RESOLVED (ruling A)** — replicate as-is; logged as a note, not changed |
| 2 | Short = fade above R3, possible inverted sign | **RESOLVED (ruling B)** — replicate as written; logged as a suspicion, OOS will judge whether it holds up |
| 3 | Default long-only vs short vs all | **RESOLVED (ruling C)** — base direction = **BOTH long and short enabled** (`strategy.direction.all`, not the shipped long-only default) |
| 4 | `lookahead=true` idiom verification | Not a decision — implementation/testing task, proceeds at Phase 2/4 |
| 5 | Wide 15% native stop vs fallback | **RESOLVED** — tighter-of rule confirmed by your ruling |
| 6 | Partial-exit accounting (4-tranche TP) | **RESOLVED** — TP ladder is a Phase-7 variant; base case has no partial exits |
| 7 | Pivot factor asymmetry (R3 vs S3) | Moot — S3 unused in entries |
| 8 | Unused pivots (PP/R1/R2/S1/S2/S3) | Moot — confirmed dead code |
| 9 | Commission mismatch | **RESOLVED** — our config always governs, per CLAUDE.md |
| 10 | Base timeframe unspecified | **RESOLVED** — CLAUDE.md already specifies 5m/15m/1h |

**Residual for this strategy:** none. All rulings finalized (A, B, C applied 2026-07-05).
