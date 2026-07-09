# Phase 6 -- Conditional Edge Analysis

> Scope: **dynamic_rr_btc15m** and **smart_money_concepts_luxalgo** only (per your
> instruction, the other six strategies are retired from this analysis). Source:
> consolidated per-trade log across all 15 symbol x timeframe combinations for
> each strategy (`reports/trades_*.parquet`). Ranked on `pnl_net_all`. Any slice
> under 30 trades is INSUFFICIENT_SAMPLE and no conclusion is drawn from it. An
> edge must hold in **both** IS and OOS to count as anything more than noise.
>
> Mandate for this phase: try to break these strategies, not confirm them. Default
> assumption for every promising-looking slice is that it's noise until it
> survives (a) the 30-trade floor in both splits, (b) the same sign in both
> splits, and (c) a magnitude that doesn't swing wildly between splits.

## Methodology notes (read before the tables)

1. **"Month" cut = calendar month-of-year (January..December), pooled across
   years**, not the specific `YYYY-MM` label. The specific-month label would
   fragment ~30 months of data into buckets too thin to ever pass the 30-trade
   floor; month-of-year pools 2-3 calendar instances of each month across the
   data window.
2. **Statistical-independence caveat on month-of-year:** a 30+ trade bucket for
   "March" is NOT 30 independent observations of "March-ness" -- it's trades
   drawn from only 2-3 *actual* March calendar months (2024, 2025, maybe 2026).
   The 30-trade rule is a floor on trade count, not on independent occurrences.
   Any month-of-year finding below is flagged as lower-confidence than a
   session or weekday finding with the same trade count, because session/weekday
   buckets recur weekly across the whole ~2.5-year window (100+ independent
   occurrences) while a month recurs only 2-3 times.
3. **`config/events.yaml`** was populated this phase via web research (33 events,
   Dec 2023 -- Jul 2026): SEC ETF decisions, the April 2024 halving, the full
   FOMC meeting calendar, and the major documented liquidation cascades / exchange
   hacks (Aug 2024 yen carry-trade unwind, Feb 2025 Bybit hack, Apr 2025 and Oct
   2025 tariff crashes, Feb 2026 and Jun 2026 liquidation cascades). **Scope
   decision:** individual monthly CPI/NFP prints were NOT enumerated (would add
   ~60 more entries for marginal analytical value given how few event-day trades
   any strategy generates) -- noted explicitly rather than silently omitted.
4. Baseline (all trades, no slicing) is shown per strategy so every cut can be
   read as "better/worse than blanket," not just "positive/negative."

---

## Strategy: dynamic_rr_btc15m

**Baseline:** IS n=1244, expectancy net $4.70/trade | OOS n=330, expectancy net $5.97/trade

### Session (overlaps flagged as their own bucket)

| Session | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| Sydney,Tokyo (00:00-06:00 UTC overlap) | 283 | 22.76 | 77 | 32.39 | **VALIDATED** -- both >=30, both positive, both ~5x baseline, modest 1.4x IS->OOS ratio |
| Tokyo | 89 | 30.61 | 21 | -30.20 | SUGGESTIVE only -- OOS insufficient (n=21); can't confirm |
| Tokyo,London | 62 | 16.94 | 14 | 39.48 | SUGGESTIVE only -- OOS insufficient (n=14) |
| London | 186 | -13.03 | 59 | 4.85 | NOISE -- sign flip |
| London,NewYork | 231 | 4.21 | 48 | -10.38 | NOISE -- sign flip |
| NewYork | 308 | -7.64 | 98 | 0.01 | NOISE -- flat/negative both sides, no edge either direction |
| Sydney | 85 | -6.63 | 13 | -17.87 | INSUFFICIENT_SAMPLE (OOS n=13) |

### Weekday

| Weekday | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| Sunday | 180 | -5.23 | 53 | -15.08 | **VALIDATED (avoid)** -- consistently negative both sides |
| Thursday | 177 | -9.59 | 45 | -12.80 | **VALIDATED (avoid)** -- consistently negative both sides |
| Tuesday | 173 | 11.37 | 65 | 48.98 | SUGGESTIVE -- both positive, both >30, but 4.3x magnitude swing IS->OOS is a stability red flag; not clean enough to call VALIDATED |
| Monday | 212 | 2.45 | 61 | 34.35 | NOISE -- IS is indistinguishable from baseline (2.45 vs 4.70 baseline), OOS spike isn't corroborated by IS |
| Friday | 186 | 25.13 | 47 | -12.76 | NOISE -- sign flip |
| Wednesday | 209 | 9.97 | 35 | -23.29 | NOISE -- sign flip |
| Saturday | 107 | -7.08 | 24 | -21.65 | INSUFFICIENT_SAMPLE (OOS n=24) |

### Month of year

| Month | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| December | 90 | -17.06 | 62 | -37.45 | **VALIDATED (avoid), low-confidence** -- consistent, but only 2 calendar Decembers in the data |
| June | 144 | -26.84 | 37 | -12.44 | **VALIDATED (avoid), low-confidence** -- consistent, only 2-3 calendar Junes |
| March | 85 | -10.27 | 34 | -43.26 | **VALIDATED (avoid), low-confidence** -- consistent, only 2 calendar Marches |
| April | 139 | 23.60 | 38 | -3.78 | NOISE -- sign flip |
| May | 184 | 0.30 | 50 | 64.53 | NOISE -- IS flat, OOS spike uncorroborated |
| November | 35 | 53.78 | 32 | -2.32 | NOISE -- effectively flat/negative OOS |
| January | 153 | -19.65 | 23 | 194.28 | **NOISE, outlier-driven** -- sign flip plus an implausible OOS magnitude (194/trade on 23 trades screams 1-2 outlier winners, not a pattern) |
| August, February, July, October, September | -- | -- | <30 or 0 | -- | INSUFFICIENT_SAMPLE |

### Month start / end

| Cut | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| month_start_flag=True | 112 | -4.60 | 35 | -7.73 | **VALIDATED (avoid)** -- consistent, both >=30, modest magnitude |
| month_end_flag=True | 125 | -11.26 | 41 | 15.34 | NOISE -- sign flip |

### Event day

| Cut | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| event_day_flag=True | 49 | 8.53 | 6 | -8.01 | INSUFFICIENT_SAMPLE (OOS n=6) -- IS barely above baseline (8.53 vs 4.70) anyway, not a dramatic finding even if OOS had more data |

### Pairwise interaction tested: session=Sydney,Tokyo AND weekday=Tuesday

| | IS | OOS |
|---|---|---|
| P(win \| session=Sydney,Tokyo) | n=283, exp=22.76 | n=77, exp=32.39 |
| P(win \| weekday=Tuesday) | n=173, exp=11.37 | n=65, exp=48.98 |
| P(win \| both) | n=30, exp=17.39 | n=9, exp=146.21 (**INSUFFICIENT_SAMPLE**) |

IS interaction cell (n=30, exp=17.39) is *lower* than the Sydney,Tokyo single-factor
alone (22.76) -- no evidence of positive compounding, and the OOS cell is far too
thin (n=9) to say anything. **No validated interaction effect.**

---

## Strategy: smart_money_concepts_luxalgo

**Baseline:** IS n=2009, expectancy net $2.59/trade | OOS n=240, expectancy net $5.87/trade

> **Fractal-pivot approximation reminder (applies to every row below):** this
> strategy's swing-pivot detection is the Phase 4 fractal approximation, not the
> original 848-line `leg()` algorithm. That means *which exact bars* count as
> entries -- and therefore every trade count and session/weekday distribution
> below -- would likely shift somewhat under a line-for-line reproduction. Read
> every "VALIDATED" label for this strategy as "validated for this
> implementation," not as proof the original indicator has the same conditional
> structure.

### Session (overlaps flagged as their own bucket)

| Session | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| London,NewYork (13:00-16:00 UTC overlap) | 447 | 11.70 | 43 | 23.52 | **VALIDATED** -- both >=30, both positive, both ~4x baseline, modest 2x IS->OOS ratio |
| London (alone) | 297 | -9.69 | 33 | -14.88 | **VALIDATED (avoid)** -- consistently negative; notable that London *alone* is bad while the London/NewYork *overlap* is good, a coherent (not just noisy) contrast |
| Sydney,Tokyo | 407 | 1.38 | 56 | 46.58 | NOISE -- IS is flat/at-baseline, OOS spike is uncorroborated by IS |
| NewYork (alone) | 489 | 4.07 | 77 | -16.40 | NOISE -- sign flip |
| Sydney | 137 | 24.48 | 19 | -44.16 | INSUFFICIENT_SAMPLE (OOS n=19) -- and the little OOS evidence available is strongly negative, a warning sign, not just "unconfirmed" |
| Tokyo, Tokyo+London | -- | -- | <30 | -- | INSUFFICIENT_SAMPLE |

### Weekday

| Weekday | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| Friday | 301 | -5.47 | 31 | -26.35 | **VALIDATED (avoid)** -- consistently negative, OOS n right at the floor (31) but holds |
| Sunday | 346 | -3.83 | 41 | -34.87 | **VALIDATED (avoid)** -- consistently negative both sides |
| December (see month table) | | | | | |
| Monday | 337 | 8.31 | 49 | 46.55 | SUGGESTIVE -- both positive, both >30, but 5.6x magnitude swing is a stability red flag |
| Thursday | 264 | 5.42 | 30 | 67.16 | SUGGESTIVE -- both positive but OOS n is exactly at the 30 floor (thin) and the jump is 12x -- treat as unconfirmed |
| Tuesday | 288 | -3.44 | 33 | 32.28 | NOISE -- sign flip |
| Wednesday | 285 | 20.02 | 38 | -40.11 | NOISE -- sign flip |
| Saturday | 188 | -4.13 | 18 | -10.13 | INSUFFICIENT_SAMPLE (OOS n=18) |

### Month of year

| Month | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| December | 160 | -15.54 | 33 | -45.19 | **VALIDATED (avoid), low-confidence** -- consistent, only 2-3 calendar Decembers |
| January | 137 | -10.36 | 34 | 151.69 | **NOISE, outlier-driven** -- sign flip plus an implausible OOS magnitude (one or two large winners in a 34-trade bucket, not a pattern) |
| All others | -- | -- | <30 | -- | INSUFFICIENT_SAMPLE |

### Month start / end

| Cut | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| month_start_flag=True | 204 | 11.83 | 24 | 59.68 | INSUFFICIENT_SAMPLE (OOS n=24) -- promising IS, cannot confirm |
| month_end_flag=True | 208 | -6.83 | 28 | 49.14 | INSUFFICIENT_SAMPLE (OOS n=28) and sign flip anyway -- not promising even ignoring the sample issue |

### Event day -- the standout example of a manufactured-looking edge

| Cut | IS n | IS exp net | OOS n | OOS exp net | Verdict |
|---|---|---|---|---|---|
| event_day_flag=True | 75 | 30.14 | 6 | -53.83 | **NOISE / textbook trap** -- IS looks dramatic (75 trades, 11.6x baseline expectancy) but OOS has only 6 trades and they're strongly negative. This is exactly the "IS looks amazing, one split disagrees" pattern the hard rules exist to catch. Do NOT report this as an edge despite the large, superficially-convincing IS sample. |

### Pairwise interactions tested: session=London,NewYork AND weekday={Monday, Thursday}

| | IS | OOS |
|---|---|---|
| P(win \| session=London,NewYork) | n=447, exp=11.70 | n=43, exp=23.52 |
| P(win \| weekday=Monday) | n=337, exp=8.31 | n=49, exp=46.55 |
| P(win \| both, Monday) | n=71, exp=46.56 | n=5, exp=-41.99 (**INSUFFICIENT_SAMPLE**) |
| P(win \| weekday=Thursday) | n=264, exp=5.42 | n=30, exp=67.16 |
| P(win \| both, Thursday) | n=57, exp=-7.78 | n=6, exp=228.46 (**INSUFFICIENT_SAMPLE**) |

Monday interaction looks compelling IS (46.56, above both single factors -- real
compounding in-sample) but the OOS cell is n=5, nowhere near confirmable, and the
sign even flips. Thursday interaction is negative IS (worse than either single
factor) with an OOS cell of n=6 showing a wild positive number -- pure noise.
**No validated interaction effect for either combination.**

---

## Summary: three buckets

### (a) VALIDATED -- holds in IS and OOS, >=30 trades both

| Strategy | Finding | IS (n, exp) | OOS (n, exp) |
|---|---|---|---|
| dynamic_rr_btc15m | Sydney,Tokyo session overlap is a real, consistent edge | 283, 22.76 | 77, 32.39 |
| dynamic_rr_btc15m | Sunday is a real, consistent AVOID | 180, -5.23 | 53, -15.08 |
| dynamic_rr_btc15m | Thursday is a real, consistent AVOID | 177, -9.59 | 45, -12.80 |
| dynamic_rr_btc15m | month_start_flag=True is a real, consistent AVOID | 112, -4.60 | 35, -7.73 |
| dynamic_rr_btc15m | December/June/March are consistent AVOID months (low-confidence: 2-3 calendar instances) | 90/144/85 | 62/37/34 |
| smart_money_concepts_luxalgo | London,NewYork session overlap is a real, consistent edge | 447, 11.70 | 43, 23.52 |
| smart_money_concepts_luxalgo | London (alone) is a real, consistent AVOID | 297, -9.69 | 33, -14.88 |
| smart_money_concepts_luxalgo | Friday is a real, consistent AVOID | 301, -5.47 | 31, -26.35 |
| smart_money_concepts_luxalgo | Sunday is a real, consistent AVOID | 346, -3.83 | 41, -34.87 |
| smart_money_concepts_luxalgo | December is a consistent AVOID month (low-confidence: 2-3 calendar instances) | 160, -15.54 | 33, -45.19 |

No pairwise interaction reached VALIDATED for either strategy -- every interaction
cell's OOS sample was under 30 (typically 5-9 trades).

### (b) SUGGESTIVE but under-sampled

| Strategy | Finding | Why not validated |
|---|---|---|
| dynamic_rr_btc15m | Tuesday positive both sides | 4.3x magnitude swing IS->OOS, unstable |
| dynamic_rr_btc15m | Tokyo / Tokyo+London sessions | OOS insufficient (n=21, n=14) |
| dynamic_rr_btc15m | October month (IS exp 83.37) | OOS insufficient (n=29) and the little OOS available is flat, not confirmatory |
| smart_money_concepts_luxalgo | Monday positive both sides | 5.6x magnitude swing, unstable |
| smart_money_concepts_luxalgo | Thursday positive both sides | OOS n exactly at the 30 floor, 12x magnitude swing |
| smart_money_concepts_luxalgo | month_start_flag=True (IS exp 11.83) | OOS insufficient (n=24) |
| smart_money_concepts_luxalgo | Sydney session (IS exp 24.48) | OOS insufficient (n=19) AND the few OOS trades are strongly negative -- treat as a warning, not a lead |

### (c) NOISE -- looked good in one cut, failed the other split or the sample rule

| Strategy | Finding | Failure mode |
|---|---|---|
| dynamic_rr_btc15m | London, London+NewYork, Friday, Wednesday, Monday, April, May, November, month_end_flag | Sign flip between IS/OOS, or one side indistinguishable from baseline |
| dynamic_rr_btc15m | January month (OOS exp +194.28) | Sign flip AND implausible magnitude -- outlier-driven, not a pattern |
| smart_money_concepts_luxalgo | Sydney,Tokyo session, NewYork alone, Tuesday, Wednesday, month_end_flag | Sign flip between IS/OOS, or one side indistinguishable from baseline |
| smart_money_concepts_luxalgo | January month (OOS exp +151.69) | Sign flip AND implausible magnitude -- outlier-driven |
| smart_money_concepts_luxalgo | **event_day_flag=True** | The single most important NOISE call in this report -- 75-trade IS sample at 11.6x baseline expectancy, completely reversed by the (thin but directionally clear) OOS evidence. Included here specifically as the example of what over-slicing looks like when it's convincing. |

---

## Verdict per strategy (plain English)

**dynamic_rr_btc15m: fragile conditional structure, one real edge.** The
Sydney/Tokyo overnight-session overlap (00:00-06:00 UTC) is the one genuinely
validated conditional edge -- consistent sign, consistent order of magnitude,
comfortably over the sample floor in both splits. Everything else that looked
promising either flipped sign OOS, depended on 2-3 calendar instances of a
month, or collapsed once interaction sample sizes got small. The blanket
strategy itself is only marginally profitable (baseline expectancy ~$5/trade);
the Sydney/Tokyo slice is where essentially all of its real edge lives. Trading
this strategy blind to session would be leaving the one confirmed signal on the
table diluted by a lot of noise.

**smart_money_concepts_luxalgo: fragile conditional structure, one real edge,
with an extra fidelity caveat.** The London/NewYork session overlap
(13:00-16:00 UTC) is the validated edge, and it's a coherent one -- London
alone is bad, the overlap with New York is good, which is at least a sensible
market-structure story (liquidity/momentum handoff) rather than a pure
coincidence. But every number here rides on the Phase 4 fractal-pivot
approximation, so the *exact* trade count and timing -- and therefore how
sharply this edge presents -- is not guaranteed to survive a faithful
reproduction of the original 848-line algorithm. The event-day finding for this
strategy is the report's clearest cautionary tale: a 75-trade, 11x-baseline IS
result that a mere 6 OOS trades flatly contradict. Anyone tempted to report
"SMC trades great around major events" should be shown this row first.

**Both strategies:** no pairwise interaction survived contact with OOS data.
Every promising single-factor slice, when intersected with a second factor,
produced an OOS cell of 5-9 trades -- nowhere near the 30-trade floor. This
report finds no validated interaction effects for either strategy.
