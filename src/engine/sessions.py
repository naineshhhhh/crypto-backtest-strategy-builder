import calendar
from pathlib import Path

import yaml

DEFAULT_SESSIONS_PATH = Path("config/sessions.yaml")
DEFAULT_EVENTS_PATH = Path("config/events.yaml")


def load_sessions_config(path=DEFAULT_SESSIONS_PATH):
    with open(path) as f:
        return yaml.safe_load(f)


def load_events_config(path=DEFAULT_EVENTS_PATH):
    with open(path) as f:
        data = yaml.safe_load(f)
    return data.get("events", []) if data else []


def _minutes(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _time_in_window(minute_of_day, start, end):
    if start <= end:
        return start <= minute_of_day < end
    return minute_of_day >= start or minute_of_day < end


def sessions_for_timestamp(ts, sessions_config):
    minute_of_day = ts.hour * 60 + ts.minute
    active = [
        name for name, window in sessions_config.items()
        if _time_in_window(minute_of_day, _minutes(window["start_utc"]), _minutes(window["end_utc"]))
    ]
    return ",".join(active) if active else "none"


def is_event_day(date_str, events):
    return any(e.get("date") == date_str for e in events)


def month_start_end_flags(ts, start_days=3, end_days=3):
    is_start = ts.day <= start_days
    last_day = calendar.monthrange(ts.year, ts.month)[1]
    is_end = ts.day > last_day - end_days
    return is_start, is_end
