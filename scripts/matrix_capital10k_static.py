"""
NEW SIZING LENS (does not touch existing fixed_scaled results).

capital_usd = 10,000 · risk_per_trade = $50 (0.5% of capital) ·
notional cap FROZEN at $6,250 (static = 0.25 x 25 x 1,000 original base, NOT
recomputed against equity) · fallback stop 2xATR(14). This is `fixed_static`
sizing with initial_capital=10,000. All other params match the existing app
methodology (fee 0.05%, slippage 0, is_oos_split 0.7, max_concurrent 1).

Runs the FULL matrix: 9 strategies x 3 symbols x 5 timeframes, all sessions.
Emits, per combo, IS/OOS trade count + win rate + rigor R:R (avg-win-R / |avg-loss-R|),
flags <30 as INSUFFICIENT_SAMPLE, and checks the static-cap failure mode
(notional_at_entry > equity_at_entry during a losing streak; liquidation).

Also writes the parallel app dataset (session-month + walk-forward) for the
$10k lens, suffixed _10k, so it can be wired into the app as a separate toggle.
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from scripts.regenerate_app_data import (
    STRATEGY_FACTORIES, SYMBOLS, TIMEFRAMES, MIN_SAMPLE,
    add_r, retag_session, session_month_rows, walk_forward,
)

REPORTS = Path("reports")
CAPITAL = 10000.0
RISK_USD = 50.0
NOTIONAL_CAP = 6250.0   # STATIC — frozen at 0.25 x 25 x 1000


def run_combo(strat, factory, sym, tf, sc, ev):
    bars = load_candles(sym, tf, price_type="mark")
    if bars.empty:
        return None
    eng = BacktestEngine(
        strategy=factory(), bars=bars, symbol=sym, timeframe=tf,
        sessions_config=sc, events=ev,
        sizing_mode="fixed_static", risk_usd=RISK_USD, notional_cap=NOTIONAL_CAP,
        notional_cap_pct=0.25, leverage=25.0, atr_period=14, atr_mult=2.0,
        is_oos_split=0.7, initial_capital=CAPITAL, max_concurrent_positions=1,
    )
    df = pd.DataFrame(eng.run())
    floor_skips = sum(1 for s in eng.skipped_entries if s.get("reason") == "equity_floor_breached")
    return df, bool(eng.liquidated), floor_skips


def rigor_side(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, win=None, awr=None, alr=None, rr=None, insuff=True)
    wins = sub[sub["pnl_net_all"] > 0]
    losses = sub[sub["pnl_net_all"] <= 0]
    awr = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    alr = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = (awr / abs(alr)) if alr != 0 else float("inf")
    return dict(n=n, win=len(wins) / n * 100, awr=awr, alr=alr, rr=rr, insuff=n < MIN_SAMPLE)


def main():
    sc = load_sessions_config(); ev = load_events_config()
    all_frames = []
    rows = []   # per-combo report rows
    print(f"{'strategy':30} {'sym':7} {'tf':4} {'IS_n':>6} {'IS_win':>7} {'IS_RR':>7} "
          f"{'OOS_n':>6} {'OOS_win':>8} {'OOS_RR':>7} {'liq':>4} {'ovr':>5}", flush=True)
    for strat, factory in STRATEGY_FACTORIES.items():
        for sym in SYMBOLS:
            for tf in TIMEFRAMES:
                t0 = time.time()
                res = run_combo(strat, factory, sym, tf, sc, ev)
                if res is None:
                    continue
                df, liquidated, floor_skips = res
                if df.empty:
                    continue
                if "strategy" not in df.columns:
                    df["strategy"] = strat
                rdf, _ = add_r(df)
                if rdf.empty:
                    continue
                # static-cap failure mode: notional bigger than the (shrinking) equity at entry
                over = int((rdf["notional"] > rdf["equity_at_entry"]).sum())
                IS = rdf[rdf["is_oos"] == "IS"]; OOS = rdf[rdf["is_oos"] == "OOS"]
                mi = rigor_side(IS); mo = rigor_side(OOS)
                rows.append(dict(strategy=strat, symbol=sym, timeframe=tf,
                                 is_n=mi["n"], is_win=mi["win"], is_rr=mi["rr"], is_insuff=mi["insuff"],
                                 oos_n=mo["n"], oos_win=mo["win"], oos_rr=mo["rr"], oos_insuff=mo["insuff"],
                                 liquidated=liquidated, equity_floor_skips=floor_skips,
                                 trades_over_equity=over))
                all_frames.append(rdf)

                def f(x, s): return "n/a" if x is None else (format(x, s))
                rr_s = lambda v: ("inf" if v == float("inf") else f(v, ".2f"))
                print(f"{strat:30} {sym:7} {tf:4} {mi['n']:>6} {f(mi['win'],'.1f'):>7} "
                      f"{rr_s(mi['rr']):>7} {mo['n']:>6} {f(mo['win'],'.1f'):>8} {rr_s(mo['rr']):>7} "
                      f"{('Y' if liquidated else '-'):>4} {over:>5}  {time.time()-t0:.0f}s", flush=True)

    rep = pd.DataFrame(rows)
    rep.to_csv(REPORTS / "matrix_capital10k_static.csv", index=False)
    print(f"\nwrote {REPORTS/'matrix_capital10k_static.csv'} ({len(rep)} combos)", flush=True)

    # parallel app dataset (session-month + walk-forward), _10k suffix
    allt = pd.concat(all_frames, ignore_index=True)
    allt = retag_session(allt, sc)
    sm = session_month_rows(allt)
    # session_month_rows expresses max_drawdown as % of a hardcoded $1,000 base;
    # this lens uses $10,000, so the same $ drawdown is 1/10 the %. Rescale.
    sm["max_drawdown"] = (sm["max_drawdown"] / 10.0).round(2)
    sm.to_csv(REPORTS / "strategy_review_real_10k.csv", index=False)
    wf_combo, _ = walk_forward(allt)
    wf_combo.to_csv(REPORTS / "walk_forward_combo_10k.csv", index=False)
    print(f"wrote strategy_review_real_10k.csv ({len(sm)} rows) + walk_forward_combo_10k.csv "
          f"({len(wf_combo)} combos)", flush=True)
    print(f"\nliquidations: {int(rep['liquidated'].sum())} combos · "
          f"combos with any trade notional>equity: {int((rep['trades_over_equity']>0).sum())}", flush=True)


if __name__ == "__main__":
    main()
