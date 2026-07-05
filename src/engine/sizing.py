def resolve_stop_and_size(decision_price, direction, native_stop, atr_value, risk_usd=50.0, notional_cap=6250.0, atr_mult=2.0):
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

    qty = risk_usd / distance
    notional_estimate = qty * decision_price
    if notional_estimate > notional_cap:
        qty = notional_cap / decision_price
        notional_estimate = notional_cap

    return {"distance": distance, "source": source, "qty": qty, "notional_estimate": notional_estimate}
