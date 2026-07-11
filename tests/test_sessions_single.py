import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.engine.sessions import load_sessions_config, session_for_timestamp

CFG = load_sessions_config()


def sess(hh, mm=0):
    return session_for_timestamp(pd.Timestamp(f"2024-01-01T{hh:02d}:{mm:02d}:00Z"), CFG)


def test_single_windows():
    assert sess(23) == "Sydney"     # 22:00-06:00, Sydney only
    assert sess(7) == "Tokyo"       # 06:00-08:00, Tokyo only
    assert sess(10) == "London"     # 09:00-13:00, London only
    assert sess(20) == "NewYork"    # 16:00-22:00, NewYork only


def test_overlap_tiebreaks_pick_earlier_in_cycle():
    assert sess(2) == "Sydney"      # Sydney(22-06) & Tokyo(00-09) -> Sydney
    assert sess(8, 30) == "Tokyo"   # Tokyo(00-09) & London(08-16) -> Tokyo
    assert sess(14) == "London"     # London(08-16) & NewYork(13-22) -> London


def test_boundary_2200_flips_to_sydney():
    # NewYork ends 22:00 (exclusive); Sydney starts 22:00 (inclusive)
    assert sess(22) == "Sydney"


def test_never_returns_a_combined_label():
    for h in range(24):
        for m in (0, 15, 30, 45):
            assert "," not in sess(h, m)
