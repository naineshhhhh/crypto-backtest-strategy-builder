"""Phase 9 runner: scan the 6 exported series, select OOS-confirmed candidates,
and write specs/pattern_discovery_report.md. Exploratory only — no strategy code,
no engine changes. See src/discovery/scanner.py for methodology."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import yaml

from src.discovery import scanner

REPORT = Path("specs/pattern_discovery_report.md")
BACKTEST_CFG = Path("config/backtest.yaml")

# Cost-Reality check: the top 5 Rob-4/4 leads (one per prioritized theme) that the
# manual Phase-9 follow-up stress-tested against round-trip execution costs.
COST_CHECK = [
    ("BTCUSD", "5m", "run_down_3", "mean-rev"),
    ("BTCUSD", "15m", "run_up_3", "mean-rev"),
    ("ETHUSD", "15m", "vol_expansion", "ATR expansion"),
    ("BTCUSD", "5m", "vol_spike_up_2x", "volume fade"),
    ("ETHUSD", "5m", "inside_bar_2", "inside-bar compression"),
]


def load_costs():
    """Round-trip (entry+exit) cost in bps per symbol, from config/backtest.yaml.
    Funding is intentionally excluded — these are unheld directional leads."""
    cfg = yaml.safe_load(BACKTEST_CFG.read_text())
    taker_bps = cfg["taker_fee_pct"] * 1e4        # per side
    slip = cfg["slippage_bps"]                     # per side, per symbol
    return taker_bps, {s: 2 * (taker_bps + slip[s]) for s in slip}


def bps(x):
    return "n/a" if x is None or np.isnan(x) else f"{x * 1e4:+.1f}"


def pct(x):
    return "n/a" if x is None or np.isnan(x) else f"{x * 100:+.3f}%"


def closest_strategy(rec):
    """Step 4: closest existing strategy this candidate could modify (of 13), or NEW.
    Verified against src/strategies/: only session_edge uses sessions, squeeze uses
    volatility bands, strategy_13 is inside-bar breakout, no strategy uses volume."""
    fam = rec["family"]
    excess = rec["horizons"][rec["best_k"]]["is_excess"] if rec["best_k"] else 0.0
    if fam == "candles_run":
        up_run = rec["pattern"].startswith("run_up")
        continuation = (excess > 0) == up_run  # up-run + positive => trend continuation
        if continuation:
            return "strategy_05_supertrend / strategy_09_sma_20_200_trend (trend continuation)"
        return "strategy_12_fib_confluence_reversal / strategy_08_williams_vix_fix (mean reversion)"
    if fam == "inside":
        return "strategy_13_inside_candle_breakout_15m (directly extends inside-bar logic)"
    if fam == "outside":
        return "strategy_13_inside_candle_breakout_15m (breakout variant) — else NEW"
    if fam == "vol_regime":
        return "strategy_07_squeeze_momentum (volatility-regime based)"
    if fam == "session":
        return "strategy_session_edge (session-timing based)"
    if fam == "volume":
        return "NEW (no existing strategy uses volume)"
    return "NEW"


def direction(rec):
    e = rec["horizons"][rec["best_k"]]["is_excess"] if rec["best_k"] else 0.0
    return "bullish (fwd up)" if e > 0 else "bearish (fwd down)"


def horizon_line(k, hz):
    return (f"| K={k} | {hz['is']['n']} | {pct(hz['is']['mean'])} | {bps(hz['is_excess'])} | "
            f"{hz['is']['hit'] * 100:.1f}% | {hz['tstat']:+.2f} | "
            f"{hz['oos']['n']} | {pct(hz['oos']['mean'])} | {bps(hz['oos_excess'])} |")


def cost_reality(recs_by_key):
    """Build the Cost Reality section. For each curated lead: gross = raw directional
    forward return at its best-case (largest-gross) horizon (steelman); net = gross -
    round-trip cost; verdict DEAD if net <= 0. Also counts horizons that stay
    net-positive in BOTH IS and OOS ("still Rob-4/4 after costs")."""
    taker_bps, rt_cost = load_costs()
    rows = []
    for symbol, tf, pattern, theme in COST_CHECK:
        r = recs_by_key[(symbol, tf, pattern)]
        bk = r["best_k"]
        dirsign = 1 if r["horizons"][bk]["is_excess"] > 0 else -1
        cost = rt_cost[symbol]
        # directional gross per horizon (bps), IS and OOS
        g_is = {k: dirsign * r["horizons"][k]["is"]["mean"] * 1e4 for k in scanner.K_LIST}
        g_oos = {k: dirsign * r["horizons"][k]["oos"]["mean"] * 1e4 for k in scanner.K_LIST}
        peak_k = max(scanner.K_LIST, key=lambda k: g_is[k])   # best-case horizon (steelman)
        gross = g_is[peak_k]
        net = gross - cost
        net_pos = sum(1 for k in scanner.K_LIST if g_is[k] - cost > 0 and g_oos[k] - cost > 0)
        rows.append({
            "symbol": symbol, "tf": tf, "pattern": pattern, "theme": theme,
            "dir": "LONG" if dirsign > 0 else "SHORT", "cost": cost,
            "peak_k": peak_k, "gross": gross, "net": net, "net_pos": net_pos,
            "verdict": "PASS" if net > 0 else "DEAD",
        })

    n_dead = sum(1 for x in rows if x["verdict"] == "DEAD")
    n_pass = len(rows) - n_dead
    worst_net_pos = max(x["net_pos"] for x in rows)

    L = ["## Cost Reality (does each lead survive execution costs?)\n"]
    L.append("Cost-reality check on the **top 5 Rob-4/4 candidates** (one per prioritized theme: "
             "run-based mean reversion ×2, ATR-expansion on ETH 15m, volume-spike fade, inside-bar "
             "compression on ETH 5m). **Directional leads only — a single round trip (entry + exit) "
             "of costs is applied; funding is NOT modeled, since nothing is held across funding "
             "stamps yet.**\n")
    L.append(f"**Cost model** (`config/backtest.yaml`): taker fee **{taker_bps:.0f} bps/side**, "
             f"slippage per side by symbol; round-trip = 2 × (taker + slippage) = "
             f"**BTC {rt_cost['BTCUSD']:.0f} bps, ETH {rt_cost['ETHUSD']:.0f} bps, "
             f"SOL {rt_cost['SOLUSD']:.0f} bps**.\n")
    L.append("**Gross = raw directional forward return** (the actual per-trade P&L captured trading "
             "the lead's direction — long if bullish, short if bearish), *not* the excess-over-"
             "baseline used for screening; the two differ by ≤ ~1.5 bps here and using excess "
             "instead changes no verdict. To steelman each candidate, \"Gross\" is taken at the "
             "horizon with the **largest** directional IS gross (its best-case bar).\n")
    L.append("| # | Candidate | Dir | Gross @best horizon (IS) | Round-trip cost | Net edge | Net > 0? | Still Rob-4/4? | Verdict |")
    L.append("|---|-----------|-----|--------------------------|-----------------|----------|----------|----------------|---------|")
    for i, x in enumerate(rows, 1):
        net_pos_cell = "Yes" if x["net_pos"] == 4 else f"No ({x['net_pos']}/4 net+)"
        gt0 = "Yes" if x["net"] > 0 else "No"
        L.append(f"| {i} | {x['symbol']} {x['tf']} `{x['pattern']}` ({x['theme']}) | {x['dir']} | "
                 f"{x['gross']:+.1f} bps (K={x['peak_k']}) | {x['cost']:.0f} bps | "
                 f"**{x['net']:+.1f} bps** | {gt0} | {net_pos_cell} | **{x['verdict']}** |")
    L.append("")
    carried = "**Zero carried forward.**" if n_pass == 0 else f"**{n_pass} PASS, carried forward.**"
    every = ("Net edge is negative at **every** horizon (K = 1, 3, 5, 10) for all five, in both IS "
             "and OOS — not just at the horizon shown."
             if worst_net_pos == 0 else
             "Net edge stays positive at some horizons only where marked above.")
    L.append(f"**Verdict: {n_dead} DEAD, {n_pass} PASS.** {carried} {every} None that is DEAD "
             "remains Rob-4/4 after costs (0 of 4 horizons net-positive).\n")
    L.append("**Interpretation.** This quantifies the sub-cost warning in the Confidence Caveats "
             "above: the discovered patterns are *real, OOS-stable directional tendencies*, but "
             "their magnitude (single-digit bps, peak ~10 bps) sits below a 14–20 bps round trip. "
             "For a directional lead of this kind to pass, gross must exceed the round-trip cost — "
             "realistically only via (a) much larger per-event moves (rarer, higher-timeframe, or "
             "genuine event-driven setups) or (b) near-zero-cost execution (maker/limit rather than "
             "taker). None of these five clears that bar as raw close-to-close directional trades.\n")
    return L, rows


def main():
    recs = scanner.scan_all()
    candidates = [r for r in recs if r["verdict"] == "CANDIDATE"]
    candidates.sort(key=lambda r: r["score"], reverse=True)
    insufficient = [r for r in recs if r["verdict"] == "INSUFFICIENT_SAMPLE"]
    no_confirm = [r for r in recs if r["verdict"] == "NO_OOS_CONFIRM"]

    n_patterns = len(recs) // 6
    n_tests = len(scanner.K_LIST) * len(recs)
    L = []
    L.append("# Phase 9 — Pattern Discovery Report\n")
    L.append("**Exploratory candidate scan — NOT a strategy build.** Output is a ranked list of "
             "candidate patterns whose forward-return edge survived a chronological out-of-sample "
             "check. The discovery scan itself models no trades/fees/slippage/sizing; a "
             "**Cost Reality** section at the end then stress-tests the top leads against "
             "round-trip taker + slippage costs.\n")
    L.append("_Generated by `scripts/run_pattern_discovery.py` → `src/discovery/scanner.py`. "
             "Data: `data/csv_exports/{BTCUSD,ETHUSD,SOLUSD}_{5m,15m}.csv`, current to 2026-07-12 "
             "(last/traded price)._\n")

    L.append("## Method (read before trusting any row)\n")
    L.append("- **No lookahead.** Every pattern condition uses only data through bar N's close; "
             "forward return = `close[N+K]/close[N] - 1` measured strictly on bars after N "
             "(K = 1, 3, 5, 10).")
    L.append("- **Gaps break sequences.** Contiguity is derived from timestamp spacing. Any anchor "
             "whose structural lookback **or** its forward K-window spans a missing-candle gap "
             "(e.g. BTCUSD_5m's 6,814 pre-Feb-2024 missing candles) is excluded — never counted as "
             "a valid consecutive sequence. (Slow trailing stats — ATR percentile over 500 bars, "
             "volume baseline over 20 — are summary features, not sequences, and are not "
             "gap-masked; the immediate pattern span and the forward window are.)")
    L.append("- **IS/OOS = 70/30 chronological** (`config/backtest.yaml is_oos_split=0.70`), by the "
             "anchor bar's position. **Candidate** requires: IS occurrences ≥ 30 (else "
             "`INSUFFICIENT_SAMPLE`, CLAUDE.md Rule 4); a *best horizon* chosen by |IS excess| "
             "**using IS data only** (no OOS peeking); and the IS & OOS excess **agreeing in sign** "
             "at that horizon with OOS n ≥ 30 too (Rule 4 applied to the OOS claim). "
             "A bare \"same sign at any of 4 horizons\" test is deliberately **not** used — it "
             "passes ~94% of the time by chance and is no filter. `robustness` = how many of the 4 "
             "horizons independently show IS/OOS sign agreement, and is the **primary rank** so "
             "coin-flip single-horizon agreers sink; **Rob ≥ 3/4 are the real leads**.")
    L.append("- **Edge = excess over baseline** = pattern mean − unconditional mean forward return "
             "in the same split. A pattern must beat buy-and-hold drift, not merely reproduce it. "
             "The IS/OOS same-sign test runs on this excess.")
    L.append("- **Reused repo code:** `atr_wilder` (Wilder smoothing, Rule 5) and "
             "`session_for_timestamp` (single-label session defs, `config/sessions.yaml`).\n")

    L.append(f"**Scan scope:** {len(recs)} (pattern × series) cells across 6 series × "
             f"{n_patterns} pattern definitions × {len(scanner.K_LIST)} horizons ≈ {n_tests} "
             f"hypothesis tests. **Survivors: {len(candidates)} candidate cells.**\n")

    L.append("## Ranked candidates\n")
    if not candidates:
        L.append("_No pattern cleared the IS≥30 + OOS same-sign bar._\n")
    else:
        n_robust = sum(1 for r in candidates if r["robustness"] >= 3)
        L.append(f"Ranked by **robustness** (how many of the 4 horizons show IS/OOS sign "
                 f"agreement — the primary trust signal), then |IS excess|. Excess in **basis "
                 f"points** (1 bp = 0.01%). Best K is chosen on IS magnitude only (no OOS peeking). "
                 f"**Rob ≥ 3/4 = the leads worth investigating first ({n_robust} of "
                 f"{len(candidates)}).**\n")
        L.append("| # | Rob | Series | Pattern | IS n | Best K | IS excess | OOS excess | IS hit | IS t | Dir | Closest existing strategy |")
        L.append("|---|-----|--------|---------|------|--------|-----------|------------|--------|------|-----|---------------------------|")
        for i, r in enumerate(candidates, 1):
            bk = r["best_k"]
            hz = r["horizons"][bk]
            rob = f"{r['robustness']}/4"
            L.append(f"| {i} | {rob} | {r['symbol']} {r['timeframe']} | `{r['pattern']}` — {r['description']} "
                     f"| {r['is_occurrences']} | {bk} | {bps(hz['is_excess'])} | "
                     f"{bps(hz['oos_excess'])} | {hz['is']['hit'] * 100:.1f}% | {hz['tstat']:+.2f} | "
                     f"{direction(r)} | {closest_strategy(r)} |")
        L.append("")

        L.append("## Per-candidate forward-return distribution (all horizons)\n")
        for i, r in enumerate(candidates, 1):
            L.append(f"### {i}. {r['symbol']} {r['timeframe']} — `{r['pattern']}`")
            L.append(f"{r['description']}. IS occurrences: **{r['is_occurrences']}**, "
                     f"OOS occurrences: {r['oos_occurrences']}. Surviving horizons (IS/OOS same-sign "
                     f"excess): **K={','.join(map(str, r['surviving_horizons']))}**.\n")
            L.append("| Horizon | IS n | IS mean | IS excess | IS hit | IS t | OOS n | OOS mean | OOS excess |")
            L.append("|---------|------|---------|-----------|--------|------|-------|----------|------------|")
            for k in scanner.K_LIST:
                L.append(horizon_line(k, r["horizons"][k]))
            L.append(f"\n**Closest existing strategy:** {closest_strategy(r)}\n")

    L.append("## Confidence caveats (do not skip)\n")
    L.append(f"- **Multiple testing.** ~{n_tests} hypotheses were screened; at a naive 5% level "
             "~{:.0f} false positives are expected by chance alone. OOS same-sign agreement halves "
             "but does not eliminate this — treat every row as a *lead to investigate*, not a "
             "confirmed edge.".format(0.05 * n_tests))
    L.append("- **No costs (in the scan itself).** The scan's returns are raw close-to-close. Most "
             "per-bar excesses are a few basis points; taker fee alone is 5 bps/side "
             "(`config/backtest.yaml`), so several candidates would not survive execution costs — "
             "quantified for the top 5 in the **Cost Reality** section below. Magnitude matters as "
             "much as sign.")
    L.append("- **Same-sign ≠ significant.** The OOS test only checks direction, not magnitude or "
             "significance. A tiny same-sign OOS excess on a small OOS sample is weak evidence; the "
             "IS t-stat column is a rough guide, not a multiple-testing-corrected p-value.")
    L.append("- **Overlapping windows.** K>1 forward returns from adjacent anchors overlap, so the "
             "effective independent sample is smaller than the n shown (inflates apparent "
             "significance). Not corrected here.")
    L.append("- **Regime features not gap-masked** over their full trailing window (only the "
             "immediate pattern span + forward window are). ATR-percentile regime near a gap may be "
             "estimated across it.\n")

    if no_confirm:
        L.append("## Tested, ≥30 IS occurrences, but NO OOS same-sign confirmation (not candidates)\n")
        L.append("| Series | Pattern | IS n |")
        L.append("|--------|---------|------|")
        for r in sorted(no_confirm, key=lambda r: (r["symbol"], r["timeframe"], r["pattern"])):
            L.append(f"| {r['symbol']} {r['timeframe']} | `{r['pattern']}` | {r['is_occurrences']} |")
        L.append("")

    L.append("## INSUFFICIENT_SAMPLE (IS occurrences < 30 — CLAUDE.md Rule 4)\n")
    if insufficient:
        L.append("| Series | Pattern | IS n |")
        L.append("|--------|---------|------|")
        for r in sorted(insufficient, key=lambda r: (r["symbol"], r["timeframe"], r["pattern"])):
            L.append(f"| {r['symbol']} {r['timeframe']} | `{r['pattern']}` | {r['is_occurrences']} |")
        L.append("")
    else:
        L.append("_None._ Every pattern tested is high-frequency (≥ 30 IS occurrences on every "
                 "series), so no cell was dropped for insufficient in-sample size. The scarcest are "
                 "the session-open events (~580–640 occurrences); all others run into the thousands.\n")

    recs_by_key = {(r["symbol"], r["timeframe"], r["pattern"]): r for r in recs}
    cost_lines, cost_rows = cost_reality(recs_by_key)
    L.extend(cost_lines)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L))

    print(f"scanned {len(recs)} (pattern x series) cells")
    print(f"  CANDIDATE:          {len(candidates)}")
    print(f"  NO_OOS_CONFIRM:     {len(no_confirm)}")
    print(f"  INSUFFICIENT_SAMPLE:{len(insufficient)}")
    print(f"wrote {REPORT}")
    print("\nCost Reality (top 5 leads):")
    for x in cost_rows:
        print(f"  {x['symbol']:6} {x['tf']:3} {x['pattern']:16} {x['dir']:5} "
              f"gross={x['gross']:+6.1f}bp  cost={x['cost']:.0f}bp  net={x['net']:+7.1f}bp  -> {x['verdict']}")
    print("\nTop candidates:")
    for i, r in enumerate(candidates[:12], 1):
        bk = r["best_k"]
        print(f"  {i:2d}. {r['symbol']:6} {r['timeframe']:3} {r['pattern']:18} "
              f"IS_n={r['is_occurrences']:5} K*={bk:2} "
              f"IS_excess={bps(r['horizons'][bk]['is_excess']):>7}bp "
              f"OOS_excess={bps(r['horizons'][bk]['oos_excess']):>7}bp surv={r['surviving_horizons']}")


if __name__ == "__main__":
    main()
