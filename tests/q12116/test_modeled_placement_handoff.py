"""An in-flight modeled placement keeps its native acceptance and receipt clocks."""

from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_business_response_stream_frontier import request_at
from .test_modeled_physical_action_receipts import (
    ACTION_RECEIPTS, ACTUAL_CLOCK, CALLER_BYTES, CALLER_SCHEMA, MODELED_RECEIPTS, PLAN,
)
from .test_modeled_working_handoff import (
    _client_views, _fills, _order_state, _run, capture_predecessor, matching_successor, restore, working_request,
)
from .test_physical_late_product_restatement import _balances, _rows


def placement_request(horizon, cross, *, outcome, tif, replacement):
    request = request_at(horizon, cross, outcome=outcome, tif=tif, replacement=replacement)
    capabilities = (*request.handshake.required_capabilities, ACTION_RECEIPTS, ACTUAL_CLOCK, MODELED_RECEIPTS)
    return working_request(replace(request, handshake=replace(request.handshake,
        required_capabilities=tuple(sorted(set(capabilities))))))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('tif,outcome,replacement,receipts', (
    ('ioc', 'place_accepted', 49, ('Accepted', 'Filled')),
    ('fok', 'place_accepted', 49, ('Accepted', 'Canceled')),
    ('ioc', 'place_accepted', 45, ('Accepted', 'Canceled')),
    ('ioc', 'place_rejected', 49, ('Rejected',)),
), ids=('partial-ioc', 'atomic-fok', 'withdrawn-quote', 'rejected'))
def test_dispatched_placement_survives_detachment_before_effect(cross, tif, outcome, replacement, receipts):
    cut, until_effect, whole = (
        placement_request(at, cross, outcome=outcome, tif=tif, replacement=replacement) for at in (12, 14, 18)
    )
    prior = capture_predecessor(cut)
    assert _order_state(prior, 103) == (0, 0, 'Submitted', 'Submit')
    assert _balances(prior)[(0, 1)] == (177, 0, 0, 0)
    assert not _rows(prior, 'account.terminal_reservations')
    prefix = prior.action_prefix_for_import()
    assert prefix.working_order_ids() == (103,)
    assert (600, 103, 0) in prefix.terminal_order_receipts().scheduled
    root, middle, tail = (matching_successor(prior, cut, request, 12) for request in (cut, until_effect, whole))
    views, continuous = _run(whole)
    fills = [(103, 0, 13, -1, '49')] if 'Filled' in receipts else []
    plan_options = dict(outcome_plan=PLAN, imported_action_prefix=prefix)

    with NativeFinancialStreamSessionV2(root, **plan_options) as owner:
        assert _client_views(owner) == {}
        assert _order_state(owner.result(), 103) == (0, 0, 'Submitted', 'Submit')
        packet_before_effect = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet_before_effect, prefix) as owner:
        owner.append(middle, expected_generation=0)
        observed = _client_views(owner)
        assert observed == {at: view for at, view in views.items() if 12 < at <= 14}
        assert observed[14][0] == (4, -1)
        assert _fills(owner.result()) == fills
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == len(fills)
        packet_before_receipt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with restore(root, packet_before_receipt, prefix) as owner:
        owner.append(tail, expected_generation=1)
        observed = _client_views(owner)
        assert observed == {at: view for at, view in views.items() if at > 14}
        assert observed[16][0] == (4 - len(fills), -1)
        assert tuple(row[2] for row in observed[16][2] if row[1:4:2] == (103, 16)) == receipts
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    assert _fills(result) == fills
    assert _balances(result) == _balances(continuous)
    assert _balances(result)[(0, 1)] == (125 if fills else 177, 0, 0, 0)
    assert _rows(result, 'account.terminal_positions') == _rows(continuous, 'account.terminal_positions')
    assert not _rows(result, 'account.terminal_reservations')
