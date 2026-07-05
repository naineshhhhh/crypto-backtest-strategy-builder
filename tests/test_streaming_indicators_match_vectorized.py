import numpy as np
import pandas as pd

from src.engine.indicators import atr_wilder, ema, rsi_wilder
from src.strategies.common import StreamingATR, StreamingEMA, StreamingRSI


def _synthetic_series(n=500, seed=7):
    rng = np.random.default_rng(seed)
    steps = rng.normal(0, 1.0, n)
    close = 100 + np.cumsum(steps)
    high = close + rng.uniform(0.1, 2.0, n)
    low = close - rng.uniform(0.1, 2.0, n)
    return close, high, low


def test_streaming_ema_matches_vectorized():
    close, _, _ = _synthetic_series()
    vectorized = ema(pd.Series(close), 21).to_numpy()

    streaming = StreamingEMA(21)
    streamed = np.array([streaming.update(c) for c in close])

    assert np.allclose(streamed, vectorized)


def test_streaming_rsi_matches_vectorized():
    close, _, _ = _synthetic_series()
    vectorized = rsi_wilder(pd.Series(close), 14).to_numpy()

    streaming = StreamingRSI(14)
    streamed = np.array([streaming.update(c) for c in close])

    both_valid = ~np.isnan(vectorized) & ~np.isnan(streamed)
    assert both_valid.sum() > 0
    assert np.allclose(streamed[both_valid], vectorized[both_valid])
    assert np.isnan(streamed[~both_valid]).all() == np.isnan(vectorized[~both_valid]).all()


def test_streaming_atr_matches_vectorized():
    close, high, low = _synthetic_series()
    vectorized = atr_wilder(pd.Series(high), pd.Series(low), pd.Series(close), 14).to_numpy()

    streaming = StreamingATR(14)
    streamed = np.array([streaming.update(h, l, c) for h, l, c in zip(high, low, close)])

    both_valid = ~np.isnan(vectorized) & ~np.isnan(streamed)
    assert both_valid.sum() > 0
    assert np.allclose(streamed[both_valid], vectorized[both_valid])
