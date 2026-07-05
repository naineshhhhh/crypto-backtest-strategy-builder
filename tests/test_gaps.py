import pandas as pd

from src.data import store


def make_df(times):
    return pd.DataFrame({
        "time": times,
        "open": [1.0] * len(times),
        "high": [1.0] * len(times),
        "low": [1.0] * len(times),
        "close": [1.0] * len(times),
        "volume": [1.0] * len(times),
    })


def test_detect_gaps_finds_single_missing_candle():
    step = 300
    times = list(range(1_700_000_000, 1_700_000_000 + step * 10, step))
    times.pop(5)
    df = make_df(times)

    gaps = store.detect_gaps(df, "5m")

    assert len(gaps) == 1
    assert gaps[0]["missing_candles"] == 1
    assert gaps[0]["after"] == times[4]
    assert gaps[0]["before"] == times[5]


def test_detect_gaps_finds_multi_candle_gap():
    step = 300
    times = [1_700_000_000, 1_700_000_000 + step, 1_700_000_000 + step * 5]
    df = make_df(times)

    gaps = store.detect_gaps(df, "5m")

    assert len(gaps) == 1
    assert gaps[0]["missing_candles"] == 3


def test_detect_gaps_empty_when_contiguous():
    step = 300
    times = list(range(1_700_000_000, 1_700_000_000 + step * 10, step))
    df = make_df(times)

    assert store.detect_gaps(df, "5m") == []
