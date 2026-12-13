"""A rejected increase cannot create working lots or authorize a fill."""
from dataclasses import replace

import pytest

from quantbt.adapters.venue_order_effects import modeled_amend_quantity, observed_amend_effect
from quantbt.contracts._shared import ContractError
from .test_venue_order_effects import effect, working, unit_context
from .test_venue_revision_grid import VENUES


def increase(venue, adapter, side):
    ctx = unit_context(venue)
    return adapter(ctx).amend(working(ctx, side=side), request_id="17",
                              quantity_basis="leaves", quantity_lots=6, new_price_ticks=89)


@pytest.mark.parametrize("venue,adapter", VENUES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("state,filled,leaves,revision,valid", [
    ("REJECTED", 3, 1, 7, True),
    ("REJECTED", 3, 5, 8, False),
    ("REJECTED", 5, 0, 8, False),
    ("FILLED", 4, 0, 7, True),
    ("FILLED", 8, 0, 7, False),
    ("FILLED", 8, 0, 8, True),
    ("CANCELED", 3, 0, 7, True),
    ("CANCELED", 6, 0, 7, False),
    ("CANCELED", 6, 0, 8, True),
    ("WORKING", 3, 5, 8, True),
])
def test_rejected_or_unrevised_order_has_only_old_authority(
    venue, adapter, side, state, filled, leaves, revision, valid
):
    edit = increase(venue, adapter, side)
    row = effect(edit.context, request_id="17", revision=revision, state=state,
                 filled_lots=filled, working_lots=leaves)
    assert observed_amend_effect(edit, row, cutoff_ns=19) is None
    if valid:
        assert observed_amend_effect(edit, row, cutoff_ns=20) == row
    else:
        with pytest.raises(ContractError, match="AMEND_EFFECT_QUANTITY"):
            observed_amend_effect(edit, row, cutoff_ns=20)


@pytest.mark.parametrize("venue,adapter", VENUES)
@pytest.mark.parametrize("field,value", [
    ("requested_total", 15), ("limit_ticks", 90), ("route", "wrong"),
    ("request_id", "21"), ("payload_json", "{}"),
])
def test_typed_amendment_cannot_drift_from_the_wire(venue, adapter, field, value):
    original = increase(venue, adapter, 1)
    assert modeled_amend_quantity(original, cumulative_at_effect=3) == ("WORKING", 3, 5)
    with pytest.raises(ValueError, match="amend"):
        changed = replace(original, **{field: value})
        modeled_amend_quantity(changed, cumulative_at_effect=3)
    with pytest.raises(ValueError, match="amend"):
        changed = replace(original, **{field: value})
        row = effect(original.context, request_id=changed.request_id,
                     working_lots=changed.requested_total - 3)
        observed_amend_effect(changed, row, cutoff_ns=20)
