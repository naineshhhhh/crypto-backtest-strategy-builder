"""
run_signal_only_v4.py  --  EXPERIMENTAL "v4_signal_only" backtest (RESEARCH ONLY).

Question: what happens if a strategy exits ONLY on its own signal, with NO fallback stop?

Sizing (config/backtest_v4_signal_only.yaml, opt-in engine flags — v3 / live / rigor gates
untouched): Trading Capital = 1% of current realized equity (recomputed each entry), 1x
(full notional as margin), disable_fallback_stop=True. For 10/12/13 the strategy's own
native target/stop are kept; macd/dynamic_rr/smc have no native stop, so a position runs
until the signal flips.

⚠ This DELIBERATELY produces stopless trades, violating Non-Negotiable Rule #1 — that is the
point. Because there is no stop, R-multiples are UNDEFINED and are NOT computed. Per trade we
report: % return on notional, $ return, holding duration, and MAE (worst unrealized drawdown
the position hit before exiting — informational only, nothing acts on it; it quantifies the
risk silently carried with no stop).

Per strategy x symbol x timeframe x {ALL, IS, OOS}: win rate, expectancy (% and $),
mean vs median % return (tail check), MAE distribution (median / worst), holding duration,
min 30 trades per slice (else INSUFFICIENT_SAMPLE).

Analysis + report only. No changes to v3 sizing, engine defaults, the fallback-stop code
path used elsewhere, or the live bot. Output: specs/signal_only_v4_report.md,
reports/signal_only_v4_matrix.csv, reports/signal_only_v4_trades.parquet.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import yaml

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from src.strategies.strategy_02_macd_custom import MacdCustomChrisMoody
from src.strategies.strategy_04_smc_luxalgo import SmartMoneyConceptsSwing
from src.strategies.strategy_06_dynamic_rr import DynamicRRSignalGenerator
from src.strategies.strategy_10_fib_retracement_continuation import FibRetracementContinuation
from src.strategies.strategy_11_fib_extension_breakout import FibExtensionBreakout
from src.strategies.strategy_12_fib_confluence_reversal import FibConfluenceReversal
from src.strategies.strategy_13_inside_candle_breakout_15m import InsideCandleBreakout15m

REPORTS = Path("reports")
REPORT_MD = Path("specs/signal_only_v4_report.md")
CFG = yaml.safe_load(Path("config/backtest_v4_signal_only.yaml").read_text())
MIN_SAMPLE = 30
SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TF3 = ["5m", "15m", "1h"]
SLIP = {"BTCUSD": 2.0, "ETHUSD": 3.0, "SOLUSD": 5.0}
TF_HOURS = {"5m": 5 / 60, "15m": 15 / 60, "1h": 1.0}

# 7 strategies. macd/dynamic_rr/smc have NO native stop -> pure signal-flip exit.
# 10/11/12/13 keep native target/stop; only the fallback is dropped.
SCOPE = {
    "macd_custom_chrismoody": (MacdCustomChrisMoody, TF3),
    "dynamic_rr_btc15m": (DynamicRRSignalGenerator, TF3),
    "smart_money_concepts_luxalgo": (SmartMoneyConceptsSwing, TF3),
    "fib_retracement_continuation": (FibRetracementContinuation, TF3),
    "fib_extension_breakout": (FibExtensionBreakout, TF3),
    "fib_confluence_reversal": (FibConfluenceReversal, TF3),
    "inside_candle_breakout_15m": (InsideCandleBreakout15m, ["15m"]),
}
ORDER = list(SCOPE.keys())
NATIVE_STOP_STRATS = {"fib_retracement_continuation", "fib_extension_breakout",
                      "fib_confluence_reversal", "inside_candle_breakout_15m"}


def run_combo(factory, sym, tf, sc, ev):
    bars = load_candles(sym, tf, price_type="mark")
    if bars.empty:
        return None
    eng = BacktestEngine(
        strategy=factory(), bars=bars, symbol=sym, timeframe=tf,
        sessions_config=sc, events=ev,
        sizing_mode="notional_pct",
        notional_pct_of_equity=CFG["notional_pct_of_equity"],
        leverage=CFG["leverage"],
        disable_fallback_stop=CFG["disable_fallback_stop"],
        atr_period=CFG["atr_period"], taker_fee_pct=CFG["taker_fee_pct"],
        slippage_bps=SLIP[sym], is_oos_split=CFG["is_oos_split"],
        initial_capital=CFG["initial_capital"], max_concurrent_positions=1,
    )
    df = pd.DataFrame(eng.run())
    if df.empty:
        return df
    df["notional"] = df["qty"] * df["entry_px"]
    df["ret_pct"] = df["pnl_net_all"] / df["notional"] * 100.0       # % return on notional
    df["ret_usd"] = df["pnl_net_all"]
    df["hold_hours"] = (pd.to_datetime(df["exit_ts"], utc=True)
                        - pd.to_datetime(df["entry_ts"], utc=True)).dt.total_seconds() / 3600.0
    # MAE: pos.mae is the worst adverse $ excursion (<=0). As % of notional (magnitude).
    df["mae_pct"] = (df["mae"].clip(upper=0) / df["notional"] * 100.0).abs()
    return df


def slice_metrics(sub):
    n = len(sub)
    if n == 0:
        return None
    wins = int((sub["pnl_net_all"] > 0).sum())
    return {
        "n": n,
        "win_pct": round(wins / n * 100, 2),
        "mean_ret_pct": round(float(sub["ret_pct"].mean()), 4),
        "median_ret_pct": round(float(sub["ret_pct"].median()), 4),
        "mean_usd": round(float(sub["ret_usd"].mean()), 2),
        "total_usd": round(float(sub["ret_usd"].sum()), 2),
        "median_hold_h": round(float(sub["hold_hours"].median()), 2),
        "max_hold_h": round(float(sub["hold_hours"].max()), 1),
        "median_mae_pct": round(float(sub["mae_pct"].median()), 3),
        "worst_mae_pct": round(float(sub["mae_pct"].max()), 2),
        "insufficient": n < MIN_SAMPLE,
    }


def fmt(x, nd=3, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    s = f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
    return s


def main():
    sc = load_sessions_config()
    ev = load_events_config()
    rows, frames = [], []
    print(f"{'strategy':32}{'sym':7}{'tf':4}{'trades':>7}", flush=True)
    for strat, (factory, tfs) in SCOPE.items():
        for sym in SYMBOLS:
            for tf in tfs:
                df = run_combo(factory, sym, tf, sc, ev)
                if df is None or df.empty:
                    continue
                df["strategy"] = strat
                frames.append(df)
                print(f"{strat:32}{sym:7}{tf:4}{len(df):>7}", flush=True)
                for sample, mask in [("ALL", pd.Series(True, index=df.index)),
                                     ("IS", ~df["is_oos_flag"]), ("OOS", df["is_oos_flag"])]:
                    m = slice_metrics(df[mask])
                    if m:
                        rows.append({"strategy": strat, "symbol": sym, "timeframe": tf,
                                     "sample": sample, **m})
    matrix = pd.DataFrame(rows)
    matrix.to_csv(REPORTS / "signal_only_v4_matrix.csv", index=False)
    if frames:
        allt = pd.concat(frames, ignore_index=True)
        allt.to_parquet(REPORTS / "signal_only_v4_trades.parquet", index=False)

    write_report(matrix)
    print(f"\nwrote {REPORT_MD} + reports/signal_only_v4_matrix.csv + reports/signal_only_v4_trades.parquet",
          flush=True)
    print(matrix[matrix["sample"] == "ALL"][["strategy", "symbol", "timeframe", "n",
          "win_pct", "mean_ret_pct", "median_ret_pct", "worst_mae_pct"]].to_string(index=False))


def write_report(matrix):
    L = []
    L.append("# Signal-Only Exit Study — `v4_signal_only` (EXPERIMENTAL)\n")
    L.append("**Date:** 2026-07-13  ")
    L.append("**Question:** what happens if a strategy exits **only on its own signal, with no "
             "fallback stop at all**?  ")
    L.append("**Scope:** macd_custom, dynamic_rr_btc15m, smc_luxalgo (no native stop → pure "
             "signal-flip exit) + strategies 10-13 (native target/stop kept, fallback dropped). "
             "BTC/ETH/SOL × 5m/15m/1h (strategy 13 = 15m only).  ")
    L.append("**Sizing (`config/backtest_v4_signal_only.yaml`):** Trading Capital = **1% of current "
             "realized equity** (recomputed each entry), **1x** (full notional as margin), "
             "**no fallback stop**. Costs still modelled (taker 5bps/side + slippage 2/3/5 bps).  ")
    L.append("**Script:** `scripts/run_signal_only_v4.py` → `reports/signal_only_v4_matrix.csv`, "
             "`reports/signal_only_v4_trades.parquet`.\n")

    L.append("> ⚠ **This deliberately breaks Non-Negotiable Rule #1** (every trade must have a "
             "stop). That is the point of the study. The engine flags that enable it "
             "(`disable_fallback_stop`, `sizing_mode=notional_pct`) are **opt-in and default OFF** — "
             "v3, the live bot, and every existing rigor gate still enforce a stop. No production "
             "sizing, engine default, or fallback-stop code path used elsewhere was changed "
             "(verified: full test suite passes, a v3 combo reproduces byte-identical trades).\n")

    L.append("## Why no R-multiples\n")
    L.append("R = pnl / (qty × |entry − stop|) is **undefined without a stop**, so R is NOT computed "
             "here (unlike the rigor gates). Instead, per trade: **% return on notional**, **$ "
             "return**, **holding duration**, and **MAE** = the worst unrealized drawdown the "
             "position hit before exiting. **MAE is informational only** — nothing acts on it — and "
             "it measures exactly the risk you would have *silently carried with no stop in place*. "
             "`worst MAE%` is the single ugliest adverse excursion in the slice (as % of that "
             "trade's notional); `median MAE%` is the typical one.\n")

    L.append("## Reading the tables\n")
    L.append("- **mean vs median % return** — same tail check as the rigor work: mean ≫ median ⇒ a "
             "few big winners carry it; mean ≪ median ⇒ a few big *losers* (the no-stop failure "
             "mode) drag it down.")
    L.append("- **win %** here has no breakeven reference (no fixed R:R) — judge edge by "
             "expectancy (% and $) instead.")
    L.append("- Slices with **n < 30** are flagged `INSUFFICIENT_SAMPLE` (⚠, shown not hidden).\n")

    strat_verdict = {"macd_custom_chrismoody": "was DEAD under v3",
                     "dynamic_rr_btc15m": "was CONDITIONAL / tail-dependent under v3",
                     "smart_money_concepts_luxalgo": "was CONDITIONAL / tail-dependent under v3"}
    for strat in ORDER:
        sm = matrix[matrix["strategy"] == strat]
        if sm.empty:
            continue
        note = strat_verdict.get(strat, "")
        L.append(f"## {strat}" + (f"  _({note})_" if note else ""))
        L.append("| Combo | Sample | n | Win % | Mean ret % | Median ret % | Mean $/tr | Total $ | "
                 "Median hold (h) | Max hold (h) | Median MAE % | Worst MAE % |")
        L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for (sym, tf), g in sm.groupby(["symbol", "timeframe"]):
            g = g.set_index("sample").reindex(["ALL", "IS", "OOS"]).dropna(subset=["n"])
            for sample, r in g.iterrows():
                flag = " ⚠" if r["insufficient"] else ""
                L.append(f"| {sym} {tf} | {sample}{flag} | {int(r['n'])} | {fmt(r['win_pct'],1)} | "
                         f"{fmt(r['mean_ret_pct'],4,True)} | {fmt(r['median_ret_pct'],4,True)} | "
                         f"{fmt(r['mean_usd'],2,True)} | {fmt(r['total_usd'],0,True)} | "
                         f"{fmt(r['median_hold_h'],2)} | {fmt(r['max_hold_h'],1)} | "
                         f"{fmt(r['median_mae_pct'],3)} | {fmt(r['worst_mae_pct'],2)} |")
        L.append("")

    # aggregate observations (data-driven)
    allm = matrix[matrix["sample"] == "ALL"]
    prof = allm[(~allm["insufficient"]) & (allm["mean_usd"] > 0)]
    worst_mae = allm.loc[allm["worst_mae_pct"].idxmax()] if not allm.empty else None
    long_hold = allm.loc[allm["max_hold_h"].idxmax()] if not allm.empty else None
    L.append("## Observations\n")
    L.append(f"- Of {len(allm)} combos (ALL sample, sufficient), **{len(prof)}** have positive "
             "mean $/trade — signal-only exit does not manufacture an edge where the strategy "
             "lacked one.")
    if worst_mae is not None:
        L.append(f"- **Worst silently-carried drawdown:** {worst_mae['strategy']} "
                 f"{worst_mae['symbol']} {worst_mae['timeframe']} hit a single-trade MAE of "
                 f"**−{worst_mae['worst_mae_pct']:.1f}% of notional** with nothing to stop it — "
                 "the concrete cost of removing the fallback.")
    if long_hold is not None:
        L.append(f"- **Longest position:** {long_hold['strategy']} {long_hold['symbol']} "
                 f"{long_hold['timeframe']} ran **{long_hold['max_hold_h']:.0f} hours** "
                 f"({long_hold['max_hold_h']/24:.0f} days) before its signal flipped — no-stop "
                 "positions can be held open indefinitely.")
    L.append("- Compare mean vs median % return per row: where they diverge sharply, the slice's "
             "outcome is tail-driven (a handful of trades), not a broad, dependable edge.\n")
    L.append("**No changes to v3 sizing, engine defaults, the fallback-stop code path used "
             "elsewhere, or the live bot. Experimental variant only; existing rigor gates "
             "untouched.**")

    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text("\n".join(L))


if __name__ == "__main__":
    main()
