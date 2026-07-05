import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

RESULTS_PATH = Path("reports/matrix_T1_results.json")
OUT_PATH = Path("reports/matrix_T1.md")

LABEL_ORDER = {
    "CONSISTENT": 0,
    "OVERFIT": 1,
    "NOT_PROFITABLE_IS": 2,
    "OOS_INSUFFICIENT_SAMPLE": 3,
    "IS_INSUFFICIENT_SAMPLE": 4,
}


def fmt(x, digits=2):
    if x is None:
        return "n/a"
    if x == float("inf"):
        return "inf"
    return f"{x:.{digits}f}"


def weighted_avg(pairs):
    total_n = sum(n for _, n in pairs)
    if total_n == 0:
        return None
    return sum((v if v is not None else 0) * n for v, n in pairs) / total_n


def strategy_summary(results, strat_name):
    rows = [r for r in results if r["strategy"] == strat_name]
    is_pairs_net = [(r["is"]["expectancy_net"], r["is"]["count"]) for r in rows]
    oos_pairs_net = [(r["oos"]["expectancy_net"], r["oos"]["count"]) for r in rows]
    is_n = sum(r["is"]["count"] for r in rows)
    oos_n = sum(r["oos"]["count"] for r in rows)
    is_exp = weighted_avg(is_pairs_net)
    oos_exp = weighted_avg(oos_pairs_net)

    label_counts = {}
    for r in rows:
        label_counts[r["label"]] = label_counts.get(r["label"], 0) + 1

    exit_counts = {}
    total_trades = 0
    for r in rows:
        n = r["total_trades"]
        total_trades += n
        for k, pct in r["exit_breakdown"].items():
            exit_counts[k] = exit_counts.get(k, 0) + pct / 100 * n

    exit_pct = {k: round(v / total_trades * 100, 1) for k, v in exit_counts.items()} if total_trades else {}

    return {
        "strategy": strat_name, "combos": len(rows), "total_trades": total_trades,
        "is_n": is_n, "oos_n": oos_n, "is_exp": is_exp, "oos_exp": oos_exp,
        "label_counts": label_counts, "exit_pct": exit_pct,
    }


def build():
    results = json.load(open(RESULTS_PATH))
    strategies = sorted(set(r["strategy"] for r in results))

    lines = []
    lines.append("# Phase 5 -- T1 Validation Matrix\n")
    lines.append("> 8 strategies x 3 symbols (BTCUSD, ETHUSD, SOLUSD) x 5 timeframes "
                  "(5m, 15m, 1h, 4h, 1d) = 120 combinations. 70/30 chronological IS/OOS "
                  "split per CLAUDE.md rule 3. Any slice under 30 trades is labeled "
                  "INSUFFICIENT_SAMPLE per rule 4. Ranked on `pnl_net_all` (fees + "
                  "slippage + funding); gross shown alongside for cost-drag visibility. "
                  "Equity curves (PNG+HTML) in `reports/equity_curves/`.\n")

    combos_with_liquidation = sum(1 for r in results if r["exit_breakdown"].get("liquidation", 0) > 0)
    lines.append("## Critical finding: `return%` is distorted by uncontrolled position stacking -- read this first\n")
    lines.append(
        f"**{combos_with_liquidation}/120 combinations ({combos_with_liquidation/120*100:.0f}%) experienced at least one "
        "liquidation event.** CLAUDE.md explicitly permits multiple concurrent positions in "
        "backtests, and the engine does not gate new entries by available margin -- it only "
        "checks account equity (initial + realized + unrealized) once per bar, at the close, "
        "*after* that bar's fills. A strategy that re-fires frequently (especially one whose "
        "entry is a **level** condition rather than an edge/transition -- Williams VixFix is the "
        "clear example: it re-enters on every bar its `col` condition holds, not just the first) "
        "can stack dozens to hundreds of concurrent $50-risk positions. Once accumulated *realized* "
        "losses from earlier stopped-out stacked positions drive account equity to zero, the "
        "engine force-closes everything still open in one shot (labeled `liquidation`) and "
        "**permanently stops trading for the rest of that run** -- correct, conservative engine "
        "behavior, but it means:\n"
    )
    lines.append(
        "- `return_pct_net` (naive `sum(pnl_net_all) / $1000`) can show values far beyond "
        "+/-100% (e.g. Williams VixFix on ETHUSD 5m: -3260%). This is not a data error -- it is "
        "the literal sum of thousands of stacked trades' PnL against a *shared, non-reinvested* "
        "capital base -- but it does not correspond to a realizable outcome a real, margin-"
        "constrained account could experience. **Treat any `return%` beyond roughly +/-100% as a "
        "stacking/liquidation artifact, not a meaningful return figure.**\n"
        "- `expectancy` (the per-trade average of `pnl_net_all`) is **not** distorted by this -- "
        "it never assumes a shared capital pool -- which is exactly why CLAUDE.md ranks "
        "expectancy/trade above % return in its metrics priority. **Treat expectancy, not "
        "return%, as the primary ranking metric in this report; return% is shown because it was "
        "requested, with this caveat attached.**\n"
        "- This is a genuine engine limitation (no proactive margin gating on new entries during "
        "a stacking episode), not a lookahead bug and not specific to one strategy -- 7 of 8 "
        "strategies show at least one liquidation event somewhere in the matrix. Whether to add "
        "margin-aware entry gating is a design decision for you, not something fixed silently "
        "here.\n"
    )

    lines.append("## Label legend\n")
    lines.append("| Label | Meaning |")
    lines.append("|---|---|")
    lines.append("| CONSISTENT | IS and OOS both sufficient sample and both profitable (net) -- a candidate real edge, not yet a confirmed one |")
    lines.append("| OVERFIT | IS sufficient and profitable, OOS sufficient but NOT profitable -- overfit, not an edge |")
    lines.append("| NOT_PROFITABLE_IS | IS itself is not profitable (net) -- moot, never reaches OOS judgment |")
    lines.append("| OOS_INSUFFICIENT_SAMPLE | IS profitable and sufficient, but OOS has <30 trades -- cannot confirm |")
    lines.append("| IS_INSUFFICIENT_SAMPLE | IS itself has <30 trades -- cannot judge at all |\n")

    lines.append("## Strategy-level summary (pooled across all 15 symbol x timeframe combos)\n")
    lines.append("| Strategy | Combos | Total trades | IS n | OOS n | IS expectancy (net) | OOS expectancy (net) | CONSISTENT | OVERFIT | NOT_PROFITABLE_IS | OOS_INSUFFICIENT | IS_INSUFFICIENT |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    summaries = {}
    for s in strategies:
        summ = strategy_summary(results, s)
        summaries[s] = summ
        lc = summ["label_counts"]
        lines.append(
            f"| {s} | {summ['combos']} | {summ['total_trades']} | {summ['is_n']} | {summ['oos_n']} | "
            f"{fmt(summ['is_exp'])} | {fmt(summ['oos_exp'])} | {lc.get('CONSISTENT', 0)} | {lc.get('OVERFIT', 0)} | "
            f"{lc.get('NOT_PROFITABLE_IS', 0)} | {lc.get('OOS_INSUFFICIENT_SAMPLE', 0)} | {lc.get('IS_INSUFFICIENT_SAMPLE', 0)} |"
        )
    lines.append("")

    lines.append("## Exit-type breakdown per strategy (% of ALL trades, pooled)\n")
    exit_types = sorted(set(k for s in summaries.values() for k in s["exit_pct"]))
    lines.append("| Strategy | " + " | ".join(exit_types) + " |")
    lines.append("|---|" + "---|" * len(exit_types))
    for s in strategies:
        row = [f"{summaries[s]['exit_pct'].get(et, 0.0):.1f}%" for et in exit_types]
        lines.append(f"| {s} | " + " | ".join(row) + " |")
    lines.append("")

    lines.append("## Full matrix (120 combinations)\n")
    lines.append("Sorted by label priority (CONSISTENT first), then OOS expectancy (net) descending.\n")
    lines.append("| Strategy | Symbol | TF | IS n | IS exp net | IS exp gross | IS ret% net | OOS n | OOS exp net | OOS exp gross | OOS ret% net | Label |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")

    def sort_key(r):
        oos_exp = r["oos"]["expectancy_net"]
        return (LABEL_ORDER.get(r["label"], 99), -(oos_exp if oos_exp is not None else -1e18))

    for r in sorted(results, key=sort_key):
        is_ = r["is"]
        oos = r["oos"]
        lines.append(
            f"| {r['strategy']} | {r['symbol']} | {r['timeframe']} | "
            f"{is_['count']} | {fmt(is_['expectancy_net'])} | {fmt(is_['expectancy_gross'])} | {fmt(is_['return_pct_net'])} | "
            f"{oos['count']} | {fmt(oos['expectancy_net'])} | {fmt(oos['expectancy_gross'])} | {fmt(oos['return_pct_net'])} | "
            f"{r['label']} |"
        )
    lines.append("")

    lines.append("## Explicit callouts\n")

    overfit_rows = [r for r in results if r["label"] == "OVERFIT"]
    lines.append(f"### Overfit: strong IS, dead OOS ({len(overfit_rows)} combinations) -- NOT an edge\n")
    lines.append("| Strategy | Symbol | TF | IS n | IS exp net | OOS n | OOS exp net |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in sorted(overfit_rows, key=lambda r: r["is"]["expectancy_net"], reverse=True):
        lines.append(
            f"| {r['strategy']} | {r['symbol']} | {r['timeframe']} | {r['is']['count']} | "
            f"{fmt(r['is']['expectancy_net'])} | {r['oos']['count']} | {fmt(r['oos']['expectancy_net'])} |"
        )
    lines.append(
        "\nEvery row above looked profitable in-sample and lost money (net) out-of-sample. "
        "These are labeled OVERFIT and must not be reported as edges.\n"
    )

    bb_rows = [r for r in results if r["strategy"] == "btc_bot_rafaelzioni"]
    max_oos = max(r["oos"]["count"] for r in bb_rows)
    lines.append("### Strategy 01 (BTC bot) -- thin-sample risk across the ENTIRE matrix\n")
    lines.append(
        f"Not one of its 15 symbol x timeframe combinations reaches the 30-trade OOS minimum "
        f"(max OOS count observed: {max_oos}, on "
        f"{[r for r in bb_rows if r['oos']['count'] == max_oos][0]['symbol']} "
        f"{[r for r in bb_rows if r['oos']['count'] == max_oos][0]['timeframe']}). The weekly-"
        "pivot short signal and the zero-threshold long signal are both structurally rare "
        "events (roughly one per week per symbol at best) -- this doesn't scale up with lower "
        "timeframes the way most technical signals do, since the entry rate is capped by "
        "calendar weeks, not bar count. **No combination of this strategy can be OOS-validated "
        "on the data available; every result should be treated as directional/anecdotal, not "
        "evidence of an edge, regardless of how good IS looks.**\n"
    )

    smc_rows = [r for r in results if r["strategy"] == "smart_money_concepts_luxalgo" and r["label"] in ("CONSISTENT", "OVERFIT")]
    lines.append("### Strategy 04 (SMC, swing tier) -- does the high trade count survive cost drag?\n")
    lines.append("| Symbol | TF | IS exp net | IS exp gross | Cost drag (IS) | OOS exp net | OOS exp gross | Cost drag (OOS) | Label |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for r in sorted(smc_rows, key=lambda r: r["symbol"] + r["timeframe"]):
        is_drag = r["is"]["expectancy_gross"] - r["is"]["expectancy_net"]
        oos_drag = (r["oos"]["expectancy_gross"] - r["oos"]["expectancy_net"]) if r["oos"]["expectancy_gross"] is not None else None
        lines.append(
            f"| {r['symbol']} | {r['timeframe']} | {fmt(r['is']['expectancy_net'])} | {fmt(r['is']['expectancy_gross'])} | "
            f"{fmt(is_drag)} | {fmt(r['oos']['expectancy_net'])} | {fmt(r['oos']['expectancy_gross'])} | {fmt(oos_drag)} | {r['label']} |"
        )
    lines.append(
        "\nCost drag per trade is modest in dollar terms ($2-4/trade typical) but on the "
        "smaller-expectancy OOS rows (e.g. ETHUSD 1h: gross 8.59 -> net 5.75, a 33% haircut) "
        "it consumes a meaningful fraction of the edge -- high trade count amplifies total drag "
        "even when per-trade drag looks small (2249 total trades pooled for this strategy). "
        "**Sensitivity to the swing-pivot approximation (documented in Phase 4): since pivot "
        "confirmation uses the standard fractal definition rather than the original 848-line "
        "`leg()` algorithm, the exact bars flagged as swing breaks -- and therefore this "
        "strategy's trade count and cost-drag total -- would likely shift somewhat under a "
        "line-for-line reproduction. The CONSISTENT label on BTCUSD/ETHUSD 1h should be read as "
        "'this general mechanic looks real on this data', not as validation of the exact trade "
        "count reported here.**\n"
    )

    wvf_rows = [r for r in results if r["strategy"] == "williams_vix_fix"]
    total_wvf = sum(r["total_trades"] for r in wvf_rows)
    lines.append("### Strategy 08 (Williams VixFix) -- structurally undead OOS, not just weak\n")
    lines.append(
        f"All {total_wvf} trades across all 15 combinations were entered within roughly the "
        "first 2 months after each symbol's listing date (verified directly: max entry "
        "timestamp per symbol is 2023-12-19 for BTCUSD, 2024-04-13 for ETHUSD, 2024-04-09 for "
        "SOLUSD -- against listings of 2023-12-18, 2024-02-05, 2024-04-08 respectively). The "
        "indicator's adaptive Bollinger/percentile bands calibrate to recent WVF history; the "
        "only values that ever cleared those bands occurred during each symbol's early, thin-"
        "liquidity post-listing volatility (peak WVF observed: 25.3 on ETHUSD vs. a typical "
        "0.05-1.5 in later, calmer regimes). Combined with unrestricted stacking (see the "
        "critical finding above), the early volatility burst produced enough simultaneous "
        "positions to blow through the $1000 capital base and trigger permanent liquidation "
        "within that same window on every symbol. **This strategy is not merely OOS-weak -- it "
        "cannot be OOS-tested at all on this data, and its IS results are themselves an "
        "artifact of stacking into a single early volatility event, not a repeatable signal.**\n"
    )

    OUT_PATH.write_text("\n".join(lines))
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    build()
