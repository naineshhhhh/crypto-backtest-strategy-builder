"""
NEW SIZING LENS #3 (additive; existing fixed_scaled $1k and static $10k untouched).

Refined equity-scaled model — corrects the static-cap liquidation bug from the
$10k static run by making the per-trade capital slice (MCPT) scale with realized
equity every entry (percent_equity mode):

  capital_usd            = 100,000
  MCPT (per-trade slice) = 5% of CURRENT realized equity           (recomputed each entry)
  risk per trade         = 5% of MCPT           = 0.25% of equity   -> risk_pct_equity = 0.0025
  notional cap           = 0.25 x 25 x MCPT     = 6.25 x MCPT = 0.3125 x equity
                           -> notional_cap_pct x leverage = 0.3125  (0.0125 x 25)
  fallback stop          = 2 x ATR(14) price distance; qty = risk / stop_distance

Because both risk and cap scale with realized equity (and cap = 31.25% of equity
< equity always), notional can never exceed equity and the account decays/grows
geometrically -> no static-cap over-leverage. This run VERIFIES that empirically.

Full 9x3x5 matrix, 70/30 IS/OOS. Reports per combo IS/OOS trade count + win rate +
rigor R:R (avg-win-R / |avg-loss-R|) + Edge Score (win_dec x R:R - 1), flags <30,
and checks liquidation / notional>equity (expected: zero).
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from scripts.regenerate_app_data import (
    STRATEGY_FACTORIES, SYMBOLS, TIMEFRAMES, MIN_SAMPLE,
    add_r, retag_session, session_month_rows, walk_forward,
)

REPORTS = Path("reports")
CAPITAL = 100000.0
RISK_PCT_EQUITY = 0.0025      # 0.25% of equity = 5% of MCPT (MCPT = 5% of equity)
NOTIONAL_CAP_PCT = 0.0125     # x leverage 25 = 0.3125 x equity = 6.25 x MCPT
LEVERAGE = 25.0


def run_combo(strat, factory, sym, tf, sc, ev):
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
    )
    df = pd.DataFrame(eng.run())
    floor = sum(1 for s in eng.skipped_entries if s.get("reason") == "equity_floor_breached")
    return df, bool(eng.liquidated), floor


def side(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, win=None, awr=None, alr=None, rr=None, edge=None, insuff=True)
    wins = sub[sub["pnl_net_all"] > 0]; losses = sub[sub["pnl_net_all"] <= 0]
    win_dec = len(wins) / n
    awr = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    alr = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = (awr / abs(alr)) if alr != 0 else float("inf")
    edge = float("inf") if rr == float("inf") else (win_dec * rr - 1)
    return dict(n=n, win=win_dec * 100, awr=awr, alr=alr, rr=rr, edge=edge, insuff=n < MIN_SAMPLE)


def main():
    sc = load_sessions_config(); ev = load_events_config()
    rows = []; frames = []
    print(f"{'strategy':30} {'sym':7} {'tf':4} {'IS_n':>6} {'OOS_n':>6} {'liq':>4} {'ovr':>5}", flush=True)
    for strat, factory in STRATEGY_FACTORIES.items():
        for sym in SYMBOLS:
            for tf in TIMEFRAMES:
                res = run_combo(strat, factory, sym, tf, sc, ev)
                if res is None:
                    continue
                df, liq, floor = res
                if df.empty:
                    continue
                if "strategy" not in df.columns:
                    df["strategy"] = strat
                rdf, _ = add_r(df)
                if rdf.empty:
                    continue
                over = int((rdf["notional"] > rdf["equity_at_entry"]).sum())
                mi = side(rdf[rdf["is_oos"] == "IS"]); mo = side(rdf[rdf["is_oos"] == "OOS"])
                rows.append(dict(strategy=strat, symbol=sym, timeframe=tf,
                                 is_n=mi["n"], is_win=mi["win"], is_rr=mi["rr"], is_edge=mi["edge"], is_insuff=mi["insuff"],
                                 oos_n=mo["n"], oos_win=mo["win"], oos_rr=mo["rr"], oos_edge=mo["edge"], oos_insuff=mo["insuff"],
                                 liquidated=liq, equity_floor_skips=floor, trades_over_equity=over))
                frames.append(rdf)
                print(f"{strat:30} {sym:7} {tf:4} {mi['n']:>6} {mo['n']:>6} "
                      f"{('Y' if liq else '-'):>4} {over:>5}", flush=True)

    rep = pd.DataFrame(rows)
    rep.to_csv(REPORTS / "matrix_capital100k_pctequity.csv", index=False)
    allt = retag_session(pd.concat(frames, ignore_index=True), sc)
    sm = session_month_rows(allt)
    sm["max_drawdown"] = (sm["max_drawdown"] / 100.0).round(4)   # /100 vs the $1,000 base
    sm.to_csv(REPORTS / "strategy_review_real_100k.csv", index=False)
    wf, _ = walk_forward(allt)
    wf.to_csv(REPORTS / "walk_forward_combo_100k.csv", index=False)
    print(f"\nwrote matrix_capital100k_pctequity.csv ({len(rep)} combos) + "
          f"strategy_review_real_100k.csv ({len(sm)} rows) + walk_forward_combo_100k.csv", flush=True)
    print(f"GATE  liquidations={int(rep['liquidated'].sum())}  "
          f"combos_notional>equity={int((rep['trades_over_equity']>0).sum())}  "
          f"total_notional>equity_trades={int(rep['trades_over_equity'].sum())}", flush=True)


if __name__ == "__main__":
    main()
