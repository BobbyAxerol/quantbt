"""Verify foreign transfer receipts before later conversion in each margin law."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_imported_action_transfer_fx_fees import _foreign_requests
from .test_imported_product_claim_settlement import config
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA
from .test_physical_action_imported_receipts import _first_owner, _values
from .test_physical_action_receipts import _actions
from .test_physical_imported_root_restore import _restore
from .test_physical_late_product_restatement import _rows


def _opening(request, at, **changes):
    financial = request.financial
    bundle = financial.order_bundle
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=at))
    return replace(request, financial=replace(financial, audit_plan=replace(financial.audit_plan, opening_at=at),
        order_bundle=replace(bundle, started_at=at, initial_risk=risk), **changes))


def _views(owner):
    views = []
    while (view := owner.advance_orders()) is not None:
        cash = tuple(view.known_balance_count(a, c, 0) for a in (0, 1) for c in (0, 1))
        views.append((int(view.received_at), *cash, view.known_balance_count(0, 1, 5)))
        owner.submit_orders(())
    return views


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_pending_foreign_transfer_preserves_original_fx_and_received_cash(cross):
    first, middle, root, final, plan = _foreign_requests(cross)
    first = replace(first, financial=replace(first.financial, as_of=20))
    previous = _first_owner(first, plan).with_action_fx_basis((first,))
    init, = previous.action_prefix_for_import().cash_receipts()
    assert (init.source_event, init.received_at, init.affected) == (701, 21, (0, 1))
    middle = _opening(middle, 20, as_of=27)
    with NativeFinancialStreamSessionV2(middle, **config(previous, plan)) as owner:
        assert _views(owner) == [(21, 108, 69, 92, 100, 30)]
        interim = owner.result(finalize=True).with_action_fx_basis((middle,))
    settle, = interim.action_prefix_for_import().cash_receipts()
    assert (settle.source_event, settle.received_at, settle.affected) == (702, 28, (0, 1))
    root = _opening(root, 27, as_of=27, operations=())
    final = _opening(final, 27)
    options = config(interim, plan)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _views(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (703, 801, 802))
        owner.append(final, financial_clocks=clocks, expected_generation=0)
        assert _views(owner) == [
            (28, 108, 67, 92, 110, 20), (36, 105, 87, 92, 110, 0),
            (40, 539, 0, 92, 110, 0), (41, 539, 0, 641, 0, 0),
        ]
        result = owner.result(finalize=True).with_action_fx_basis((root, final))
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
    assert [row['kind'] for row in _rows(result, 'account.operations')] == ['ReturnTransfer', 'SpotFill', 'SpotFill']
    actions = tuple(_actions(result).values())
    assert [row['completion']['terminal_at_ns'] for row in actions] == [40, 41]
    assert [row['reporting_net_count'] for row in actions] == [269, 311]
    group = result.closed_outcomes()['closed_action']
    assert _values(group) == [2, 580, 18, 1.]
    fixing, = (row for row in group['source']['fx_basis']['fixings'] if row['kind'] == 'CURRENT_EXTERNAL_CAPITAL')
    assert (fixing['operation_id'], fixing['reporting_count'], fixing['quote_event_id']) == (702, 30, 790)
    scoped = result.closed_outcomes(start_ns=29, end_ns=45)['closed_action']
    assert _values(scoped) == [2, 580, 18, 1.]
    assert scoped['source']['scope_opening_available_count'] == 908
