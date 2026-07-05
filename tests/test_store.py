from src.data import store


def make_rows(start, count, step=300):
    return [
        {"time": start + i * step, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}
        for i in range(count)
    ]


def test_write_candles_is_idempotent(tmp_path):
    rows = make_rows(1_700_000_000, 50)

    added_first = store.write_candles(rows, "BTCUSD", "5m", raw_dir=tmp_path)
    assert added_first == 50
    assert len(store.read_candles("BTCUSD", "5m", raw_dir=tmp_path)) == 50

    added_second = store.write_candles(rows, "BTCUSD", "5m", raw_dir=tmp_path)
    assert added_second == 0
    assert len(store.read_candles("BTCUSD", "5m", raw_dir=tmp_path)) == 50


def test_write_candles_appends_only_new_rows(tmp_path):
    store.write_candles(make_rows(1_700_000_000, 50), "BTCUSD", "5m", raw_dir=tmp_path)

    overlapping_and_new = make_rows(1_700_000_000 + 25 * 300, 50)
    added = store.write_candles(overlapping_and_new, "BTCUSD", "5m", raw_dir=tmp_path)
    assert added == 25

    df = store.read_candles("BTCUSD", "5m", raw_dir=tmp_path)
    assert len(df) == 75
    assert df["time"].is_monotonic_increasing
    assert not df["time"].duplicated().any()


def test_last_timestamp_none_when_nothing_stored(tmp_path):
    assert store.last_timestamp("BTCUSD", "5m", raw_dir=tmp_path) is None


def test_last_timestamp_returns_max(tmp_path):
    rows = make_rows(1_700_000_000, 10)
    store.write_candles(rows, "BTCUSD", "5m", raw_dir=tmp_path)
    assert store.last_timestamp("BTCUSD", "5m", raw_dir=tmp_path) == rows[-1]["time"]
