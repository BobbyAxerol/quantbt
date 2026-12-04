"""Reconcile funded linear product actions across native checkpoint boundaries."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_product_funding import _funded_request
from .test_physical_action_receipts import _actions, _metrics, _run


def _prefix(horizon, cross):
    request, plan = _funded_request(horizon, cross=cross)
    financial = request.financial
    bundle = financial.order_bundle
    bundle = replace(bundle,
        scheduled_commands=tuple(row for row in bundle.scheduled_commands if row.available_at <= horizon),
        recorded_reports=tuple(row for row in bundle.recorded_reports if row.available_at <= horizon))
    return replace(request, financial=replace(financial, order_bundle=bundle)), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('final_at', (29, 35))
def test_durable_funded_product_action_preserves_original_settlement(cross, final_at):
    horizons = (5, 10, 19, 29, 35)
    admitted = tuple(_prefix(h, cross) for h in horizons if h <= final_at)
    segments = tuple(request for request, _ in admitted)
    root, plan = admitted[0]
    owner = NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan)
    for index, request in enumerate(segments):
        horizon = horizons[index]
        with owner:
            if index:
                assert owner.continuation_work()['inherited_nonzero_fills'] == (3, 4, 5, 7)[index - 1]
                clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0)
                    for i in (50, 51)) if horizon == 29 else ()
                owner.append(request, financial_clocks=clocks, expected_generation=index - 1)
            callbacks = _advance(owner)
            work = owner.continuation_work()
            assert work['physical_suffix'].original_nonzero_fills == (3, 1, 1, 2, 0)[index]
            result = owner.result(finalize=horizon == final_at)
            if horizon < final_at:
                assert result.closed_outcomes()['closed_action']['status'] == 'unavailable'
                checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                result = result.with_action_fx_basis(segments)
                static_request, _ = _funded_request(horizon, cross=cross)
                direct = _run(static_request, plan).with_action_fx_basis(static_request)
                for table in ('account.operations', 'account.terminal_balances', 'account.terminal_positions',
                              'carry.funding_payments', 'carry.products.claims'):
                    assert result.financial_audit_page(table, 0)['rows'] == direct.financial_audit_page(table, 0)['rows']
                actions = tuple(_actions(result).values())
                assert [row['completion']['terminal_at_ns'] for row in actions] == [29, 33 if final_at == 35 else None]
                metrics = _metrics(result)
                assert [metrics[name] for name in ('closed_count', 'net_pnl', 'allocated_fee',
                                                   'allocated_funding_cost', 'win_rate')] == (
                    [1, 60, 5, 14, 1.] if final_at == 29 else [2, -36, 12, 14, .5])
                assert callbacks == ([21, 29] if final_at == 29 else [31, 33])
        if horizon < final_at:
            owner, caller = NativeFinancialStreamSessionV2.restore(root, checkpoint,
                expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=CALLER_SCHEMA,
                execution_source='recorded_reports', outcome_plan=plan)
            assert caller == CALLER_BYTES
