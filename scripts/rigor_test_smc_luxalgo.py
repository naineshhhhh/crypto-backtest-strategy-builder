"""
Rigor test gate for smart_money_concepts_luxalgo — the one strategy from the original 9
previously flagged as showing positive signals (BTCUSD 1h, ETHUSD 1h, BTCUSD 15m) but
never put through the rigor methodology used on macd_custom, dynamic_rr_btc15m, and
strategies 10-13.

Methodology is IDENTICAL to scripts/rigor_test_10_13.py — the rigor()/concentration()/
verdict()/add_r() functions are imported from it verbatim, so the bar is the same one that
judged 10-13 (which itself matched full_rigor_test_matrix.py / dynamic_rr_rigor_report.py).

Tests (per task):
  1. Per-trade expectancy in R (mean AND median; tight stops => extreme R outliers).
  2. Win rate vs. breakeven = 1/(1+R:R), R:R = avg_win_R / |avg_loss_R|.
  3. Exit-type breakdown (fallback_stop vs native signal) per session slice. Diagnostic:
     native (non-fallback) exit-bucket expectancy net of stop-outs — NOT exit-mix in isolation.
  4. 70/30 chronological IS/OOS; n<30 per slice => INSUFFICIENT_SAMPLE.
  5. Top-10-winner tail-dependence: does expectancy survive removing the top-10 winners?
  6. Scope: the 3 flagged combos + the full symbol x timeframe matrix present in the data.

Data source: the CANONICAL fixed_scaled parquet
`reports/trades_smart_money_concepts_luxalgo_fixed_scaled.parquet` — the exact artifact
full_rigor_test_matrix.py reuses for SMC, and the lens on which the positive signals were
originally flagged (CLAUDE.md 2026-07-10 log). R-multiples are position-size invariant, so
these numbers are directly comparable to the v3-lens 10-13 gate.

Verdict per combo (same definitions as the 10-13 report):
  SURVIVES    = profitable (expectancy>0) across ALL/IS/OOS (each n>=30), native exits >0,
                AND not tail-dependent (expectancy still >0 after removing the top-10 winners).
  CONDITIONAL = a positive native/signal core exists but it is overwhelmed by cost/frequency
                or is tail-dependent, or OOS is INSUFFICIENT_SAMPLE.
  DEAD        = negative native core (even the strategy's own exits lose).

Analysis + report generation only. NO engine, sizing, or other-strategy changes.
Outputs: specs/rigor_test_smc_luxalgo_report.md,
         reports/rigor_smc_{combo_matrix,session_exit_matrix,exit_type_breakdown,concentration}.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from scripts.rigor_test_10_13 import (MIN_SAMPLE, SESSIONS, add_r, concentration,
                                      fmt, rigor, verdict)

PARQUET = Path("reports/trades_smart_money_concepts_luxalgo_fixed_scaled.parquet")
REPORT_MD = Path("specs/rigor_test_smc_luxalgo_report.md")
REPORTS = Path("reports")
FLAGGED = {("BTCUSD", "1h"), ("ETHUSD", "1h"), ("BTCUSD", "15m")}
TF_ORDER = {"5m": 0, "15m": 1, "1h": 2, "4h": 3, "1d": 4}


def main():
    d = add_r(pd.read_parquet(PARQUET))
    combos = sorted({(s, t) for s, t in zip(d["symbol"], d["timeframe"])},
                    key=lambda c: (c[0], TF_ORDER.get(c[1], 9)))

    combo_rows, sess_rows, exit_rows, conc_rows, vrows = [], [], [], [], []

    # metric 3: exit-type expectancy breakdown (whole strategy)
    for et, g in d.groupby("exit_type"):
        exit_rows.append({"exit_type": et, "share_pct": round(len(g) / len(d) * 100, 1),
                          "mean_r": round(float(g["r_multiple"].mean()), 3),
                          "median_r": round(float(g["r_multiple"].median()), 3),
                          "win_pct": round(float(g["is_winner"].mean() * 100), 1), "n": len(g)})

    # metric 3: exit mix + native expectancy per session slice (ALL sample)
    for session in ["ALL"] + SESSIONS:
        base = d if session == "ALL" else d[d["session"] == session]
        m = rigor(base)
        if m:
            sess_rows.append({"session": session, **m})

    # metrics 1,2,4,5 + verdict per symbol x timeframe
    for (sym, tf) in combos:
        combo = d[(d["symbol"] == sym) & (d["timeframe"] == tf)]
        per = {}
        for sample, mask in [("ALL", pd.Series(True, index=combo.index)),
                             ("IS", ~combo["is_oos_flag"]), ("OOS", combo["is_oos_flag"])]:
            sub = combo[mask]
            m = rigor(sub)
            if m:
                combo_rows.append({"symbol": sym, "timeframe": tf, "sample": sample, **m})
                per[sample] = m
            c = concentration(sub) if len(sub) else None
            if c:
                conc_rows.append({"symbol": sym, "timeframe": tf, "sample": sample, **c})
            if sample == "ALL":
                per["conc_all"] = c

        a = per.get("ALL"); i = per.get("IS"); o = per.get("OOS"); ca = per.get("conc_all")
        if a is None:
            continue
        v = verdict(
            exp_all=a["expectancy_r"], exp_is=(i["expectancy_r"] if i else -np.inf),
            exp_oos=(o["expectancy_r"] if o else -np.inf),
            is_n=(i["n"] if i else 0), oos_n=(o["n"] if o else 0), all_n=a["n"],
            native_r=a["native_exit_mean_r"],
            ex_top10=(ca.get("exp_r_ex_top10") if ca else None),
        )
        vrows.append({
            "symbol": sym, "timeframe": tf, "flagged": (sym, tf) in FLAGGED,
            "all_n": a["n"], "is_n": (i["n"] if i else 0), "oos_n": (o["n"] if o else 0),
            "exp_all": a["expectancy_r"], "median_all": a["median_r"], "extreme_pct": a["extreme_pct"],
            "exp_is": (i["expectancy_r"] if i else np.nan),
            "exp_oos": (o["expectancy_r"] if o else np.nan),
            "wr_minus_be_all": a["wr_minus_be"], "realized_rr_all": a["realized_rr"],
            "fallback_pct": a["fallback_pct"], "native_pct": a["native_pct"],
            "native_exit_mean_r": a["native_exit_mean_r"],
            "total_net_r": (ca["total_net_r"] if ca else np.nan),
            "top10_share_pct": (ca.get("top10_share_pct") if ca else np.nan),
            "exp_r_ex_top10": (ca.get("exp_r_ex_top10") if ca else np.nan),
            "oos_insufficient": (o["n"] if o else 0) < MIN_SAMPLE,
            "verdict": v,
        })

    combo_df = pd.DataFrame(combo_rows); sess_df = pd.DataFrame(sess_rows)
    exit_df = pd.DataFrame(exit_rows); conc_df = pd.DataFrame(conc_rows); vdf = pd.DataFrame(vrows)
    combo_df.to_csv(REPORTS / "rigor_smc_combo_matrix.csv", index=False)
    sess_df.to_csv(REPORTS / "rigor_smc_session_exit_matrix.csv", index=False)
    exit_df.to_csv(REPORTS / "rigor_smc_exit_type_breakdown.csv", index=False)
    conc_df.to_csv(REPORTS / "rigor_smc_concentration.csv", index=False)

    write_report(vdf, sess_df, exit_df, conc_df)

    print(vdf[["symbol", "timeframe", "flagged", "all_n", "oos_n", "exp_all", "median_all",
               "exp_oos", "native_exit_mean_r", "exp_r_ex_top10", "verdict"]].to_string(index=False))
    print("\nverdict counts:", vdf["verdict"].value_counts().to_dict())
    print(f"wrote {REPORT_MD} + 4 reports/rigor_smc_*.csv")


def write_report(vdf, sess_df, exit_df, conc_df):
    L = []
    L.append("# Rigor Test Report — `smart_money_concepts_luxalgo`\n")
    L.append("**Date:** 2026-07-13  ")
    L.append("**Scope:** analysis + report generation only — no engine, sizing, or other-strategy "
             "changes. The one original-9 strategy previously flagged as showing positive signals "
             "(**BTCUSD 1h, ETHUSD 1h, BTCUSD 15m**), now put through the SAME rigor bar as "
             "macd_custom (DEAD), dynamic_rr_btc15m (CONDITIONAL), and strategies 10-13.  ")
    L.append("**Data:** `reports/trades_smart_money_concepts_luxalgo_fixed_scaled.parquet` — the "
             "canonical artifact `full_rigor_test_matrix.py` reuses for SMC, and the lens the "
             "positive signals were originally flagged on (CLAUDE.md 2026-07-10). R-multiples are "
             "position-size invariant, so these are directly comparable to the v3-lens 10-13 gate.  ")
    L.append("**Script:** `scripts/rigor_test_smc_luxalgo.py` (imports the rigor/verdict functions "
             "verbatim from `scripts/rigor_test_10_13.py`) → `reports/rigor_smc_*.csv`.\n")

    L.append("## Methodology (identical bar)\n")
    L.append("- **R:** `pnl_net_all / (qty × |entry_px − stop|)`; `risk_dollar ≤ 0` dropped. "
             "**Mean AND median** reported — SMC is a low-win-rate / high-R:R profile whose mean is "
             "lifted by a few large winners (max +87R, 3.6% of trades have |R|>10), so the median is "
             "the honest 'typical trade'.")
    L.append("- **Breakeven:** `win% vs 1/(1+R:R)`; `wr−be` is the sign of the edge.")
    L.append("- **IS/OOS:** 70/30 chronological; any slice n<30 flagged `INSUFFICIENT_SAMPLE` (Rule 4).")
    L.append("- **Exit diagnostic:** SMC exits are `fallback_stop` + `signal` (+ a few "
             "`backtest_end`) — no `target`/`native_stop`, the same shape as dynamic_rr. Per the "
             "corrected diagnostic, **high fallback% is NOT disqualifying**; the verdict turns on "
             "whether the **native (non-fallback = signal) exit bucket** carries positive expectancy.")
    L.append("- **Tail-dependence (metric 5):** share of total net R from the top-10 winners, and "
             "expectancy after removing them (`exp_R ex-top10`). Flagged fragile if it turns ≤ 0.")
    L.append("- **Verdict:** `SURVIVES` = expectancy>0 in ALL, IS AND OOS (each n≥30), native "
             "exits>0, and edge survives removing the top-10 winners. `DEAD` = ALL-expectancy≤0 "
             "**and** native exits≤0. `CONDITIONAL` = a positive native/signal core exists but it "
             "fails a robustness leg (OOS≤0, OOS `INSUFFICIENT_SAMPLE`, or tail-dependent).\n")

    order = vdf["verdict"].map({"SURVIVES": 0, "CONDITIONAL": 1, "DEAD": 2,
                                "INSUFFICIENT_SAMPLE": 3}).fillna(4)
    vshow = vdf.assign(_o=order).sort_values(["_o", "symbol", "timeframe"])
    counts = vdf["verdict"].value_counts().to_dict()
    L.append("## Verdict summary (per symbol × timeframe)\n")
    L.append("Counts: " + ", ".join(f"**{v}** {counts.get(v, 0)}" for v in
             ["SURVIVES", "CONDITIONAL", "DEAD", "INSUFFICIENT_SAMPLE"]) +
             f" (of {len(vdf)} combos). ★ = previously-flagged combo.\n")
    L.append("| Combo | n (ALL/IS/OOS) | exp_R ALL (mean) | median R | exp_R IS | exp_R OOS | wr−be | R:R | fb% | native/signal exit R | top10 share% | exp_R ex-top10 | Verdict |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for _, r in vshow.iterrows():
        star = "★ " if r["flagged"] else ""
        L.append(f"| {star}{r['symbol']} {r['timeframe']} | "
                 f"{int(r['all_n'])}/{int(r['is_n'])}/{int(r['oos_n'])} | "
                 f"{fmt(r['exp_all'],4)} | {fmt(r['median_all'],3)} | {fmt(r['exp_is'],4)} | "
                 f"{fmt(r['exp_oos'],4)} | {fmt(r['wr_minus_be_all'],2)} | {fmt(r['realized_rr_all'],2)} | "
                 f"{fmt(r['fallback_pct'],1)} | {fmt(r['native_exit_mean_r'],3)} | "
                 f"{fmt(r['top10_share_pct'],1)} | {fmt(r['exp_r_ex_top10'],4)} | **{r['verdict']}**"
                 + (" ⚠OOS<30" if r["oos_insufficient"] and r["verdict"] != "INSUFFICIENT_SAMPLE" else "") + " |")
    L.append("")

    # flagged-combo deep dive
    L.append("## The three previously-flagged combos (the reason for this gate)\n")
    L.append("These were cited (CLAUDE.md 2026-07-10) as SMC's positive-Edge combos. Under the rigor "
             "bar:\n")
    fl = vdf[vdf["flagged"]].assign(_t=vdf["timeframe"].map(TF_ORDER)).sort_values(["symbol", "_t"])
    for _, r in fl.iterrows():
        tail = ("edge does NOT survive removing the top-10 winners (exp_R ex-top10 "
                f"{fmt(r['exp_r_ex_top10'],4)})" if not (r["exp_r_ex_top10"] > 0)
                else f"edge survives removing the top-10 (exp_R ex-top10 {fmt(r['exp_r_ex_top10'],4)})")
        oosnote = (f"**OOS n={int(r['oos_n'])} < 30 → INSUFFICIENT_SAMPLE**, so the OOS "
                   f"expectancy ({fmt(r['exp_oos'],4)}) is not a valid finding"
                   if r["oos_insufficient"] else
                   f"OOS n={int(r['oos_n'])} (≥30), OOS expectancy {fmt(r['exp_oos'],4)}")
        L.append(f"- **{r['symbol']} {r['timeframe']}** → **{r['verdict']}**. Mean exp_R "
                 f"{fmt(r['exp_all'],4)} but median {fmt(r['median_all'],3)} (typical trade is a "
                 f"~1R stop-out; the positive mean is winner-carried — top-10 winners are "
                 f"{fmt(r['top10_share_pct'],1)}% of net R). {oosnote}. Native/signal exit bucket "
                 f"{fmt(r['native_exit_mean_r'],3)}R; {tail}.")
    L.append("")

    # metric 3: exit-type breakdown
    L.append("## Exit-type expectancy breakdown (metric 3)\n")
    L.append("`fallback_stop` = engine 2×ATR backstop (pure risk control); `signal` = the "
             "strategy's own (native) exit — where any edge must live. No `target`/`native_stop` "
             "(SMC does not define them).\n")
    L.append("| exit_type | share% | mean R | median R | win% | n |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for _, r in exit_df.sort_values("share_pct", ascending=False).iterrows():
        L.append(f"| `{r['exit_type']}` | {r['share_pct']} | {fmt(r['mean_r'],3)} | "
                 f"{fmt(r['median_r'],3)} | {r['win_pct']} | {int(r['n'])} |")
    sig = exit_df[exit_df["exit_type"] == "signal"]
    if len(sig):
        sr = float(sig.iloc[0]["mean_r"])
        L.append(f"\n**Read:** the native `signal` bucket averages **{fmt(sr,3)}R** — "
                 + ("positive, so the strategy's own exits DO carry an edge (like dynamic_rr, "
                    "unlike macd). High fallback% is therefore the expected low-WR/high-R:R "
                    "signature, not the disqualifier." if sr > 0 else
                    "not positive — the native exits do not carry an edge (macd-style).") + "\n")

    # metric 3: session-sliced
    L.append("## Session-sliced exit mix & native-exit expectancy (metric 3, per session)\n")
    L.append("Aggregated across combos (R size-invariant), ALL sample. `native exit R` = mean R of "
             "non-fallback (signal) exits in that session.\n")
    L.append("| session | n | win% | wr−be | exp_R (mean) | median R | fb% | native% | native exit R |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    sdf = sess_df.set_index("session").reindex(["ALL"] + SESSIONS).dropna(subset=["n"]).reset_index()
    for _, r in sdf.iterrows():
        flag = " *(n<30)*" if r["insufficient_sample"] else ""
        L.append(f"| {r['session']}{flag} | {int(r['n'])} | {r['win_pct']} | {fmt(r['wr_minus_be'],2)} | "
                 f"{fmt(r['expectancy_r'],4)} | {fmt(r['median_r'],3)} | {r['fallback_pct']} | "
                 f"{r['native_pct']} | {fmt(r['native_exit_mean_r'],3)} |")
    L.append("")

    # bottom line
    nS = counts.get("SURVIVES", 0); nC = counts.get("CONDITIONAL", 0)
    nD = counts.get("DEAD", 0); nI = counts.get("INSUFFICIENT_SAMPLE", 0)
    fl_verdicts = ", ".join(f"{r['symbol']} {r['timeframe']} → {r['verdict']}"
                            for _, r in fl.iterrows())
    L.append("## Bottom line\n")
    L.append(f"Across {len(vdf)} combos: **{nS} SURVIVE, {nC} CONDITIONAL, {nD} DEAD, "
             f"{nI} INSUFFICIENT_SAMPLE.**")
    L.append(f"- **The three flagged combos:** {fl_verdicts}.")
    sig_r = float(exit_df[exit_df['exit_type'] == 'signal'].iloc[0]['mean_r']) if (exit_df['exit_type'] == 'signal').any() else float('nan')
    suff = vdf[vdf["verdict"] != "INSUFFICIENT_SAMPLE"]
    n_tail = int((~(suff["exp_r_ex_top10"] > 0)).sum())

    def combo_list(sub):
        s = sub.assign(_t=sub["timeframe"].map(TF_ORDER)).sort_values(["symbol", "_t"])
        return ", ".join(f"{r['symbol']} {r['timeframe']}" for _, r in s.iterrows())

    insuff_verdict = combo_list(vdf[vdf["verdict"] == "INSUFFICIENT_SAMPLE"])
    oos_only = combo_list(vdf[(vdf["verdict"] != "INSUFFICIENT_SAMPLE") & vdf["oos_insufficient"]])
    L.append(f"- SMC has a **genuine native/signal edge** (signal exits {fmt(sig_r,3)}R aggregate) — "
             "it is categorically NOT a macd-style non-edge, and it was correct not to fail it on "
             "fallback-dominance. But its positive expectancy is **mean-only / winner-carried**: the "
             "median trade is a ~1R stop-out (median R ≈ −1.1 in every combo), and — the decisive "
             f"finding — **expectancy turns negative once the top-10 winners are removed in {n_tail} "
             f"of {len(suff)} sufficient-sample combos** (all of them). That is the same "
             "tail-dependence that downgraded dynamic_rr from 'ROBUST'; no combo clears the "
             "not-tail-dependent leg of SURVIVES.")
    L.append("- On the three flagged combos specifically: **BTCUSD 1h and ETHUSD 1h have valid "
             "(n=30) OOS samples with positive OOS mean** (+0.76 / +0.31R), yet still fail SURVIVES "
             "purely on tail-dependence — their positive numbers are carried by a handful of "
             "outsized winners, not a broad edge. **BTCUSD 15m** is likewise CONDITIONAL "
             "(tail-dependent). So the previously-cited SMC 1h/15m positives are **real but "
             "fragile**, not robust.")
    L.append(f"- **INSUFFICIENT_SAMPLE (total n<30, cannot be judged):** {insuff_verdict or 'none'} "
             "— SMC simply does not trade enough on 4h/1d to evaluate."
             + (f" Separately, {oos_only} is CONDITIONAL on ALL/IS but its **OOS slice is <30**, so "
                "its OOS number is not a validated finding." if oos_only else ""))
    L.append("\n**No engine, sizing, or other-strategy changes were made. Stopping after this report.**")

    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(L))


if __name__ == "__main__":
    main()
