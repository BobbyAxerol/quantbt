"""Keep corrected linear cash and actual report receipts on their physical owner."""
from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_physical_action_receipts import _actions, _inputs, _metrics, _run
from .test_recorded_working_quantity_native import LINEAR_CORRECTION, working_linear_request


def _corrected_request(horizon, *, cross, correction_receipt=14):
    request, plan = _inputs(horizon, cross=cross, with_fees=True)
    fresh = request.financial
    alpha = working_linear_request(2, 1, horizon=35).financial.order_bundle

    def normalize(op, original=False):
        fees = tuple((0, 2 if original else amount, source) for _, amount, source in op.fees)
        replacement = None if op.replacement is None else normalize(op.replacement)
        return replace(op, fees=fees, replacement=replacement)

    reports = [replace(report, operation=normalize(report.operation, original=i == 0))
               for i, report in enumerate(alpha.recorded_reports)]
    reports[1] = replace(reports[1], received_at=correction_receipt)
    beta = fresh.order_bundle.scheduled_commands[1]
    beta = replace(beta, command=replace(beta.command, command_id=40, order_id=40, task_id=40))
    beta_fill = fresh.order_bundle.recorded_reports[1]
    beta_fill = replace(beta_fill, order_id=40, price_ticks=108,
                        operation=replace(beta_fill.operation, correlation_id=40, price='108'))
    orders = replace(fresh.order_bundle, scheduled_commands=(*alpha.scheduled_commands, beta),
                     recorded_reports=(*reports, beta_fill))
    first, second = fresh.operations
    typed = FinancialExecutionRequestV1(financial=replace(fresh, order_bundle=orders,
        operations=(replace(first, payload=(0, 0, 4)), second)))
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=tuple(sorted({
        *typed.handshake.required_capabilities, *request.handshake.required_capabilities, LINEAR_CORRECTION,
    })))), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('horizon', (17, 24, 35))
def test_recorded_correction_keeps_original_and_effective_action_cash(cross, horizon):
    result = _run(*_corrected_request(horizon, cross=cross))
    assert result.native.order_execution.original_fill_count == 4
    assert result.native.order_execution.correction_count == 1
    actions = tuple(_actions(result).values())
    assert [row['native_net_counts'] for row in actions] == [{0: -8}, {0: 5}]
    assert [row['native_fee_counts'] for row in actions] == [{0: 3}, {0: 3}]
    assert [row['completion']['terminal_at_ns'] for row in actions] == [
        22 if horizon >= 22 else None, 31 if horizon >= 31 else None]
    metrics = _metrics(result)
    assert tuple(metrics[key] for key in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')) == {
        17: (0, 0, 0, None), 24: (1, -8, 3, 0.), 35: (2, -3, 6, .5),
    }[horizon]


@pytest.mark.parametrize('horizon', (24, 35))
def test_corrected_action_waits_for_its_delayed_correction_receipt(horizon):
    result = _run(*_corrected_request(horizon, cross=True, correction_receipt=32))
    alpha, beta = (row['completion'] for row in _actions(result).values())
    assert alpha['terminal_at_ns'] == (32 if horizon == 35 else None)
    assert beta['terminal_at_ns'] == (31 if horizon == 35 else None)
    if horizon == 24:
        assert alpha['status'] == 'open' and len(alpha['pending_obligation_ids']) == 1
        assert alpha['pending_obligation_ids'][0].startswith('client-receipt:')


def test_physical_action_correction_requires_explicit_capability():
    from quantbt.core.financial_action import prepare_financial_action

    request, plan = _corrected_request(35, cross=False)
    request = replace(request, handshake=replace(request.handshake, required_capabilities=tuple(
        cap for cap in request.handshake.required_capabilities if cap != LINEAR_CORRECTION)))
    with pytest.raises(ValueError, match='native linear reduction correction capability'):
        prepare_financial_action(plan, request)
