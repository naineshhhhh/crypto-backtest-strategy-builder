"""
Variant re-run (2026-07-12): fib_extension_breakout_v2_1618 -- single whole-position
target at the 1.618 extension (vs the v1 1.272). Same OC/TC-2% / R-5%-of-TC model,
$100k, OOS equity-reset ON -- identical to strategies 10-13's existing run. Scope: the
strategy's ruled BTC/ETH/SOL x 5m/15m/1h (9 combos). Does NOT overwrite the v1 result.

Output: reports/matrix_fib_extension_v2_1618.csv (IS/OOS win% / R:R / Edge / n / <30 flag).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config
from src.strategies.strategy_11_fib_extension_breakout import FibExtensionBreakoutV2_1618
from scripts.regenerate_app_data import MIN_SAMPLE, add_r

REPORTS = Path("reports")
CAPITAL = 100000.0
RISK_PCT_EQUITY = 0.001       # 5% of TC (TC = 2% of equity)
NOTIONAL_CAP_PCT = 0.005      # x leverage 25 = 0.125 x equity = 6.25 x TC
LEVERAGE = 25.0
SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h"]


def run_combo(sym, tf, sc, ev):
    bars = load_candles(sym, tf, price_type="mark")
    if bars.empty:
        return None
    eng = BacktestEngine(
        strategy=FibExtensionBreakoutV2_1618(), bars=bars, symbol=sym, timeframe=tf,
        sessions_config=sc, events=ev,
        sizing_mode="percent_equity", risk_pct_equity=RISK_PCT_EQUITY,
        notional_cap_pct=NOTIONAL_CAP_PCT, leverage=LEVERAGE,
        atr_period=14, atr_mult=2.0, is_oos_split=0.7,
        initial_capital=CAPITAL, max_concurrent_positions=1,
        oos_equity_reset=True,
    )
    df = pd.DataFrame(eng.run())
    return df, bool(eng.liquidated)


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
    return dict(n=n, win=round(win_dec * 100, 2), rr=(float("inf") if rr == float("inf") else round(rr, 4)),
                edge=(float("inf") if edge == float("inf") else round(edge, 4)), insuff=n < MIN_SAMPLE)


def main():
    sc = load_sessions_config()
    ev = load_events_config()
    rows = []
    hdr = (f"{'symbol':7} {'tf':4} | {'IS_n':>5} {'IS_win%':>7} {'IS_RR':>6} {'IS_edge':>8} {'<30':>4} "
           f"| {'OOS_n':>5} {'OOS_win%':>8} {'OOS_RR':>6} {'OOS_edge':>8} {'<30':>4} | liq")
    print(hdr, flush=True)
    for sym in SYMBOLS:
        for tf in TIMEFRAMES:
            res = run_combo(sym, tf, sc, ev)
            if res is None:
                continue
            df, liq = res
            if df.empty:
                continue
            if "strategy" not in df.columns:
                df["strategy"] = "fib_extension_breakout_v2_1618"
            rdf, _ = add_r(df)
            mi = side(rdf[rdf["is_oos"] == "IS"])
            mo = side(rdf[rdf["is_oos"] == "OOS"])
            rows.append(dict(strategy="fib_extension_breakout_v2_1618", symbol=sym, timeframe=tf,
                             is_n=mi["n"], is_win=mi["win"], is_rr=mi["rr"], is_edge=mi["edge"], is_insuff=mi["insuff"],
                             oos_n=mo["n"], oos_win=mo["win"], oos_rr=mo["rr"], oos_edge=mo["edge"], oos_insuff=mo["insuff"],
                             liquidated=liq))
            print(f"{sym:7} {tf:4} | {mi['n']:>5} {str(mi['win']):>7} {str(mi['rr']):>6} {str(mi['edge']):>8} "
                  f"{('Y' if mi['insuff'] else '-'):>4} | {mo['n']:>5} {str(mo['win']):>8} {str(mo['rr']):>6} "
                  f"{str(mo['edge']):>8} {('Y' if mo['insuff'] else '-'):>4} | {'Y' if liq else '-'}", flush=True)

    rep = pd.DataFrame(rows)
    rep.to_csv(REPORTS / "matrix_fib_extension_v2_1618.csv", index=False)
    print(f"\nwrote reports/matrix_fib_extension_v2_1618.csv ({len(rep)} combos)  "
          f"liquidations={int(rep['liquidated'].sum())}", flush=True)


if __name__ == "__main__":
    main()
