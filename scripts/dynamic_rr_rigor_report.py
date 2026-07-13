"""
Rigor test on dynamic_rr_btc15m, applying the SAME bar that judged macd_custom_chrismoody,
sliced by the 4 canonical UTC sessions so the two strategies are directly comparable.

Tests (per task):
  1. Per-trade expectancy in R-multiples (R = realized $ risk = qty * |entry_px - stop|).
  2. Win rate vs. breakeven given realized R:R(t) = avg_win_R / |avg_loss_R|.
  3. Exit-type breakdown: % fallback_stop vs % native signal, per session slice.
  4. >=30 trades per slice or flag INSUFFICIENT_SAMPLE.
  5. Same session slices for both strategies (Sydney / Tokyo / London / NewYork + ALL).

Plus a winner-concentration / tail-dependence check: for a low-WR / high-R:R profile the
real failure mode is "a handful of giant winners carry everything". We quantify it and
re-test expectancy after removing the top-K winners.

R-multiples are position-size invariant, so aggregating across symbol x timeframe combos
within a session is legitimate (a 2R win is 2R on any instrument). This matches the
project's session-lens convention (all timeframes combined, cap=1, fixed_scaled).

Analysis only. No engine / sizing / live changes. Reads canonical fixed_scaled parquets.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPORTS = Path(__file__).resolve().parent.parent / "reports"
MIN_SAMPLE = 30
SESSIONS = ["Sydney", "Tokyo", "London", "NewYork"]

STRATS = {
    "dynamic_rr_btc15m": REPORTS / "trades_dynamic_rr_btc15m_fixed_scaled.parquet",
    "macd_custom_chrismoody": REPORTS / "trades_macd_custom_chrismoody_fixed_scaled.parquet",
}


def load(path):
    d = pd.read_parquet(path)
    d["risk_dollar"] = d["qty"] * (d["entry_px"] - d["stop"]).abs()
    d = d[d["risk_dollar"] > 0].copy()
    d["r_multiple"] = d["pnl_net_all"] / d["risk_dollar"]
    return d


def rigor(sub):
    n = len(sub)
    if n == 0:
        return None
    wins = sub[sub["pnl_net_all"] > 0]
    losses = sub[sub["pnl_net_all"] <= 0]
    win_rate = len(wins) / n * 100
    avg_win_r = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    avg_loss_r = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = avg_win_r / abs(avg_loss_r) if avg_loss_r != 0 else float("inf")
    breakeven_wr = 1 / (1 + rr) * 100 if rr != float("inf") else 0.0
    expectancy_r = float(sub["r_multiple"].mean())
    et = sub["exit_type"].value_counts()
    fb = et.get("fallback_stop", 0)
    sig = et.get("signal", 0)
    be = et.get("backtest_end", 0)
    return {
        "n": n,
        "win_rate_pct": round(win_rate, 2),
        "breakeven_wr_pct": round(breakeven_wr, 2),
        "wr_minus_breakeven": round(win_rate - breakeven_wr, 2),
        "avg_win_r": round(avg_win_r, 3),
        "avg_loss_r": round(avg_loss_r, 3),
        "realized_rr": (float("inf") if rr == float("inf") else round(rr, 3)),
        "expectancy_r": round(expectancy_r, 4),
        "fallback_stop_pct": round(fb / n * 100, 1),
        "signal_pct": round(sig / n * 100, 1),
        "backtest_end_pct": round(be / n * 100, 1),
        "signal_exit_mean_r": round(float(sub[sub["exit_type"] == "signal"]["r_multiple"].mean()), 3) if sig else np.nan,
        "insufficient_sample": n < MIN_SAMPLE,
    }


def concentration(sub, ks=(1, 5, 10)):
    """Tail-dependence: share of total NET R from top-K winners, and expectancy after removing them."""
    n = len(sub)
    r = sub["r_multiple"].sort_values(ascending=False).to_numpy()
    total_r = r.sum()
    out = {"n": n, "total_net_r": round(float(total_r), 2), "expectancy_r": round(float(r.mean()), 4)}
    for k in ks:
        if n <= k:
            out[f"top{k}_share_pct"] = np.nan
            out[f"exp_r_ex_top{k}"] = np.nan
            continue
        topk = r[:k].sum()
        out[f"top{k}_share_pct"] = round(float(topk / total_r * 100), 1) if total_r != 0 else np.nan
        out[f"exp_r_ex_top{k}"] = round(float(r[k:].mean()), 4)
    return out


def main():
    frames = {name: load(path) for name, path in STRATS.items()}

    # ---- Session-sliced rigor, both strategies, ALL/IS/OOS ----
    rows = []
    for name, d in frames.items():
        for session in ["ALL"] + SESSIONS:
            base = d if session == "ALL" else d[d["session"] == session]
            for sample, mask in [
                ("ALL", pd.Series(True, index=base.index)),
                ("IS", ~base["is_oos_flag"]),
                ("OOS", base["is_oos_flag"]),
            ]:
                m = rigor(base[mask])
                if m is None:
                    continue
                rows.append({"strategy": name, "session": session, "sample": sample, **m})
    matrix = pd.DataFrame(rows)
    matrix.to_csv(REPORTS / "dynamic_rr_rigor_session_matrix.csv", index=False)

    # ---- Winner concentration / tail-dependence (dynamic_rr only) ----
    dr = frames["dynamic_rr_btc15m"]
    conc_rows = []
    scopes = {
        "ALL_combos": dr,
        "session_Sydney+Tokyo": dr[dr["session"].isin(["Sydney", "Tokyo"])],
        "combo_ETHUSD_15m": dr[(dr["symbol"] == "ETHUSD") & (dr["timeframe"] == "15m")],
    }
    for scope, sc in scopes.items():
        for sample, mask in [
            ("ALL", pd.Series(True, index=sc.index)),
            ("IS", ~sc["is_oos_flag"]),
            ("OOS", sc["is_oos_flag"]),
        ]:
            s = sc[mask]
            if len(s) == 0:
                continue
            conc_rows.append({"scope": scope, "sample": sample,
                              "insufficient_sample": len(s) < MIN_SAMPLE, **concentration(s)})
    conc = pd.DataFrame(conc_rows)
    conc.to_csv(REPORTS / "dynamic_rr_winner_concentration.csv", index=False)

    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_rows", 200)
    print("================ SESSION-SLICED RIGOR MATRIX ================")
    print(matrix.to_string(index=False))
    print("\n================ WINNER CONCENTRATION (dynamic_rr) ================")
    print(conc.to_string(index=False))
    print("\nSaved: reports/dynamic_rr_rigor_session_matrix.csv, reports/dynamic_rr_winner_concentration.csv")


if __name__ == "__main__":
    main()
