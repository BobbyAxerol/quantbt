"""Validate a remaining-quantity mutation against its resolved live target."""
from ..core.quantity_request import quantize_requested_quantity_v2


def requested_amendment_quantity(owner, target, quantity):
    col = target.symbol_col
    return quantize_requested_quantity_v2(
        quantity, 1., float(owner.contract_sizes[col]),
        float(owner.constraints.qty_step[col]),
        0. if target.command.reduce_only else float(owner.constraints.min_qty[col]),
        0.,  # Notional is checked at the actual eligible fill price.
    )
