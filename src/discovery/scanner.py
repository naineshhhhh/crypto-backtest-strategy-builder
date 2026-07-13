"""Phase 9 — Pattern Discovery scanner (EXPLORATORY, not a strategy build).

Scans exported OHLCV CSVs for repeated structural patterns and measures what
happens in the next K bars as a forward-return DISTRIBUTION (not a trade). No
fees/slippage/sizing here — this is discovery, not backtesting.

Guarantees (see CLAUDE.md Non-Negotiable Rules):
- No lookahead: every pattern condition uses only information through bar N's
  close. Forward returns are close[N+K]/close[N] - 1, measured strictly on bars
  AFTER N.
- Gaps break sequences: contiguity is derived from timestamp spacing. Any anchor
  whose structural lookback OR forward K-window spans a missing-candle gap is
  excluded (never treated as a valid consecutive sequence).
- IS/OOS: 70/30 chronological split (config/backtest.yaml is_oos_split), by the
  anchor bar's position. A pattern is a candidate only if it fires >= 30 times in
  IS and its IS edge shows up with the SAME SIGN in OOS.

"Edge" = EXCESS forward return = pattern mean - unconditional (baseline) mean in
the same split, so a pattern must beat buy-and-hold drift, not merely reproduce it.
The IS/OOS same-sign test is applied to this excess.
"""
import numpy as np
import pandas as pd

from src.engine.indicators import atr_wilder
from src.engine.sessions import load_sessions_config, session_for_timestamp

TF_SECONDS = {"5m": 300, "15m": 900}
K_LIST = [1, 3, 5, 10]
IS_OOS_SPLIT = 0.70          # config/backtest.yaml is_oos_split
MIN_IS_SAMPLE = 30           # CLAUDE.md Rule 4

ATR_PERIOD = 14
VOL_REGIME_WINDOW = 500      # trailing bars for causal ATR percentile regime
VOL_BASE_WINDOW = 20         # trailing bars for volume baseline

SESSIONS = ["Sydney", "Tokyo", "London", "NewYork"]


# --------------------------------------------------------------------------- #
# Loading + features
# --------------------------------------------------------------------------- #
def load_series(symbol, timeframe, csv_dir="data/csv_exports"):
    path = f"{csv_dir}/{symbol}_{timeframe}.csv"
    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.set_index("timestamp").sort_index()
    return df


def _session_lookup(index, sessions_config):
    # Map by minute-of-day (<=288 distinct values) to avoid calling the resolver
    # per row; reuses the repo's existing single-label session definition.
    minute = index.hour * 60 + index.minute
    cache = {}
    for m in np.unique(minute):
        ts = pd.Timestamp("2020-01-01", tz="UTC") + pd.Timedelta(minutes=int(m))
        cache[m] = session_for_timestamp(ts, sessions_config)
    return pd.Series([cache[m] for m in minute], index=index)


def add_features(df, sessions_config):
    f = df.copy()
    c, h, l, o, v = f["close"], f["high"], f["low"], f["open"], f["volume"]

    f["up"] = c > c.shift(1)
    f["down"] = c < c.shift(1)
    f["inside"] = (h <= h.shift(1)) & (l >= l.shift(1))
    f["outside"] = (h > h.shift(1)) & (l < l.shift(1))

    atr = atr_wilder(h, l, c, ATR_PERIOD)
    q_hi = atr.rolling(VOL_REGIME_WINDOW, min_periods=VOL_REGIME_WINDOW).quantile(0.80)
    q_lo = atr.rolling(VOL_REGIME_WINDOW, min_periods=VOL_REGIME_WINDOW).quantile(0.20)
    f["high_vol"] = (atr >= q_hi) & q_hi.notna()
    f["low_vol"] = (atr <= q_lo) & q_lo.notna()

    vol_base = v.rolling(VOL_BASE_WINDOW, min_periods=VOL_BASE_WINDOW).mean().shift(1)
    f["vol_ratio"] = v / vol_base
    f["bull"] = c > o
    f["bear"] = c < o

    f["session"] = _session_lookup(f.index, sessions_config)
    return f


# --------------------------------------------------------------------------- #
# Pattern definitions.  Each mask uses ONLY bars <= N.  `lookback` = number of
# bars the structural sequence spans (for the gap-contiguity check).
# --------------------------------------------------------------------------- #
def _b(series):
    return series.fillna(False).to_numpy(dtype=bool)


def pattern_masks(f):
    up, down = f["up"], f["down"]
    inside, outside = f["inside"], f["outside"]
    high_vol, low_vol = f["high_vol"], f["low_vol"]
    ratio = f["vol_ratio"]
    bull, bear = f["bull"], f["bear"]
    sess = f["session"]

    pats = {
        # name: (family, description, mask, lookback_bars)
        "run_up_3": ("candles_run", "3 consecutive higher closes (up-run)",
                     _b(up & up.shift(1) & up.shift(2)), 4),
        "run_down_3": ("candles_run", "3 consecutive lower closes (down-run)",
                       _b(down & down.shift(1) & down.shift(2)), 4),
        "inside_bar": ("inside", "single inside bar (range contracts vs prior bar)",
                       _b(inside), 2),
        "inside_bar_2": ("inside", "two consecutive inside bars (compression chain)",
                         _b(inside & inside.shift(1)), 3),
        "outside_bar": ("outside", "single outside bar (engulfs prior bar's range)",
                        _b(outside), 2),
        "vol_expansion": ("vol_regime", "ATR crosses into top-20% regime (expansion)",
                          _b(high_vol & ~high_vol.shift(1).fillna(False)), 2),
        "vol_compression": ("vol_regime", "ATR crosses into bottom-20% regime (compression)",
                            _b(low_vol & ~low_vol.shift(1).fillna(False)), 2),
        "vol_spike_2x": ("volume", "volume >= 2x trailing-20 baseline",
                         _b(ratio >= 2.0), 1),
        "vol_spike_3x": ("volume", "volume >= 3x trailing-20 baseline",
                         _b(ratio >= 3.0), 1),
        "vol_spike_up_2x": ("volume", "volume >= 2x baseline AND bullish candle",
                            _b((ratio >= 2.0) & bull), 1),
        "vol_spike_down_2x": ("volume", "volume >= 2x baseline AND bearish candle",
                              _b((ratio >= 2.0) & bear), 1),
    }
    for s in SESSIONS:
        pats[f"open_{s}"] = ("session", f"first bar of the {s} session (session open)",
                             _b((sess == s) & (sess.shift(1) != s)), 2)
    return pats


# --------------------------------------------------------------------------- #
# Gap-aware contiguity via cumulative count of non-contiguous steps.
# --------------------------------------------------------------------------- #
def contiguity_cumsum(index, step_seconds):
    # tz_localize(None) keeps UTC wall-clock (index is UTC) and avoids numpy's
    # tz-stripping warning; only step DIFFERENCES matter here anyway.
    t = index.tz_localize(None).to_numpy().astype("datetime64[s]").astype("int64")
    step_ok = np.empty(len(t), dtype=bool)
    step_ok[0] = True
    step_ok[1:] = np.diff(t) == step_seconds
    # cum[i] = number of broken steps in (0..i]; a window (a, b] is contiguous
    # iff cum[b] - cum[a] == 0.
    return np.cumsum(~step_ok).astype(np.int64)


def lookback_gapfree(cum, anchors, lookback_bars):
    # bars [N-lookback+1 .. N] contiguous <=> no broken step in (N-lookback+1 .. N]
    a = anchors - (lookback_bars - 1)
    ok = a >= 0
    res = np.zeros(len(anchors), dtype=bool)
    res[ok] = (cum[anchors[ok]] - cum[a[ok]]) == 0
    return res


def forward_gapfree(cum, anchors, k, n):
    # bars [N+1 .. N+K] contiguous and in range
    end = anchors + k
    ok = end < n
    res = np.zeros(len(anchors), dtype=bool)
    res[ok] = (cum[end[ok]] - cum[anchors[ok]]) == 0
    return res


# --------------------------------------------------------------------------- #
# Scanning
# --------------------------------------------------------------------------- #
def _dist(returns):
    return {
        "n": int(returns.size),
        "mean": float(np.mean(returns)) if returns.size else float("nan"),
        "median": float(np.median(returns)) if returns.size else float("nan"),
        "hit": float(np.mean(returns > 0)) if returns.size else float("nan"),
        "std": float(np.std(returns, ddof=1)) if returns.size > 1 else float("nan"),
    }


def scan_series(symbol, timeframe, sessions_config, csv_dir="data/csv_exports"):
    df = load_series(symbol, timeframe, csv_dir)
    f = add_features(df, sessions_config)
    n = len(f)
    close = f["close"].to_numpy(dtype=float)
    cum = contiguity_cumsum(f.index, TF_SECONDS[timeframe])
    split_idx = int(n * IS_OOS_SPLIT)

    # Forward returns and their gap-valid masks, per horizon.
    fwd = {}
    fwd_ok = {}
    all_idx = np.arange(n)
    for k in K_LIST:
        r = np.full(n, np.nan)
        r[: n - k] = close[k:] / close[: n - k] - 1.0
        fwd[k] = r
        fwd_ok[k] = forward_gapfree(cum, all_idx, k, n)

    # Baseline (unconditional) forward-return mean per split per horizon.
    baseline = {"IS": {}, "OOS": {}}
    for k in K_LIST:
        valid = fwd_ok[k]
        is_mask = valid & (all_idx < split_idx)
        oos_mask = valid & (all_idx >= split_idx)
        baseline["IS"][k] = float(np.mean(fwd[k][is_mask])) if is_mask.any() else float("nan")
        baseline["OOS"][k] = float(np.mean(fwd[k][oos_mask])) if oos_mask.any() else float("nan")

    results = []
    for name, (family, desc, mask, lookback) in pattern_masks(f).items():
        anchors = np.where(mask & lookback_gapfree(cum, np.arange(n), lookback))[0]
        is_anchors = anchors[anchors < split_idx]
        oos_anchors = anchors[anchors >= split_idx]

        rec = {
            "symbol": symbol, "timeframe": timeframe, "pattern": name,
            "family": family, "description": desc,
            "is_occurrences": int(is_anchors.size), "oos_occurrences": int(oos_anchors.size),
            "horizons": {},
        }
        for k in K_LIST:
            ia = is_anchors[fwd_ok[k][is_anchors]]
            oa = oos_anchors[fwd_ok[k][oos_anchors]]
            is_d = _dist(fwd[k][ia])
            oos_d = _dist(fwd[k][oa])
            is_excess = is_d["mean"] - baseline["IS"][k]
            oos_excess = oos_d["mean"] - baseline["OOS"][k]
            tstat = (is_excess / (is_d["std"] / np.sqrt(is_d["n"]))
                     if is_d["n"] > 1 and is_d["std"] and not np.isnan(is_d["std"]) else float("nan"))
            rec["horizons"][k] = {
                "is": is_d, "oos": oos_d,
                "is_base": baseline["IS"][k], "oos_base": baseline["OOS"][k],
                "is_excess": is_excess, "oos_excess": oos_excess,
                "tstat": float(tstat),
            }
        results.append(rec)
    return results


# --------------------------------------------------------------------------- #
# Candidate selection
# --------------------------------------------------------------------------- #
def _agree(hz):
    """IS and OOS excess agree in sign, with BOTH samples >= MIN_IS_SAMPLE
    (Rule 4 applies to the OOS directional claim too)."""
    ie, oe = hz["is_excess"], hz["oos_excess"]
    return (hz["is"]["n"] >= MIN_IS_SAMPLE and hz["oos"]["n"] >= MIN_IS_SAMPLE
            and not np.isnan(ie) and not np.isnan(oe)
            and ie != 0 and oe != 0 and np.sign(ie) == np.sign(oe))


def evaluate(rec):
    """Attach survival verdict.

    NOTE on strictness: a bare "same sign at >=1 of 4 horizons" test passes ~94%
    of the time by chance (each horizon is ~a coin flip), so it is no filter at all.
    We instead (a) pick the horizon with the largest |IS excess| using IS DATA ONLY
    (no OOS peeking), (b) require the IS and OOS excess to agree in sign there, and
    (c) require OOS n>=30 as well. `robustness` = how many of the 4 horizons agree,
    used as the primary rank so coin-flip single-horizon agreers sink to the bottom.
    """
    # horizons usable in IS (>=30 IS occurrences with a valid forward window)
    is_ok = [k for k in K_LIST if rec["horizons"][k]["is"]["n"] >= MIN_IS_SAMPLE
             and not np.isnan(rec["horizons"][k]["is_excess"])]
    surviving = [k for k in K_LIST if _agree(rec["horizons"][k])]
    rec["surviving_horizons"] = surviving
    rec["robustness"] = len(surviving)

    if rec["is_occurrences"] < MIN_IS_SAMPLE or not is_ok:
        rec["verdict"] = "INSUFFICIENT_SAMPLE"
        rec["best_k"] = None
        rec["score"] = 0.0
        return rec

    # best horizon chosen on IS magnitude only
    best_k = max(is_ok, key=lambda k: abs(rec["horizons"][k]["is_excess"]))
    rec["best_k"] = best_k
    if _agree(rec["horizons"][best_k]):
        rec["verdict"] = "CANDIDATE"
        rec["score"] = len(surviving) + min(abs(rec["horizons"][best_k]["is_excess"]) * 1e4, 0.99) / 1.0
    else:
        rec["verdict"] = "NO_OOS_CONFIRM"
        rec["score"] = 0.0
    return rec


def scan_all(csv_dir="data/csv_exports"):
    sessions_config = load_sessions_config()
    symbols = ["BTCUSD", "ETHUSD", "SOLUSD"]
    timeframes = ["5m", "15m"]
    out = []
    for s in symbols:
        for tf in timeframes:
            for rec in scan_series(s, tf, sessions_config, csv_dir):
                out.append(evaluate(rec))
    return out
