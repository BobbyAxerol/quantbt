"""Restore V6 physical action membership and corrected receipts without replay."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_receipts import _actions, _metrics

CALLER_SCHEMA = 'q121.test.durable.physical.action.v1'
CALLER_BYTES = bytes(range(256)) * 4096


def _inputs(horizon, *, cross, empty=False):
    request, plan = _corrected_request(horizon, cross=cross, correction_receipt=32)
    financial = request.financial
    bundle = financial.order_bundle
    commands = tuple(row for row in bundle.scheduled_commands if row.available_at <= horizon and not empty)
    reports = tuple(row for row in bundle.recorded_reports if row.available_at <= horizon and not empty)
    request = replace(request, financial=replace(financial,
        operations=tuple(op for op in financial.operations if op.available_at <= horizon and not empty),
        order_bundle=replace(bundle, scheduled_commands=commands, recorded_reports=reports)))
    return request, plan


def _advance(owner):
    receipts = []
    for _ in range(32):
        view = owner.advance_orders()
        if view is None:
            return receipts
        receipts.append(view.received_at)
        owner.submit_orders(())
    pytest.fail('native feedback did not drain')


def _restore(request, plan, checkpoint):
    owner, caller = NativeFinancialStreamSessionV2.restore(request, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=CALLER_SCHEMA,
        execution_source='recorded_reports', outcome_plan=plan)
    assert caller == CALLER_BYTES
    return owner


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('final_horizon', (24, 35))
def test_durable_v6_preserves_owner_correction_and_client_receipts(cross, final_horizon):
    root, plan = _inputs(5, cross=cross)
    owner = NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan)
    horizons = (5, 8, 24, 35)[:3 if final_horizon == 24 else 4]
    for index, horizon in enumerate(horizons):
        with owner:
            if index:
                assert owner.continuation_work()['inherited_nonzero_fills'] == (3, 3, 6)[index - 1]
                if horizon == 35:
                    before = owner.state()
                    absent_prefix, _ = _inputs(horizon, cross=cross, empty=True)
                    with pytest.raises(ValueError, match='removed or changed a prior financial fact'):
                        owner.append(absent_prefix, expected_generation=index - 1)
                    assert owner.state() == before
                suffix, _ = _inputs(horizon, cross=cross)
                owner.append(suffix, expected_generation=index - 1)
            receipts = _advance(owner)
            work = owner.continuation_work()
            assert work['physical_suffix'].original_nonzero_fills == (3, 0, 3, 0)[index]
            result = owner.result(finalize=horizon == final_horizon)
            assert result.metadata['financial_execution_binding_v2'].request.outcome_plan() == plan
            if horizon == final_horizon:
                assert [row['completion']['terminal_at_ns'] for row in _actions(result).values()] == (
                    [None, None] if horizon == 24 else [32, 31])
                metrics = _metrics(result)
                assert (metrics['closed_count'], metrics['net_pnl'], metrics['allocated_fee'], metrics['win_rate']) == (
                    (0, 0, 0, None) if horizon == 24 else (2, -3, 6, .5))
                if horizon == 35:
                    assert receipts == [31, 32]
            else:
                report = result.closed_outcomes()['closed_action']
                assert report['status'] == 'unavailable'
                assert 'explicit finalization' in report['reason']
                checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        if horizon != final_horizon:
            owner = _restore(root, plan, checkpoint)


def test_durable_v6_refuses_restore_with_different_original_action_identity():
    root, plan = _inputs(5, cross=False)
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    changed = replace(plan, actions=(replace(plan.actions[0], action_id='other-alpha'), plan.actions[1]))
    with pytest.raises(ValueError, match='restored driver/root provenance or completion mismatch'):
        _restore(root, changed, checkpoint)
    with _restore(root, plan, checkpoint) as original:
        assert original.continuation_work()['inherited_nonzero_fills'] == 3


def test_v6_stream_can_bind_membership_before_first_order():
    root, plan = _inputs(0, cross=False, empty=True)
    with pytest.raises(ValueError, match='recorded_reports execution source'):
        NativeFinancialStreamSessionV2(root, outcome_plan=plan)
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as owner:
        assert _advance(owner) == []
        result = owner.result(finalize=True)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        assert [row['completion']['status'] for row in _actions(result).values()] == ['open', 'open']
        assert _metrics(result)['closed_count'] == 0
