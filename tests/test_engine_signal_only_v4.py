"""Known-answer tests for the additive, default-OFF v4 'signal-only' flags:
`sizing_mode="notional_pct"` (notional-based, needs no stop) + `disable_fallback_stop`.

These lock the contract that the EXPERIMENTAL variant is opt-in only and the production
path (the three risk-based modes + the 2xATR fallback) is unchanged when the flags are off.
"""
import pytest

from src.engine import sizing


def test_default_path_unchanged_tighter_of_native_fallback():
    # disable_fallback_stop defaults False: 2xATR fallback applies, effective = TIGHTER of
    # {native, fallback}. native dist = 10, fallback dist = atr_mult(2) * 2 = 4 -> fallback.
    r = sizing.resolve_stop_and_size(100.0, "long", native_stop=90.0, atr_value=2.0,
                                     current_equity=100000.0, sizing_mode="fixed_scaled")
    assert r["source"] == "fallback"
    assert r["distance"] == 4.0


def test_disable_fallback_keeps_native_as_is():
    # with the fallback disabled, a native stop is used as-is (NOT tightened to 2xATR)
    r = sizing.resolve_stop_and_size(100.0, "long", native_stop=90.0, atr_value=2.0,
                                     current_equity=100000.0, sizing_mode="notional_pct",
                                     disable_fallback_stop=True)
    assert r["source"] == "native"
    assert r["distance"] == 10.0


def test_disable_fallback_no_native_is_stopless():
    # no native stop + fallback disabled => truly stopless (distance None, source "none")
    r = sizing.resolve_stop_and_size(100.0, "long", native_stop=None, atr_value=2.0,
                                     current_equity=100000.0, sizing_mode="notional_pct",
                                     notional_pct_of_equity=0.01, leverage=1.0,
                                     disable_fallback_stop=True)
    assert r["distance"] is None
    assert r["source"] == "none"
    # notional sizing: qty = notional_pct(0.01) * leverage(1) * equity(100k) / price(100) = 10
    assert r["qty"] == pytest.approx(10.0)
    assert r["notional_estimate"] == pytest.approx(1000.0)
    assert r["cap_binding"] is False


def test_risk_based_modes_still_require_a_stop():
    # PRODUCTION SAFETY: a risk-based mode can never become stopless — with no native stop
    # and the fallback disabled there is no distance, so sizing must refuse (Rule #1 holds
    # for every non-experimental mode).
    with pytest.raises(ValueError):
        sizing.resolve_stop_and_size(100.0, "long", native_stop=None, atr_value=2.0,
                                     current_equity=100000.0, sizing_mode="fixed_scaled",
                                     disable_fallback_stop=True)


def test_notional_pct_scales_with_equity_and_leverage():
    lo = sizing.resolve_stop_and_size(50.0, "short", None, 1.0, 100000.0,
                                      sizing_mode="notional_pct", notional_pct_of_equity=0.01,
                                      leverage=1.0, disable_fallback_stop=True)
    hi = sizing.resolve_stop_and_size(50.0, "short", None, 1.0, 200000.0,
                                      sizing_mode="notional_pct", notional_pct_of_equity=0.01,
                                      leverage=1.0, disable_fallback_stop=True)
    # equity doubled -> notional & qty double (recomputed each entry)
    assert hi["notional_estimate"] == pytest.approx(2 * lo["notional_estimate"])
    assert hi["qty"] == pytest.approx(2 * lo["qty"])
