"""Stable weighted entry cost shared by committed inventory observers."""

import math

COST_POLICY = "weighted_entry_cost_remainder_v1"


def updated_entry_basis(before, basis, added, price, after):
    """Preserve identical prices exactly, including nonbinary lot quantities."""
    if before == 0.0:
        return price
    return basis + (price - basis) * (abs(added) / abs(after))


def entry_remainder(before, basis, remainder, added, price, new_basis):
    """Entry cost omitted by the rounded unit basis, before the multiplier."""
    if before == 0.0:
        return 0.0
    return math.fsum(
        (remainder, abs(before) * (basis - new_basis), abs(added) * (price - new_basis))
    )


def release_cost(before, basis, remainder, closed, price, multiplier, accrued):
    """Release pro rata on a partial and exhaust the old side on a reversal."""
    released = (
        remainder if closed >= abs(before) else remainder * (closed / abs(before))
    )
    direction = math.copysign(1.0, before)
    raw = closed * (price - basis)
    per_contract = raw - released
    gross = per_contract * direction * multiplier
    if closed >= abs(before):
        return gross, 0.0
    # Preserve the part lost in the subtraction and in accumulating realized PnL.
    lost = math.fsum((accrued, gross, -(accrued + gross)))
    return gross, math.fsum(
        (remainder, -raw, per_contract, -direction * lost / multiplier)
    )


def mark_cost(qty, basis, remainder, price, multiplier):
    return (qty * (price - basis) - math.copysign(1.0, qty) * remainder) * multiplier
