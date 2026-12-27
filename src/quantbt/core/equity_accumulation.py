"""Binary64 posting arithmetic shared by chronological simulation kernels."""


def post_equity(balance, residual, delta):
    """TwoSum and renormalization, matching quantbt_engine::chronology."""
    total = balance + delta
    part = total - balance
    error = (balance - (total - part)) + (delta - part)
    correction = error + residual
    value = total + correction
    low = value - total
    return value, (total - (value - low)) + (correction - low)


def post_fill(balance, residual, pnl, fee, ordered):
    if not ordered:
        return balance + (pnl - fee), 0.0
    balance, residual = post_equity(balance, residual, pnl)
    return post_equity(balance, residual, -fee)
