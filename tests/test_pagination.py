from src.data import delta_client


def test_pagination_covers_full_range_without_gaps_or_overlaps(monkeypatch):
    calls = []

    def fake_fetch_candles(symbol, resolution, start, end, session=None):
        calls.append((start, end))
        step = delta_client.RESOLUTION_SECONDS[resolution]
        rows = []
        t = start
        while t < end:
            rows.append({"time": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0})
            t += step
        return rows

    monkeypatch.setattr(delta_client, "fetch_candles", fake_fetch_candles)

    resolution = "5m"
    step = delta_client.RESOLUTION_SECONDS[resolution]
    start = 1_700_000_000
    end = start + step * 9000

    result = delta_client.fetch_candles_paginated("BTCUSD", resolution, start, end)

    max_window = step * delta_client.MAX_CANDLES_PER_REQUEST
    for chunk_start, chunk_end in calls:
        assert chunk_end - chunk_start <= max_window

    assert calls[0][0] == start
    for (_, prev_end), (cur_start, _) in zip(calls, calls[1:]):
        assert cur_start == prev_end
    assert calls[-1][1] == end

    times = [row["time"] for row in result]
    assert times == sorted(times)
    assert len(times) == len(set(times))
    assert len(result) == (end - start) // step


def test_pagination_single_window_when_range_is_small(monkeypatch):
    calls = []

    def fake_fetch_candles(symbol, resolution, start, end, session=None):
        calls.append((start, end))
        return [{"time": start, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}]

    monkeypatch.setattr(delta_client, "fetch_candles", fake_fetch_candles)

    result = delta_client.fetch_candles_paginated("BTCUSD", "1h", 1_700_000_000, 1_700_003_600)

    assert len(calls) == 1
    assert len(result) == 1
