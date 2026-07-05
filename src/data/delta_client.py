import logging
import time

import requests

log = logging.getLogger(__name__)

BASE_URL = "https://api.india.delta.exchange"
CANDLES_PATH = "/v2/history/candles"

RESOLUTION_SECONDS = {
    "5s": 5,
    "1m": 60,
    "3m": 180,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "2h": 7200,
    "4h": 14400,
    "6h": 21600,
    "12h": 43200,
    "1d": 86400,
}

MAX_CANDLES_PER_REQUEST = 2000
MAX_RETRIES = 5
BACKOFF_BASE_SECONDS = 2
BACKOFF_MAX_SECONDS = 60
REQUEST_PAUSE_SECONDS = 0.25


def mark_symbol(symbol):
    return f"MARK:{symbol}"


def funding_symbol(symbol):
    return f"FUNDING:{symbol}"


def safe_dirname(symbol):
    return symbol.replace(":", "_")


def _get_with_retry(params, session=None):
    http = session or requests
    attempt = 0
    while True:
        try:
            resp = http.get(BASE_URL + CANDLES_PATH, params=params, timeout=30)
        except requests.exceptions.RequestException as exc:
            attempt += 1
            if attempt > MAX_RETRIES:
                raise RuntimeError(f"Network error after {MAX_RETRIES} retries: {params}") from exc
            wait = min(BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)), BACKOFF_MAX_SECONDS)
            log.warning("network error (%s), retry %d/%d after %.1fs (%s)", exc, attempt, MAX_RETRIES, wait, params)
            time.sleep(wait)
            continue

        if resp.status_code == 429:
            attempt += 1
            if attempt > MAX_RETRIES:
                raise RuntimeError(f"Rate limited after {MAX_RETRIES} retries: {params}")
            retry_after = resp.headers.get("Retry-After")
            wait = float(retry_after) if retry_after else min(
                BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)), BACKOFF_MAX_SECONDS
            )
            log.warning("429 rate limited, retry %d/%d after %.1fs (%s)", attempt, MAX_RETRIES, wait, params)
            time.sleep(wait)
            continue
        if resp.status_code >= 500:
            attempt += 1
            if attempt > MAX_RETRIES:
                resp.raise_for_status()
            wait = min(BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)), BACKOFF_MAX_SECONDS)
            log.warning("server error %d, retry %d/%d after %.1fs (%s)", resp.status_code, attempt, MAX_RETRIES, wait, params)
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()


def fetch_candles(symbol, resolution, start, end, session=None):
    if resolution not in RESOLUTION_SECONDS:
        raise ValueError(f"Unsupported resolution: {resolution}")
    params = {"symbol": symbol, "resolution": resolution, "start": start, "end": end}
    payload = _get_with_retry(params, session=session)
    if not payload.get("success"):
        raise RuntimeError(f"Delta API returned success=false for {params}: {payload}")
    rows = payload.get("result", [])
    rows = sorted(rows, key=lambda r: r["time"])
    for prev, cur in zip(rows, rows[1:]):
        if cur["time"] <= prev["time"]:
            raise RuntimeError(f"Non-monotonic timestamps in response for {params}")
    return rows


def fetch_candles_paginated(symbol, resolution, start, end, session=None):
    step_seconds = RESOLUTION_SECONDS[resolution]
    window_seconds = step_seconds * MAX_CANDLES_PER_REQUEST
    all_rows = []
    cursor = start
    while cursor < end:
        chunk_end = min(cursor + window_seconds, end)
        rows = fetch_candles(symbol, resolution, cursor, chunk_end, session=session)
        all_rows.extend(rows)
        time.sleep(REQUEST_PAUSE_SECONDS)
        cursor = chunk_end
    deduped = {}
    for row in all_rows:
        deduped[row["time"]] = row
    ordered = sorted(deduped.values(), key=lambda r: r["time"])
    return ordered


def fetch_mark_candles(symbol, resolution, start, end, session=None):
    return fetch_candles_paginated(mark_symbol(symbol), resolution, start, end, session=session)


def fetch_funding_history(symbol, resolution, start, end, session=None):
    return fetch_candles_paginated(funding_symbol(symbol), resolution, start, end, session=session)
