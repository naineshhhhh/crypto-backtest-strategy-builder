import numpy as np
import pandas as pd


def ema(series, length):
    return series.ewm(span=length, adjust=False).mean()


def wilder_rma(series, period):
    values = series.to_numpy(dtype=float)
    n = len(values)
    rma = np.full(n, np.nan)

    valid_start = None
    for idx in range(n):
        if not np.isnan(values[idx]):
            valid_start = idx
            break
    if valid_start is None or n - valid_start < period:
        return pd.Series(rma, index=series.index)

    seed_idx = valid_start + period - 1
    rma[seed_idx] = np.mean(values[valid_start:valid_start + period])
    for i in range(seed_idx + 1, n):
        rma[i] = (rma[i - 1] * (period - 1) + values[i]) / period
    return pd.Series(rma, index=series.index)


def atr_wilder(high, low, close, period=14):
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    tr.iloc[0] = high.iloc[0] - low.iloc[0]
    return wilder_rma(tr, period)


def rsi_wilder(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = wilder_rma(gain, period)
    avg_loss = wilder_rma(loss, period)

    rsi = pd.Series(np.nan, index=close.index)
    valid = avg_gain.notna() & avg_loss.notna()
    both_zero = valid & (avg_gain == 0) & (avg_loss == 0)
    loss_zero_gain_pos = valid & (avg_loss == 0) & (avg_gain > 0)
    normal = valid & ~both_zero & ~loss_zero_gain_pos

    rsi[normal] = 100 - (100 / (1 + (avg_gain[normal] / avg_loss[normal])))
    rsi[both_zero] = 50.0
    rsi[loss_zero_gain_pos] = 100.0
    return rsi
