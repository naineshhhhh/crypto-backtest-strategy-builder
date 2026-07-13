from pathlib import Path

import yaml

DEFAULT_BACKTEST_CONFIG_PATH = Path("config/backtest.yaml")

# "notional_pct" is an EXPERIMENTAL, opt-in-only mode (config/backtest_v4_signal_only.yaml):
# notional-based, not risk-based, so it needs no stop distance. Used together with
# disable_fallback_stop for the "exit only on the strategy's own signal" study. The three
# production modes and their code path are unchanged.
SIZING_MODES = ("fixed_static", "fixed_scaled", "percent_equity", "notional_pct")


def load_backtest_config(path=DEFAULT_BACKTEST_CONFIG_PATH):
    with open(path) as f:
        return yaml.safe_load(f)


def resolve_stop_and_size(decision_price, direction, native_stop, atr_value, current_equity,
                           sizing_mode="fixed_scaled", risk_usd=50.0, risk_pct_equity=0.05,
                           notional_cap=6250.0, notional_cap_pct=0.25, leverage=25.0, atr_mult=2.0,
                           notional_pct_of_equity=0.01, disable_fallback_stop=False):
    if sizing_mode not in SIZING_MODES:
        raise ValueError(f"unknown sizing_mode: {sizing_mode}")

    fallback_distance = atr_mult * atr_value

    # Resolve the stop distance & source. With disable_fallback_stop the 2xATR backstop is
    # NOT applied: a native stop (if any) is used as-is, otherwise there is NO stop at all
    # (distance=None) and the position can only exit on target/signal. The default path
    # (disable_fallback_stop=False) is byte-identical to before.
    if native_stop is not None:
        native_distance = abs(decision_price - native_stop)
        if disable_fallback_stop:
            distance, source = native_distance, "native"
        elif native_distance <= fallback_distance:
            distance, source = native_distance, "native"
        else:
            distance, source = fallback_distance, "fallback"
    elif disable_fallback_stop:
        distance, source = None, "none"
    else:
        distance, source = fallback_distance, "fallback"

    # Notional-based sizing (no stop distance needed): TC = notional_pct_of_equity x equity,
    # posted at `leverage`x (v4 uses 1x -> full notional as margin).
    if sizing_mode == "notional_pct":
        notional = notional_pct_of_equity * leverage * current_equity
        qty = notional / decision_price
        return {
            "distance": distance,
            "source": source,
            "qty": qty,
            "notional_estimate": notional,
            "notional_cap": notional,
            "cap_binding": False,
            "equity_at_entry": current_equity,
        }

    if distance is None or distance <= 0:
        raise ValueError("stop distance must be positive")

    if sizing_mode == "fixed_static":
        risk_amount = risk_usd
        cap = notional_cap
    elif sizing_mode == "fixed_scaled":
        risk_amount = risk_usd
        cap = notional_cap_pct * leverage * current_equity
    else:
        risk_amount = risk_pct_equity * current_equity
        cap = notional_cap_pct * leverage * current_equity

    qty = risk_amount / distance
    notional_estimate = qty * decision_price
    cap_binding = bool(notional_estimate > cap)
    if cap_binding:
        qty = cap / decision_price
        notional_estimate = cap

    return {
        "distance": distance,
        "source": source,
        "qty": qty,
        "notional_estimate": notional_estimate,
        "notional_cap": cap,
        "cap_binding": cap_binding,
        "equity_at_entry": current_equity,
    }
