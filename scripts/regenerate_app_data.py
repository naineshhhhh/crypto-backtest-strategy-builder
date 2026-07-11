import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from src.data.loader import load_candles
from src.engine.backtest import BacktestEngine
from src.engine.sessions import load_events_config, load_sessions_config, session_for_timestamp
from src.strategies.strategy_01_btc_bot import BtcBotRafaelZioni
from src.strategies.strategy_02_macd_custom import MacdCustomChrisMoody
from src.strategies.strategy_03_megalodon import MegalodonFibOscillator
from src.strategies.strategy_04_smc_luxalgo import SmartMoneyConceptsSwing
from src.strategies.strategy_05_supertrend import Supertrend
from src.strategies.strategy_06_dynamic_rr import DynamicRRSignalGenerator
from src.strategies.strategy_07_squeeze_momentum import SqueezeMomentumLazyBear
from src.strategies.strategy_08_williams_vixfix import WilliamsVixFix
from src.strategies.strategy_09_sma_20_200_trend import Sma20_200Trend

REPORTS_DIR = Path("reports")
SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD"]
TIMEFRAMES = ["5m", "15m", "1h", "4h", "1d"]
MIN_SAMPLE = 30
TRAIN_MONTHS = 6
TEST_MONTHS = 2
START_CAPITAL = 1000.0

STRATEGY_FACTORIES = {
    "btc_bot_rafaelzioni": BtcBotRafaelZioni,
    "macd_custom_chrismoody": MacdCustomChrisMoody,
    "megalodon": MegalodonFibOscillator,
    "smart_money_concepts_luxalgo": SmartMoneyConceptsSwing,
    "supertrend": Supertrend,
    "dynamic_rr_btc15m": DynamicRRSignalGenerator,
    "squeeze_momentum_lazybear": SqueezeMomentumLazyBear,
    "williams_vix_fix": WilliamsVixFix,
    # baseline variant only (Pine defaults: trend_pullback + opposing_candle)
    "sma_20_200_trend": Sma20_200Trend,
}

REUSE = {
    "dynamic_rr_btc15m": REPORTS_DIR / "trades_dynamic_rr_btc15m_fixed_scaled.parquet",
    "smart_money_concepts_luxalgo": REPORTS_DIR / "trades_smart_money_concepts_luxalgo_fixed_scaled.parquet",
}

# Per-strategy symbol/timeframe restriction (default = all SYMBOLS x TIMEFRAMES).
# strategy_09's take-profit is in raw price points (not %/ATR) -> not comparable
# across symbols, so T1 is BTCUSD-only at 5m/15m/1h (per specs/strategy_09_spec.md).
RESTRICT = {
    "sma_20_200_trend": {"symbols": ("BTCUSD",), "timeframes": ("5m", "15m", "1h")},
}


def persist_path(strat):
    return REPORTS_DIR / f"trades_{strat}_fixed_scaled.parquet"


def get_strategy_trades(strat, factory, sessions_config, events):
    pp = persist_path(strat)
    if strat in REUSE and REUSE[strat].exists():
        df = pd.read_parquet(REUSE[strat])
        print(f"{strat:32s} reused {REUSE[strat].name} trades={len(df)}", flush=True)
        return df
    if pp.exists():
        df = pd.read_parquet(pp)
        print(f"{strat:32s} reused persisted {pp.name} trades={len(df)}", flush=True)
        return df
    allow = RESTRICT.get(strat)
    frames = []
    for symbol in SYMBOLS:
        for timeframe in TIMEFRAMES:
            if allow and (symbol not in allow["symbols"] or timeframe not in allow["timeframes"]):
                continue
            t0 = time.time()
            bars = load_candles(symbol, timeframe, price_type="mark")
            if bars.empty:
                continue
            engine = BacktestEngine(
                strategy=factory(), bars=bars, symbol=symbol, timeframe=timeframe,
                sessions_config=sessions_config, events=events,
                sizing_mode="fixed_scaled", max_concurrent_positions=1,
            )
            frames.append(pd.DataFrame(engine.run()))
            print(f"{strat:32s} {symbol:8s} {timeframe:4s} "
                  f"trades={len(frames[-1]):5d} {time.time() - t0:.2f}s", flush=True)
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not df.empty:
        df.to_parquet(pp)
        print(f"{strat:32s} PERSISTED {pp.name} trades={len(df)}", flush=True)
    return df


def retag_session(df, sessions_config):
    # Recompute the single-session label from ENTRY time (see session_for_timestamp).
    # Pure function of minute-of-day -> resolve each of the <=1440 distinct minutes once.
    ts = pd.to_datetime(df["entry_ts"], utc=True)
    mod = (ts.dt.hour * 60 + ts.dt.minute).to_numpy()
    lut = {m: session_for_timestamp(pd.Timestamp("2024-01-01") + pd.Timedelta(minutes=int(m)),
                                    sessions_config) for m in np.unique(mod)}
    out = df.copy()
    out["session"] = [lut[m] for m in mod]
    return out


def add_r(df):
    df = df.copy()
    df["risk_dollar"] = df["qty"] * (df["entry_px"] - df["stop"]).abs()
    dropped = int((df["risk_dollar"] <= 0).sum())
    df = df[df["risk_dollar"] > 0].copy()
    df["r_multiple"] = df["pnl_net_all"] / df["risk_dollar"]
    df["is_win"] = df["pnl_net_all"] > 0
    df["year_month"] = pd.to_datetime(df["entry_ts"], utc=True).dt.strftime("%Y-%m")
    df["is_oos"] = df["is_oos_flag"].map({False: "IS", True: "OOS"})
    df["pct_return"] = np.where(df["notional"].abs() > 0,
                                df["pnl_net_all"] / df["notional"] * 100.0, 0.0)
    return df, dropped


def slice_max_drawdown_pct(sub):
    s = sub.sort_values("exit_ts")
    cum = s["pnl_net_all"].cumsum().to_numpy()
    if len(cum) == 0:
        return 0.0
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    dd = peak - cum
    return round(-float(dd.max()) / START_CAPITAL * 100.0, 2)


def session_month_rows(rdf):
    rows = []
    grp = rdf.groupby(["strategy", "symbol", "timeframe", "session", "year_month", "is_oos"],
                      sort=False)
    for (strat, sym, tf, sess, ym, oos), sub in grp:
        n = len(sub)
        wins = sub[sub["is_win"]]
        losses = sub[~sub["is_win"]]
        rows.append({
            "strategy": strat, "symbol": sym, "timeframe": tf, "session": sess,
            "year_month": ym, "is_oos": oos,
            "trades": n,
            "net_pnl": round(float(sub["pnl_net_all"].sum()), 2),
            "avg_pct_return": round(float(sub["pct_return"].mean()), 4),
            "win_rate_pct": round(len(wins) / n * 100.0, 2),
            "max_drawdown": slice_max_drawdown_pct(sub),
            "n_wins": int(len(wins)),
            "n_losses": int(len(losses)),
            "sum_win_r": round(float(wins["r_multiple"].sum()), 6),
            "sum_loss_r": round(float(losses["r_multiple"].sum()), 6),
            "sum_r": round(float(sub["r_multiple"].sum()), 6),
        })
    return pd.DataFrame(rows)


def rigor_of(sub):
    n = len(sub)
    wins = sub[sub["is_win"]]
    losses = sub[~sub["is_win"]]
    avg_win_r = float(wins["r_multiple"].mean()) if len(wins) else 0.0
    avg_loss_r = float(losses["r_multiple"].mean()) if len(losses) else 0.0
    rr = avg_win_r / abs(avg_loss_r) if avg_loss_r != 0 else float("inf")
    breakeven = 1 / (1 + rr) * 100 if rr != float("inf") else 0.0
    return {
        "n": n,
        "win_rate_pct": round(len(wins) / n * 100.0, 2) if n else 0.0,
        "avg_win_r": round(avg_win_r, 4),
        "avg_loss_r": round(avg_loss_r, 4),
        "realized_rr": ("inf" if rr == float("inf") else round(rr, 4)),
        "breakeven_wr_pct": round(breakeven, 2),
        "expectancy_r": round(float(sub["r_multiple"].mean()), 4) if n else 0.0,
        "insufficient_sample": n < MIN_SAMPLE,
    }


def rigor_matrix(rdf):
    rows = []
    for (strat, sym, tf), combo in rdf.groupby(["strategy", "symbol", "timeframe"], sort=False):
        for sample, sub in [("ALL", combo), ("IS", combo[combo["is_oos"] == "IS"]),
                            ("OOS", combo[combo["is_oos"] == "OOS"])]:
            if len(sub) == 0:
                continue
            rows.append({"strategy": strat, "symbol": sym, "timeframe": tf,
                         "sample": sample, **rigor_of(sub)})
    return pd.DataFrame(rows, columns=["strategy", "symbol", "timeframe", "sample", "n",
                                       "win_rate_pct", "avg_win_r", "avg_loss_r", "realized_rr",
                                       "breakeven_wr_pct", "expectancy_r", "insufficient_sample"])


def build_windows(start, end):
    windows, cursor = [], start + pd.DateOffset(months=TRAIN_MONTHS)
    while cursor < end:
        windows.append((cursor, min(cursor + pd.DateOffset(months=TEST_MONTHS), end)))
        cursor = cursor + pd.DateOffset(months=TEST_MONTHS)
    return windows


def walk_forward(rdf):
    combo_rows, window_rows = [], []
    for (strat, sym, tf), combo in rdf.groupby(["strategy", "symbol", "timeframe"], sort=False):
        combo = combo.sort_values("entry_ts")
        ets = pd.to_datetime(combo["entry_ts"], utc=True)
        combo = combo.assign(_ets=ets)
        start, end = ets.min(), ets.max()
        windows = build_windows(start, end)
        contribs, n_pos, n_suf, n_pos_suf, total_n = [], 0, 0, 0, 0
        for i, (ws, we) in enumerate(windows):
            last = i == len(windows) - 1
            sl = combo[(combo["_ets"] >= ws) & (combo["_ets"] <= we)] if last \
                else combo[(combo["_ets"] >= ws) & (combo["_ets"] < we)]
            n = len(sl)
            exp_r = float(sl["r_multiple"].mean()) if n else 0.0
            sum_r = float(sl["r_multiple"].sum()) if n else 0.0
            suf = n >= MIN_SAMPLE
            contribs.append(sum_r)
            total_n += n
            if exp_r > 0:
                n_pos += 1
                if suf:
                    n_pos_suf += 1
            if suf:
                n_suf += 1
            window_rows.append({
                "strategy": strat, "symbol": sym, "timeframe": tf,
                "window_start": ws.date().isoformat(), "window_end": we.date().isoformat(),
                "n": n, "expectancy_r": round(exp_r, 4), "sufficient_sample": suf,
            })
        total_sum_r = sum(contribs)
        tail = (max(contribs) / total_sum_r) if total_sum_r != 0 and contribs else None
        combo_rows.append({
            "strategy": strat, "symbol": sym, "timeframe": tf,
            "n_trades": len(combo), "n_windows": len(windows),
            "n_windows_positive": n_pos, "n_windows_positive_sufficient": n_pos_suf,
            "n_windows_sufficient": n_suf,
            "aggregate_expectancy_r": round(total_sum_r / total_n, 4) if total_n else 0.0,
            "tail_window_share": (round(tail, 4) if tail is not None else None),
        })
    return pd.DataFrame(combo_rows), pd.DataFrame(window_rows)


def main():
    sessions_config = load_sessions_config()
    events = load_events_config()

    frames = []
    for strat, factory in STRATEGY_FACTORIES.items():
        df = get_strategy_trades(strat, factory, sessions_config, events)
        if df.empty:
            continue
        if "strategy" not in df.columns:
            df["strategy"] = strat
        # Single-session re-tag from entry_ts, then propagate the fix back into the
        # persisted parquet so every report (not just this app) inherits single sessions.
        before = df["session"].nunique()
        df = retag_session(df, sessions_config)
        df.to_parquet(persist_path(strat))
        print(f"{strat:32s} re-tagged session ({before} -> {df['session'].nunique()} labels), "
              f"parquet updated", flush=True)
        frames.append(df)

    allt = pd.concat(frames, ignore_index=True)
    rdf, dropped = add_r(allt)
    print(f"\ntotal trades={len(allt)} usable(r)={len(rdf)} dropped(risk<=0)={dropped}", flush=True)

    sm = session_month_rows(rdf)
    sm_path = REPORTS_DIR / "strategy_review_real.csv"
    sm.to_csv(sm_path, index=False)
    print(f"wrote {sm_path} ({len(sm)} session-month rows)", flush=True)

    rm = rigor_matrix(rdf)
    rm_path = REPORTS_DIR / "full_rigor_test_matrix.csv"
    rm.to_csv(rm_path, index=False)
    print(f"wrote {rm_path} ({len(rm)} combo x sample rows)", flush=True)

    wf_combo, wf_win = walk_forward(rdf)
    wf_path = REPORTS_DIR / "walk_forward_combo.csv"
    wf_combo.to_csv(wf_path, index=False)
    wfw_path = REPORTS_DIR / "walk_forward_windows.csv"
    wf_win.to_csv(wfw_path, index=False)
    print(f"wrote {wf_path} ({len(wf_combo)} combos) and {wfw_path} ({len(wf_win)} windows)",
          flush=True)
    print("\nDONE. Per-strategy session-month rows:", flush=True)
    print(sm.groupby("strategy").size(), flush=True)


if __name__ == "__main__":
    main()
