"""Bound new requested lots before admission; committed lot normalization is separate."""
import math
from .quantity_lattice import below_grid_minimum
from .capacity_quantity import capacity_quantity_floor
from ..contracts.requested_quantity import REQUESTED_QUANTITY_RULE_V2


def requested_quantity_metadata(contract,*,multi_tp=False):
    return ({'requested_quantity_rule_v2':REQUESTED_QUANTITY_RULE_V2}
            if contract.engine_id=='intrabar_bracket_chronological_v1' or multi_tp else {})


def quantize_requested_quantity_v2(qty,price,contract_size=1.,qty_step=0.,min_qty=0.,min_notional=0.):
    values=tuple(map(float,(qty,price,contract_size,qty_step,min_qty,min_notional)))
    q,p,m,step,minimum,notional=values
    if (not all(map(math.isfinite,values)) or p<=0. or m<=0.
            or step<0. or minimum<0. or notional<0.):
        raise ValueError('finite requested quantity, positive price/multiplier and nonnegative lot/minima required')
    amount=capacity_quantity_floor(abs(q),step)
    if amount==0. or below_grid_minimum(amount, step, 1., 1., minimum):
        return 0.
    if notional:
        value=amount*p*m
        if not math.isfinite(value):
            raise ValueError('requested notional arithmetic overflow')
        if below_grid_minimum(amount, step, p, m, notional):
            return 0.
    return math.copysign(amount,q)


def deferred_target_quantity(command):
    """Typed target placeholders alone defer sizing to their actual owner frontier."""
    return (command.portfolio_target is not None or (
        command.metadata.get('portfolio_target_derived_placeholder') is True
        and command.reduce_only and command.owned_protection is not None
        and command.parent_order_id is not None))
