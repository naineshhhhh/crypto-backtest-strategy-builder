def apply_slippage(price, direction, side, slippage_bps):
    is_buy = (direction == "long" and side == "entry") or (direction == "short" and side == "exit")
    factor = slippage_bps / 10000.0
    return price * (1 + factor) if is_buy else price * (1 - factor)


def taker_fee(notional, fee_pct):
    return notional * fee_pct


def funding_cost(notional, funding_rate, direction):
    sign = 1.0 if direction == "long" else -1.0
    return sign * notional * funding_rate
