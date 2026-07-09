from pathlib import Path

import yaml

DEFAULT_BACKTEST_CONFIG_PATH = Path("config/backtest.yaml")

SIZING_MODES = ("fixed_static", "fixed_scaled", "percent_equity")


def load_backtest_config(path=DEFAULT_BACKTEST_CONFIG_PATH):
    with open(path) as f:
        return yaml.safe_load(f)


def resolve_stop_and_size(decision_price, direction, native_stop, atr_value, current_equity,
                           sizing_mode="fixed_scaled", risk_usd=50.0, risk_pct_equity=0.05,
                           notional_cap=6250.0, notional_cap_pct=0.25, leverage=25.0, atr_mult=2.0):
    if sizing_mode not in SIZING_MODES:
        raise ValueError(f"unknown sizing_mode: {sizing_mode}")

    fallback_distance = atr_mult * atr_value

    if native_stop is not None:
        native_distance = abs(decision_price - native_stop)
        if native_distance <= fallback_distance:
            distance = native_distance
            source = "native"
        else:
            distance = fallback_distance
            source = "fallback"
    else:
        distance = fallback_distance
        source = "fallback"

    if distance <= 0:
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
