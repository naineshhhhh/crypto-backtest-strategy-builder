"""
ACTIVE SIZING LENS (2026-07-12): OC/TC-2% / R-5%-of-TC, $100k. REPLACES the MCPT/
SL-0.25% lens (now retired, like the $1k and $10k-static lenses before it). Scope is
narrowed to the four new Fibonacci/structure strategies 10-13 ONLY -- strategies 1-9 are
not run here (their code/data remain in the repo, just not surfaced).

  Overall Capital (OC)   = 100,000
  Trading Capital (TC)   = 2% of CURRENT realized equity        (recomputed each entry)
  risk per trade         = 5% of TC   = 0.10% of equity (~$100)  -> risk_pct_equity = 0.001
  notional cap           = 6.25 x TC  = 0.125 x equity           -> notional_cap_pct 0.005 x lev 25
  fallback stop          = 2 x ATR(14); effective stop = tighter-of(native, fallback)
  IS/OOS                 = 70/30 chronological, OOS EQUITY RESET ON (OOS starts fresh
                           at $100k, does not inherit IS's decayed/compounded balance)

Standalone script: passes engine constructor params only; does NOT mutate config/backtest.yaml
or engine sizing defaults. (Uses the additive, default-off engine flag `oos_equity_reset`.)

Per-strategy scope (per finalized rulings, specs/strategy_1[0-3]_spec.md §8):
  10/11/12  BTC/ETH/SOL x 5m/15m/1h        13  BTC/ETH/SOL x 15m only

Outputs: reports/matrix_capital100k_tc2.csv, reports/strategy_review_real_tc2.csv,
reports/walk_forward_combo_tc2.csv. (Part 3 wires the canonical app CSVs from these.)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from src.strategies.strategy_10_fib_retracement_continuation import FibRetracementContinuation
from src.strategies.strategy_11_fib_extension_breakout import FibExtensionBreakout
from src.strategies.strategy_12_fib_confluence_reversal import FibConfluenceReversal
from src.strategies.strategy_13_inside_candle_breakout_15m import InsideCandleBreakout15m
from scripts.regenerate_app_data import (
    MIN_SAMPLE, add_r, retag_session, session_month_rows, walk_forward,
)

REPORTS = Path("reports")
CAPITAL = 100000.0
RISK_PCT_EQUITY = 0.001       # 5% of TC (TC = 2% of equity) = 0.10% of equity
NOTIONAL_CAP_PCT = 0.005      # x leverage 25 = 0.125 x equity = 6.25 x TC
LEVERAGE = 25.0

SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]

# name -> (factory, timeframes). Strategy 13 is 15m-only baseline (ruling #1).
STRATEGY_SCOPE = {
    "fib_retracement_continuation": (FibRetracementContinuation, ["5m", "15m", "1h"]),
    "fib_extension_breakout": (FibExtensionBreakout, ["5m", "15m", "1h"]),
    "fib_confluence_reversal": (FibConfluenceReversal, ["5m", "15m", "1h"]),
    "inside_candle_breakout_15m": (InsideCandleBreakout15m, ["15m"]),
}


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
    df = pd.DataFrame(eng.run())
    floor = sum(1 for s in eng.skipped_entries if s.get("reason") == "equity_floor_breached")
    return df, bool(eng.liquidated), floor


def side(sub):
    n = len(sub)
    if n == 0:
        return dict(n=0, win=None, rr=None, edge=None, insuff=True)
    wins = sub[sub["pnl_net_all"] > 0]
    losses = sub[sub["pnl_net_all"] <= 0]
    win_dec = len(wins) / n
    awr = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    alr = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = (awr / abs(alr)) if alr != 0 else float("inf")
    edge = float("inf") if rr == float("inf") else (win_dec * rr - 1)
    return dict(n=n, win=win_dec * 100, rr=rr, edge=edge, insuff=n < MIN_SAMPLE)


def main():
    sc = load_sessions_config()
    ev = load_events_config()
    rows, frames = [], []
    print(f"{'strategy':32} {'sym':7} {'tf':4} {'IS_n':>6} {'OOS_n':>6} {'liq':>4} {'ovr':>5}", flush=True)
    for strat, (factory, tfs) in STRATEGY_SCOPE.items():
        for sym in SYMBOLS:
            for tf in tfs:
                res = run_combo(factory, sym, tf, sc, ev)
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
                mi = side(rdf[rdf["is_oos"] == "IS"])
                mo = side(rdf[rdf["is_oos"] == "OOS"])
                rows.append(dict(strategy=strat, symbol=sym, timeframe=tf,
                                 is_n=mi["n"], is_win=mi["win"], is_rr=mi["rr"], is_edge=mi["edge"], is_insuff=mi["insuff"],
                                 oos_n=mo["n"], oos_win=mo["win"], oos_rr=mo["rr"], oos_edge=mo["edge"], oos_insuff=mo["insuff"],
                                 liquidated=liq, equity_floor_skips=floor, trades_over_equity=over))
                frames.append(rdf)
                print(f"{strat:32} {sym:7} {tf:4} {mi['n']:>6} {mo['n']:>6} "
                      f"{('Y' if liq else '-'):>4} {over:>5}", flush=True)

    rep = pd.DataFrame(rows)
    rep.to_csv(REPORTS / "matrix_capital100k_tc2.csv", index=False)
    allt = retag_session(pd.concat(frames, ignore_index=True), sc)
    sm = session_month_rows(allt)
    sm["max_drawdown"] = (sm["max_drawdown"] / 100.0).round(4)   # /100 vs the $1,000 base
    sm.to_csv(REPORTS / "strategy_review_real_tc2.csv", index=False)
    wf, _ = walk_forward(allt)
    wf.to_csv(REPORTS / "walk_forward_combo_tc2.csv", index=False)
    print(f"\nwrote matrix_capital100k_tc2.csv ({len(rep)} combos) + "
          f"strategy_review_real_tc2.csv ({len(sm)} rows) + walk_forward_combo_tc2.csv", flush=True)
    print(f"GATE  liquidations={int(rep['liquidated'].sum())}  "
          f"combos_notional>equity={int((rep['trades_over_equity']>0).sum())}  "
          f"total_notional>equity_trades={int(rep['trades_over_equity'].sum())}", flush=True)


if __name__ == "__main__":
    main()
