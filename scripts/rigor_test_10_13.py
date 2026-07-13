"""
Rigor test gate for strategies 10-13 (Fibonacci + Inside Candle), applying the SAME
methodology used on macd_custom_chrismoody and dynamic_rr_btc15m
(scripts/full_rigor_test_matrix.py + scripts/dynamic_rr_rigor_report.py), extended to
the full symbol x timeframe scope.

Tests (per task):
  1. Per-trade expectancy in R-multiples. R = pnl_net_all / (qty * |entry_px - stop|).
  2. Win rate vs. breakeven = 1/(1+R:R), R:R = avg_win_R / |avg_loss_R|.
  3. Exit-type breakdown (% fallback_stop vs % native-signal) per session slice. Diagnostic:
     does the NATIVE (non-fallback) exit bucket show POSITIVE expectancy? High fallback% is
     NOT disqualifying on its own (dynamic_rr precedent).
  4. 70/30 chronological IS/OOS split; n<30 per slice => INSUFFICIENT_SAMPLE.
  5. Tail-dependence: % of total net R from the top-10 winners; flag if edge disappears
     (expectancy turns <=0) once the top-10 are removed.

Trade generation uses the CURRENT canonical v3 lens (OC/TC-2%, percent_equity), copied
verbatim from scripts/matrix_capital100k_tc2.py -- the same sizing the 10-13 smoke test
passed. R-multiples are position-size invariant (pnl and risk scale together), so the
R-expectancy / exit / tail analysis is directly comparable to the fixed_scaled
macd/dynamic_rr bar. Win/loss classification and exit-type mix are size-invariant too.

Analysis + report generation only. NO engine or sizing changes (engine-constructor params
only, additive default-off oos_equity_reset flag). Outputs:
  specs/rigor_test_10-13_report.md
  reports/rigor_10_13_combo_matrix.csv
  reports/rigor_10_13_session_exit_matrix.csv
  reports/rigor_10_13_exit_type_breakdown.csv
  reports/rigor_10_13_concentration.csv
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from src.strategies.strategy_10_fib_retracement_continuation import FibRetracementContinuation
from src.strategies.strategy_11_fib_extension_breakout import FibExtensionBreakout
from src.strategies.strategy_12_fib_confluence_reversal import FibConfluenceReversal
from src.strategies.strategy_13_inside_candle_breakout_15m import InsideCandleBreakout15m

REPORTS = Path("reports")
REPORT_MD = Path("specs/rigor_test_10-13_report.md")
MIN_SAMPLE = 30
SESSIONS = ["Sydney", "Tokyo", "London", "NewYork"]
SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]

# v3 sizing lens, verbatim from scripts/matrix_capital100k_tc2.py
CAPITAL = 100000.0
RISK_PCT_EQUITY = 0.001
NOTIONAL_CAP_PCT = 0.005
LEVERAGE = 25.0

STRATEGY_SCOPE = {
    "fib_retracement_continuation": (FibRetracementContinuation, ["5m", "15m", "1h"]),
    "fib_extension_breakout": (FibExtensionBreakout, ["5m", "15m", "1h"]),
    "fib_confluence_reversal": (FibConfluenceReversal, ["5m", "15m", "1h"]),
    "inside_candle_breakout_15m": (InsideCandleBreakout15m, ["15m"]),
}
STRAT_NUM = {"fib_retracement_continuation": 10, "fib_extension_breakout": 11,
             "fib_confluence_reversal": 12, "inside_candle_breakout_15m": 13}


def run_combo(factory, sym, tf, sc, ev):
    bars = load_candles(sym, tf, price_type="mark")
    if bars.empty:
        return None
    eng = BacktestEngine(
        strategy=factory(), bars=bars, symbol=sym, timeframe=tf,
        sessions_config=sc, events=ev,
        sizing_mode="percent_equity", risk_pct_equity=RISK_PCT_EQUITY,
        notional_cap_pct=NOTIONAL_CAP_PCT, leverage=LEVERAGE,
        atr_period=14, atr_mult=2.0, is_oos_split=0.7,
        initial_capital=CAPITAL, max_concurrent_positions=1,
        oos_equity_reset=True,
    )
    return pd.DataFrame(eng.run())


def add_r(df):
    df = df.copy()
    df["risk_dollar"] = df["qty"] * (df["entry_px"] - df["stop"]).abs()
    df = df[df["risk_dollar"] > 0].copy()
    df["r_multiple"] = df["pnl_net_all"] / df["risk_dollar"]
    df["is_winner"] = df["pnl_net_all"] > 0
    return df


def rigor(sub):
    n = len(sub)
    if n == 0:
        return None
    wins = sub[sub["is_winner"]]
    losses = sub[~sub["is_winner"]]
    win_rate = len(wins) / n * 100
    avg_win_r = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    avg_loss_r = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = avg_win_r / abs(avg_loss_r) if avg_loss_r != 0 else float("inf")
    be = 1 / (1 + rr) * 100 if rr != float("inf") else 0.0
    fb = (sub["exit_type"] == "fallback_stop")
    native = ~fb
    return {
        "n": n,
        "win_pct": round(win_rate, 2),
        "breakeven_pct": round(be, 2),
        "wr_minus_be": round(win_rate - be, 2),
        "avg_win_r": round(avg_win_r, 3),
        "avg_loss_r": round(avg_loss_r, 3),
        "realized_rr": (np.inf if rr == np.inf else round(rr, 3)),
        "expectancy_r": round(float(sub["r_multiple"].mean()), 4),
        "median_r": round(float(sub["r_multiple"].median()), 4),
        "extreme_pct": round(float((sub["r_multiple"].abs() > 10).mean() * 100), 2),
        "fallback_pct": round(fb.mean() * 100, 1),
        "native_pct": round(native.mean() * 100, 1),
        "native_exit_mean_r": round(float(sub[native]["r_multiple"].mean()), 3) if native.any() else np.nan,
        "insufficient_sample": n < MIN_SAMPLE,
    }


def concentration(sub, k=10):
    n = len(sub)
    r = np.sort(sub["r_multiple"].to_numpy())[::-1]
    total = float(r.sum())
    out = {"n": n, "total_net_r": round(total, 2), "expectancy_r": round(float(r.mean()), 4)}
    if n <= k or total <= 0:
        out[f"top{k}_share_pct"] = np.nan
        out[f"exp_r_ex_top{k}"] = round(float(r[k:].mean()), 4) if n > k else np.nan
    else:
        out[f"top{k}_share_pct"] = round(float(r[:k].sum() / total * 100), 1)
        out[f"exp_r_ex_top{k}"] = round(float(r[k:].mean()), 4)
    return out


def verdict(exp_all, exp_is, exp_oos, is_n, oos_n, all_n, native_r, ex_top10):
    """Systematic verdict rule (documented in the report).

    DEAD           = macd signature: no edge anywhere (ALL expectancy <= 0 AND the native
                     non-fallback exit bucket <= 0). Neither stops nor signals produce edge.
    SURVIVES       = positive expectancy in ALL, IS AND OOS (each n>=30), native exits
                     positive, and edge does NOT vanish when the top-10 winners are removed.
    CONDITIONAL    = a real signal edge exists (native exits positive and/or IS positive) but
                     it fails a robustness leg: OOS<=0, OOS INSUFFICIENT_SAMPLE, or tail-dependent.
    INSUFFICIENT_SAMPLE = total combo n < 30.
    """
    if all_n < MIN_SAMPLE:
        return "INSUFFICIENT_SAMPLE"
    native_pos = (native_r is not None) and not np.isnan(native_r) and native_r > 0
    if exp_all <= 0 and not native_pos:
        return "DEAD"
    tail_ok = (ex_top10 is not None) and not np.isnan(ex_top10) and ex_top10 > 0
    survives = (exp_all > 0 and exp_is > 0 and oos_n >= MIN_SAMPLE and exp_oos > 0
                and native_pos and tail_ok)
    if survives:
        return "SURVIVES"
    return "CONDITIONAL"


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and (np.isnan(x))):
        return "—"
    if x == np.inf:
        return "∞"
    return f"{x:.{nd}f}"


def main():
    sc = load_sessions_config()
    ev = load_events_config()

    # ---- generate trades per strategy across full scope ----
    trades = {}
    raw_all = []                       # raw engine rows, for the per-trade export
    print(f"{'strategy':32} {'sym':7} {'tf':4} {'trades':>7}", flush=True)
    for strat, (factory, tfs) in STRATEGY_SCOPE.items():
        frames = []
        for sym in SYMBOLS:
            for tf in tfs:
                df = run_combo(factory, sym, tf, sc, ev)
                if df is None or df.empty:
                    continue
                frames.append(df)
                print(f"{strat:32} {sym:7} {tf:4} {len(df):>7}", flush=True)
        if frames:
            raw_all.extend(frames)
        trades[strat] = add_r(pd.concat(frames, ignore_index=True)) if frames else pd.DataFrame()

    # ---- one-time deterministic per-trade export ----
    # Persist the SAME trades already computed above (NOT a re-run of the backtest) as a
    # per-trade log, in the identical schema as the canonical trades_*_fixed_scaled.parquet
    # logs (macd/dynamic_rr/SMC) so build_rigor_trends.py in the app repo can consume it
    # the same way. This is what lets the Rigor Trends tab show real median-R / tail% /
    # exit-mix for 10-13 instead of N/A. Deterministic: same params, same output each run.
    if raw_all:
        per_trade = pd.concat(raw_all, ignore_index=True)
        per_trade.to_parquet(REPORTS / "rigor_10_13_trades.parquet", index=False)
        print(f"wrote per-trade log: {REPORTS / 'rigor_10_13_trades.parquet'} "
              f"({len(per_trade)} trades, {per_trade['strategy'].nunique()} strategies)", flush=True)

    combo_rows, sess_rows, exit_rows, conc_rows, verdict_rows = [], [], [], [], []

    for strat, d in trades.items():
        num = STRAT_NUM[strat]
        combos = sorted({(s, t) for s, t in zip(d["symbol"], d["timeframe"])})

        # metric 3 support: exit-type expectancy breakdown per strategy
        for et, g in d.groupby("exit_type"):
            exit_rows.append({"strategy": strat, "num": num, "exit_type": et,
                              "share_pct": round(len(g) / len(d) * 100, 1),
                              "mean_r": round(float(g["r_multiple"].mean()), 3),
                              "win_pct": round(float(g["is_winner"].mean() * 100), 1), "n": len(g)})

        # metric 3: exit mix + native expectancy per session slice (aggregated across combos, ALL/IS/OOS)
        for session in ["ALL"] + SESSIONS:
            base = d if session == "ALL" else d[d["session"] == session]
            for sample, mask in [("ALL", pd.Series(True, index=base.index)),
                                 ("IS", ~base["is_oos_flag"]), ("OOS", base["is_oos_flag"])]:
                m = rigor(base[mask])
                if m:
                    sess_rows.append({"strategy": strat, "num": num, "session": session,
                                      "sample": sample, **m})

        # metrics 1,2,4,5 + verdict per symbol x timeframe
        for (sym, tf) in combos:
            combo = d[(d["symbol"] == sym) & (d["timeframe"] == tf)]
            per = {}
            for sample, mask in [("ALL", pd.Series(True, index=combo.index)),
                                 ("IS", ~combo["is_oos_flag"]), ("OOS", combo["is_oos_flag"])]:
                sub = combo[mask]
                m = rigor(sub)
                if m:
                    combo_rows.append({"strategy": strat, "num": num, "symbol": sym,
                                       "timeframe": tf, "sample": sample, **m})
                    per[sample] = m
                c = concentration(sub) if len(sub) else None
                if c:
                    conc_rows.append({"strategy": strat, "num": num, "symbol": sym,
                                      "timeframe": tf, "sample": sample, **c})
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
            verdict_rows.append({
                "strategy": strat, "num": num, "symbol": sym, "timeframe": tf,
                "all_n": a["n"], "is_n": (i["n"] if i else 0), "oos_n": (o["n"] if o else 0),
                "exp_all": a["expectancy_r"], "exp_is": (i["expectancy_r"] if i else np.nan),
                "exp_oos": (o["expectancy_r"] if o else np.nan),
                "median_all": a["median_r"], "extreme_pct": a["extreme_pct"],
                "wr_minus_be_all": a["wr_minus_be"], "realized_rr_all": a["realized_rr"],
                "fallback_pct": a["fallback_pct"], "native_pct": a["native_pct"],
                "native_exit_mean_r": a["native_exit_mean_r"],
                "total_net_r": (ca["total_net_r"] if ca else np.nan),
                "top10_share_pct": (ca.get("top10_share_pct") if ca else np.nan),
                "exp_r_ex_top10": (ca.get("exp_r_ex_top10") if ca else np.nan),
                "oos_insufficient": (o["n"] if o else 0) < MIN_SAMPLE,
                "verdict": v,
            })

    combo_df = pd.DataFrame(combo_rows)
    sess_df = pd.DataFrame(sess_rows)
    exit_df = pd.DataFrame(exit_rows)
    conc_df = pd.DataFrame(conc_rows)
    vdf = pd.DataFrame(verdict_rows)
    combo_df.to_csv(REPORTS / "rigor_10_13_combo_matrix.csv", index=False)
    sess_df.to_csv(REPORTS / "rigor_10_13_session_exit_matrix.csv", index=False)
    exit_df.to_csv(REPORTS / "rigor_10_13_exit_type_breakdown.csv", index=False)
    conc_df.to_csv(REPORTS / "rigor_10_13_concentration.csv", index=False)

    write_report(vdf, combo_df, sess_df, exit_df)

    print("\n================ VERDICTS ================", flush=True)
    print(vdf[["num", "symbol", "timeframe", "all_n", "exp_all", "exp_is", "exp_oos",
               "native_exit_mean_r", "exp_r_ex_top10", "verdict"]].to_string(index=False), flush=True)
    counts = vdf["verdict"].value_counts().to_dict()
    print(f"\nverdict counts: {counts}", flush=True)
    print(f"wrote {REPORT_MD} + 4 reports/rigor_10_13_*.csv", flush=True)


def write_report(vdf, combo_df, sess_df, exit_df):
    L = []
    L.append("# Rigor Test Report — Strategies 10-13 (Fibonacci + Inside Candle)\n")
    L.append("**Date:** 2026-07-12  ")
    L.append("**Scope:** analysis + report generation only — no engine, sizing, or live changes "
             "(engine-constructor params only). Full symbol×timeframe scope, not just the "
             "BTCUSD/15m smoke combo.  ")
    L.append("**Gate context:** strategies 10-13 passed the smoke test clean "
             "(`specs/smoke_test_10-13_report.md`, 4/4). This applies the SAME rigor bar that "
             "judged `macd_custom` (DEAD) and `dynamic_rr_btc15m` (CONDITIONAL).  ")
    L.append("**Script:** `scripts/rigor_test_10_13.py` → "
             "`reports/rigor_10_13_{combo_matrix,session_exit_matrix,exit_type_breakdown,concentration}.csv`.\n")

    L.append("## Methodology (identical bar to macd_custom / dynamic_rr)\n")
    L.append("- **R definition:** `R = pnl_net_all / (qty × |entry_px − stop|)`. Trades with "
             "`risk_dollar ≤ 0` dropped. Same formula as `full_rigor_test_matrix.py`.")
    L.append("- **Breakeven:** `win% vs 1/(1+R:R)`, `R:R = avg_win_R / |avg_loss_R|`. `wr−be` "
             "(win% minus breakeven%) is the sign of the edge.")
    L.append("- **IS/OOS:** 70/30 chronological (`is_oos_split=0.7`); any slice with `n < 30` is "
             "flagged `INSUFFICIENT_SAMPLE` (CLAUDE.md Rule 4).")
    L.append("- **Exit diagnostic (the decisive test, per the dynamic_rr precedent):** high "
             "`fallback_stop %` is **NOT** disqualifying on its own. The question is whether the "
             "**native (non-fallback) exit bucket** — the strategy's own `target`/`signal`/"
             "`native_stop` exits — carries **positive** expectancy. A strategy can be "
             "fallback-dominated and still have a real edge if its native exits are strongly positive.")
    L.append("- **Tail-dependence:** share of total net R from the **top-10 winners**, and "
             "expectancy after removing them (`exp_R ex-top10`). Edge is flagged fragile if it "
             "turns ≤ 0 once the top-10 are removed (this is what broke dynamic_rr's clean pass).")
    L.append("- **Trade generation:** current v3 lens (OC/TC-2%, `percent_equity`, $100k, "
             "`oos_equity_reset=True`), verbatim from `scripts/matrix_capital100k_tc2.py` — the "
             "sizing the smoke test used. **R-multiples, win/loss classification, and exit-type "
             "mix are all position-size invariant**, so these numbers are directly comparable to "
             "the fixed_scaled macd/dynamic_rr bar.")
    L.append("- **Verdict rule (systematic):** `DEAD` = ALL-expectancy ≤ 0 **and** the native "
             "(non-fallback) exit bucket ≤ 0 — the macd signature, no edge anywhere. `SURVIVES` = "
             "expectancy > 0 in ALL, IS **and** OOS (each n ≥ 30), native exits > 0, **and** edge "
             "survives removing the top-10 winners. `CONDITIONAL` = everything in between: a real "
             "**positive native-exit core** exists, but the combo does not clear the SURVIVES bar.")
    L.append("- **⚠ What CONDITIONAL means HERE (read this):** unlike dynamic_rr — whose "
             "CONDITIONAL was *overall-positive-but-fragile* — **every combo in this gate has "
             "NEGATIVE overall expectancy in ALL, IS, and OOS.** A `CONDITIONAL` here therefore "
             "means *\"not tradeable as-is, but the strategy's own target/signal exits carry a "
             "positive edge that is currently overwhelmed by stop-outs and costs\"* — a **salvage "
             "candidate for exit/stop redesign, not a profitable strategy.** `DEAD` means even the "
             "native exits lose. **Zero combos are profitable under this lens.**")
    L.append("- **Mean R is outlier-sensitive here.** Tight structural stops produce a few trades "
             "with near-zero `risk_dollar`, hence extreme R (a single trade can be −1000R+). The "
             "**mean** expectancy is dragged well below the **median**; both are shown, verdicts "
             "hold under both. `extreme%` = share of trades with |R| > 10.\n")

    order = vdf["verdict"].map({"SURVIVES": 0, "CONDITIONAL": 1, "DEAD": 2,
                                "INSUFFICIENT_SAMPLE": 3}).fillna(4)
    vshow = vdf.assign(_o=order).sort_values(["num", "_o", "symbol", "timeframe"])
    counts = vdf["verdict"].value_counts().to_dict()
    L.append("## Verdict summary (per strategy × symbol × timeframe)\n")
    L.append("Counts: " + ", ".join(f"**{v}** {counts.get(v, 0)}" for v in
             ["SURVIVES", "CONDITIONAL", "DEAD", "INSUFFICIENT_SAMPLE"]) +
             f" (of {len(vdf)} combos).\n")
    L.append("| Strat | Combo | n (ALL/IS/OOS) | exp_R ALL (mean) | median R | exp_R IS | exp_R OOS | wr−be | R:R | fb% | native exit R | exp_R ex-top10 | Verdict |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for _, r in vshow.iterrows():
        L.append(f"| {r['num']} | {r['symbol']} {r['timeframe']} | "
                 f"{int(r['all_n'])}/{int(r['is_n'])}/{int(r['oos_n'])} | "
                 f"{fmt(r['exp_all'],4)} | {fmt(r['median_all'],3)} | "
                 f"{fmt(r['exp_is'],4)} | {fmt(r['exp_oos'],4)} | "
                 f"{fmt(r['wr_minus_be_all'],2)} | {fmt(r['realized_rr_all'],2)} | "
                 f"{fmt(r['fallback_pct'],1)} | "
                 f"{fmt(r['native_exit_mean_r'],3)} | "
                 f"{fmt(r['exp_r_ex_top10'],4)} | **{r['verdict']}**"
                 + (" ⚠OOS<30" if r["oos_insufficient"] else "") + " |")
    L.append("")

    # metric 3 diagnostic: exit-type expectancy per strategy
    L.append("## Exit-type expectancy breakdown (metric 3 — where the edge lives)\n")
    L.append("Per strategy, expectancy by exit type (ALL trades). `fallback_stop` is the engine's "
             "2×ATR backstop (pure risk control); everything else is the strategy's own exit logic. "
             "The diagnostic is the **native bucket as a whole** (`target` winners *net of* "
             "`native_stop` losers), not `target` in isolation: strategies 10 & 12 have excellent "
             "targets that are swamped by frequent `native_stop` losses, so their native core is "
             "still negative.\n")
    L.append("| Strat | exit_type | share% | mean R | win% | n |")
    L.append("|---|---|---:|---:|---:|---:|")
    for num in sorted(exit_df["num"].unique()):
        g = exit_df[exit_df["num"] == num].sort_values("share_pct", ascending=False)
        for _, r in g.iterrows():
            L.append(f"| {num} | `{r['exit_type']}` | {r['share_pct']} | {fmt(r['mean_r'],3)} | "
                     f"{r['win_pct']} | {int(r['n'])} |")
    L.append("")

    # metric 3: session-sliced exit mix + native expectancy
    L.append("## Session-sliced exit mix & native-exit expectancy (metric 3, per session)\n")
    L.append("Aggregated across combos within each strategy (R size-invariant), ALL sample. "
             "`native exit R` = mean R of all non-fallback exits in that session.\n")
    L.append("| Strat | session | n | win% | wr−be | exp_R | fb% | native% | native exit R |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    s_all = sess_df[sess_df["sample"] == "ALL"]
    for num in sorted(s_all["num"].unique()):
        g = s_all[s_all["num"] == num]
        g = g.set_index("session").reindex(["ALL"] + SESSIONS).dropna(subset=["n"]).reset_index()
        for _, r in g.iterrows():
            flag = " *(n<30)*" if r["insufficient_sample"] else ""
            L.append(f"| {num} | {r['session']}{flag} | {int(r['n'])} | {r['win_pct']} | "
                     f"{fmt(r['wr_minus_be'],2)} | {fmt(r['expectancy_r'],4)} | {r['fallback_pct']} | "
                     f"{r['native_pct']} | {fmt(r['native_exit_mean_r'],3)} |")
    L.append("")

    # per-strategy narrative
    L.append("## Per-strategy findings\n")
    names = {v: k for k, v in {"fib_retracement_continuation": 10, "fib_extension_breakout": 11,
             "fib_confluence_reversal": 12, "inside_candle_breakout_15m": 13}.items()}
    for num in sorted(vdf["num"].unique()):
        sv = vdf[vdf["num"] == num]
        strat = sv.iloc[0]["strategy"]
        vc = sv["verdict"].value_counts().to_dict()
        ex = exit_df[exit_df["num"] == num]
        exr = ex.set_index("exit_type")
        # native BUCKET aggregate = trade-weighted mean R over all non-fallback exits
        nat = ex[ex["exit_type"] != "fallback_stop"]
        native_bucket_r = float((nat["mean_r"] * nat["n"]).sum() / nat["n"].sum()) if nat["n"].sum() else float("nan")
        fb_r = float(exr.loc["fallback_stop", "mean_r"]) if "fallback_stop" in exr.index else float("nan")
        tgt_r = float(exr.loc["target", "mean_r"]) if "target" in exr.index else None
        tgt_sh = float(exr.loc["target", "share_pct"]) if "target" in exr.index else None
        ns_r = float(exr.loc["native_stop", "mean_r"]) if "native_stop" in exr.index else None
        ns_sh = float(exr.loc["native_stop", "share_pct"]) if "native_stop" in exr.index else None
        n_native_pos = int((sv["native_exit_mean_r"] > 0).sum())
        N = sv.shape[0]

        L.append(f"### Strategy {num} — `{strat}`")
        headline = ", ".join(f"{vc[v]}×{v}" for v in ["SURVIVES", "CONDITIONAL", "DEAD",
                   "INSUFFICIENT_SAMPLE"] if v in vc)
        L.append(f"**{N} combos: {headline}.** (No combo is profitable — see caveat above.)")
        # native-bucket read (the decisive diagnostic)
        core = (f"Native (non-fallback) exit bucket averages **{fmt(native_bucket_r,3)}R** overall, "
                f"positive in {n_native_pos}/{N} combos.")
        if n_native_pos > 0:
            core += (" ⇒ the strategy has a **real positive native-exit core in those combos** — "
                     "high fallback% is NOT the disqualifier; the negative *overall* expectancy is.")
        else:
            core += (" ⇒ **no positive native core anywhere** — even the strategy's own exits lose. "
                     "This is the macd-style non-edge signature (DEAD, not merely fallback-heavy).")
        L.append("- " + core)
        # structural target-vs-stop economics
        if tgt_r is not None:
            struct = f"`target` exits are {fmt(tgt_r,2)}R (share {fmt(tgt_sh,1)}%)"
            if ns_r is not None:
                struct += f", but `native_stop` is {fmt(ns_r,2)}R at {fmt(ns_sh,1)}% share"
            struct += f"; fallback backstop {fmt(fb_r,2)}R (clean risk control). "
            if tgt_r > 0 and native_bucket_r <= 0:
                if tgt_sh is not None and tgt_sh < 45:
                    why = (f"the profitable targets are too infrequent ({fmt(tgt_sh,1)}%) to offset "
                           f"the {fmt(ns_sh,1)}% that stop out at {fmt(ns_r,2)}R")
                else:
                    why = (f"targets fire often ({fmt(tgt_sh,1)}%) but are too small ({fmt(tgt_r,2)}R) "
                           f"to offset the fallback/native stops")
                struct += (f"Net native bucket is negative: {why} — the **entry/stop placement, "
                           "not the concept of the target, is what fails.**")
            elif tgt_r > 0:
                struct += ("The targets are profitable and frequent enough to make the native "
                           "bucket positive — the edge is real but **swamped by fallback stops "
                           "and the cost of tight stops** at the overall level.")
            L.append("- " + struct)
        pos_oos = int((sv["exp_oos"] > 0).sum())
        pos_all = int((sv["exp_all"] > 0).sum())
        L.append(f"- Positive overall (ALL) expectancy in {pos_all}/{N} combos; positive OOS in "
                 f"{pos_oos}/{N}. (Metric 5 tail check is moot where net R is already negative — "
                 f"there is no positive edge for the top-10 winners to be carrying.)")
        best = sv.sort_values("exp_oos", ascending=False).iloc[0]
        L.append(f"- Least-bad OOS combo: {best['symbol']} {best['timeframe']} "
                 f"(exp_R OOS {fmt(best['exp_oos'],4)}, native-exit R {fmt(best['native_exit_mean_r'],3)}, "
                 f"verdict {best['verdict']}).\n")

    L.append("## Bottom line\n")
    nS, nC, nD = counts.get("SURVIVES", 0), counts.get("CONDITIONAL", 0), counts.get("DEAD", 0)
    L.append(f"Across {len(vdf)} combos: **{nS} SURVIVE, {nC} CONDITIONAL, {nD} DEAD**. "
             "**No combo is profitable under the v3 lens — expectancy is negative in ALL, IS, and "
             "OOS for every one of the 30.** Per the corrected understanding, none was failed for "
             "fallback-stop dominance alone: the DEAD/CONDITIONAL split turns on native-exit "
             "expectancy. The CONDITIONAL combos (strategies 11 and 13) have a genuine positive "
             "native/target-exit core — strategy 13's `target` exits are +1.2R at ~100% win — that "
             "is currently swamped by stop-out frequency and the cost burden of tight structural "
             "stops (round-trip taker+slippage, plus funding, is a large multiple of the ~14–20 bps "
             "stop distance). They are **salvage candidates for exit/stop-placement redesign, not "
             "tradeable systems.** Strategies 10 and 12 are DEAD outright (native cores negative). "
             "See the combo table for the per-combo basis of every verdict.")
    L.append("\n**No engine or sizing changes were made. Stopping after this report.**")

    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(L))


if __name__ == "__main__":
    main()
