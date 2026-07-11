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


# Session priority = the daily trading cycle. On a genuine overlap where two
# windows are simultaneously active at the ENTRY timestamp, the earlier session
# in this order wins as the tiebreak (Sydney before Tokyo, London before NewYork).
# This makes the tag a single, deterministic FACT about the trade's entry — never
# inferred from exit or from where most of the trade's lifetime occurred.
SESSION_PRIORITY = ["Sydney", "Tokyo", "London", "NewYork"]


def session_for_timestamp(ts, sessions_config):
    """Single session label from the ENTRY timestamp only.

    Returns exactly one session name (not overlap-joined). When the entry minute
    falls in an overlap of two windows, the earlier session in SESSION_PRIORITY
    (the daily cycle Sydney->Tokyo->London->NewYork) is chosen. Any sessions in
    the config not present in SESSION_PRIORITY are considered after the known four,
    in config order, so unusual configs still resolve deterministically.
    """
    minute_of_day = ts.hour * 60 + ts.minute
    order = ([s for s in SESSION_PRIORITY if s in sessions_config] +
             [s for s in sessions_config if s not in SESSION_PRIORITY])
    for name in order:
        window = sessions_config[name]
        if _time_in_window(minute_of_day, _minutes(window["start_utc"]), _minutes(window["end_utc"])):
            return name
    return "none"


def is_event_day(date_str, events):
    return any(e.get("date") == date_str for e in events)


def month_start_end_flags(ts, start_days=3, end_days=3):
    is_start = ts.day <= start_days
    last_day = calendar.monthrange(ts.year, ts.month)[1]
    is_end = ts.day > last_day - end_days
    return is_start, is_end
