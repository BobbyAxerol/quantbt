"""Maintenance on a carried position must use a causally observed mark."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialPrice, native_financial_module
from quantbt.core.financial_stream_binding import prepare_financial_stream_before
from quantbt.core.outcome_source import OutcomeInvalid

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_imported_root_restore import _requests, _restore


def _with_mark(request, mark):
    return replace(request, financial=replace(request.financial, marks=(mark,)))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_detached_mark_must_match_the_last_native_observation_and_restore(cross):
    source, (initial, _, _), plan = _requests(cross)
    component = source.financial
    # Both marks are actually dispatched. Economic time alone cannot order them.
    events = (CarryEvent(786, 'mark', (0, 100), 2, 2, 786, 0, reference='150', revision=2),
              CarryEvent(787, 'mark', (0, 100), 2, 3, 786, 1, reference='125', revision=3))
    source = replace(source, financial=replace(component,
        carry_bundle=replace(component.carry_bundle, events=events)))
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    prefix = prior.action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    component = initial.financial
    orders = replace(component.order_bundle, scheduled_commands=(), recorded_reports=())
    root_template = replace(initial, financial=replace(component, as_of=3, order_bundle=orders))
    mark = FinancialPrice(125., 2, 3, revision=3, maximum_age_ns=100)
    root = _with_mark(root_template, mark)

    for wrong in (component.marks[0], replace(mark, value=300.), replace(mark, revision=4),
                  replace(mark, available_at=2), replace(mark, maximum_age_ns=200), None):
        with pytest.raises(OutcomeInvalid, match='opening mark differs from sealed predecessor'):
            NativeFinancialStreamSessionV2(_with_mark(root_template, wrong), **config)
    changed = _with_mark(root_template, replace(mark, value=300.))
    before = prepare_financial_stream_before(changed, outcome_plan=plan, execution_source='recorded_reports',
                                             action_import_identity=prefix.identity)
    with pytest.raises(OutcomeInvalid, match='opening mark differs from sealed predecessor'):
        native_financial_module(changed).NativeFeedbackSessionCore.from_financial_stream_v2(changed, before, prefix)

    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        result = owner.result()
        risk = result.native.risk_summary()['actual']
        assert [row['maintenance_margin'] for row in risk['units']] == [12.5, 12.5]
        if cross:
            assert risk['margin_pools'][0]['maintenance_margin'] == 25
        balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
        positions = result.financial_audit_page('account.terminal_positions', 0)['rows']
        assert [(row['account'], row['lots']) for row in positions] == [(0, 1), (1, -1)]
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    with pytest.raises(OutcomeInvalid, match='opening mark differs from sealed predecessor'):
        _restore(changed, checkpoint, config)
    update = CarryEvent(788, 'mark', (0, 100), 4, 4, 788, 0, reference='160', revision=4)
    carry = replace(root.financial.carry_bundle, events=(update,))
    suffix = replace(root, financial=replace(root.financial, as_of=4, carry_bundle=carry))
    with _restore(root, checkpoint, config) as owner:
        owner.append(suffix, expected_generation=0)
        _advance(owner)
        result = owner.result()
        risk = result.native.risk_summary()['actual']
        assert [row['maintenance_margin'] for row in risk['units']] == [16, 16]
        if cross:
            assert risk['margin_pools'][0]['maintenance_margin'] == 32
        assert result.financial_audit_page('account.terminal_balances', 0)['rows'] == balances
        assert result.financial_audit_page('account.terminal_positions', 0)['rows'] == positions
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
