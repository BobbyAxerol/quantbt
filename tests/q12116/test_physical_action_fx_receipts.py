"""Reconcile actual foreign settlements, revised fees and V6 client receipts."""
from dataclasses import replace

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import CollateralSchedule, CollateralTier

from .test_physical_action_corrected_receipts import _corrected_request
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_receipts import _actions, _metrics, _run


def _fx_inputs(horizon, *, cross, opening_fx_age=100):
    typed, plan = _corrected_request(horizon, cross=cross, correction_receipt=32)
    before = typed.financial
    fx = (FinancialPrice(1., 0, 0, revision=1, maximum_age_ns=100),
          FinancialPrice(2., 0, 0, revision=1, maximum_age_ns=opening_fx_age))

    def convert(op):
        return replace(op, fees=tuple((1, amount, source) for _, amount, source in op.fees),
                       replacement=None if op.replacement is None else convert(op.replacement))

    risk = before.order_bundle.initial_risk
    collateral = CollateralSchedule(1, (CollateralTier(None, 1.),))
    risk = replace(risk, frame=replace(risk.frame, fx=fx), profiles=tuple(
        replace(profile, collateral=(*profile.collateral, collateral)) for profile in risk.profiles))
    bundle = replace(before.order_bundle, initial_risk=risk, recorded_reports=tuple(
        replace(row, operation=convert(row.operation)) for row in before.order_bundle.recorded_reports))
    quotes = (CarryEvent(601, 'fx', (1, 100), 22, 22, 601, 0, reference='3', received_at=22, revision=2),
              CarryEvent(602, 'fx', (1, 100), 26, 26, 602, 0, reference='1', received_at=26, revision=3))
    settlements = (
        FinancialOperation(40, 40, 'spot_fill', (0, 1, 0, -92), 23, 23, price='3',
                           fees=((0, 1, 900),), definition_revision=1),
        FinancialOperation(41, 41, 'spot_fill', (1, 1, 0, -105), 27, 27, price='1',
                           fees=((0, 1, 901),), definition_revision=1),
    )
    cash = tuple((owner, currency, (100, 0, 0, 0, 0, 0, 0)) for owner in (0, 1) for currency in (0, 1))
    updated = replace(before, currencies=(FinancialCurrency('1'), FinancialCurrency('1')),
        instruments=tuple(replace(i, settlement=1) for i in before.instruments), fx=fx, order_bundle=bundle,
        opening_balances=cash, operations=(*before.operations, *(op for op in settlements if op.available_at <= horizon)),
        carry_bundle=replace(before.carry_bundle, events=tuple(row for row in quotes if row.available_at <= horizon)))
    result = FinancialExecutionRequestV1(financial=updated)
    return replace(result, handshake=replace(result.handshake, required_capabilities=tuple(sorted({
        *result.handshake.required_capabilities, *typed.handshake.required_capabilities,
    })))), plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
@pytest.mark.parametrize('horizon', (32, 35))
def test_corrected_fx_action_keeps_original_cash_and_waits_for_own_settlement_receipt(cross, horizon):
    request, plan = _fx_inputs(horizon, cross=cross)
    result = _run(request, plan)
    missing = result.closed_outcomes()['closed_action']
    assert missing['status'] == 'unavailable' and 'original historical FX basis' in missing['reason']
    qualified = result.with_action_fx_basis(request)
    assert qualified.native is result.native
    actions = tuple(_actions(qualified).values())
    assert [row['completion']['terminal_at_ns'] for row in actions] == [32, 33 if horizon == 35 else None]
    assert [row['reporting_net_count'] for row in actions] == [75, -96 if horizon == 35 else None]
    assert [row['fx_basis_counts']['fee_count'] for row in actions] == [7, 7]
    metrics = _metrics(qualified)
    assert tuple(metrics[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')) == (
        (1, 75, 7, 1.) if horizon == 32 else (2, -21, 14, .5))
    balances = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [(row['account'], row['currency'], row['available']) for row in balances] == [
        (0, 0, 375), (0, 1, 0), (1, 0, 204), (1, 1, 0)]


def test_fx_interval_values_only_cash_and_quotes_before_the_start():
    request, plan = _fx_inputs(35, cross=True)
    result = _run(request, plan).with_action_fx_basis(request)
    for start, amount in ((22, 594), (23, 791), (24, 790), (26, 790), (27, 580), (28, 579), (33, 579)):
        action = result.closed_outcomes(start_ns=start, end_ns=35)['closed_action']
        assert action['status'] == 'available', action
        assert action['contract']['baseline_equity'] == amount
        assert action['source']['scope_opening_available_count'] == amount
        for quote in action['source']['scope_opening_fx_basis']:
            assert quote['quote_available_at'] < start
    selected = {row['metric_id'].rsplit('.', 1)[-1]: row['value'] for row in action['metrics']}
    assert (selected['closed_count'], selected['net_pnl'], selected['allocated_fee']) == (1, -96, 7)


def test_stale_fx_at_scope_start_does_not_borrow_a_later_quote():
    request, plan = _fx_inputs(35, cross=False, opening_fx_age=20)
    result = _run(request, plan).with_action_fx_basis(request)
    unavailable = result.closed_outcomes(start_ns=22, end_ns=35)['closed_action']
    assert unavailable['status'] == 'unavailable' and not unavailable['metrics']
    assert result.closed_outcomes(start_ns=23, end_ns=35)['closed_action']['status'] == 'available'


def _fx_clocks():
    return tuple(FinancialInputClockV2(operation_id=identity, source_id=identity, source_sequence=0)
                 for identity in (40, 41))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_restored_fx_receipts_keep_exact_inputs_and_no_financial_replay(cross):
    from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

    root, plan = _fx_inputs(17, cross=cross)
    middle, _ = _fx_inputs(32, cross=cross)
    terminal, _ = _fx_inputs(35, cross=cross)
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as original:
        _advance(original)
        assert original.continuation_work()['physical_suffix'].original_nonzero_fills == 6
        checkpoint = original.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, checkpoint) as conversion:
        assert conversion.continuation_work()['inherited_nonzero_fills'] == 6
        before = conversion.state()
        with pytest.raises(ValueError, match='new financial fact requires an explicit source clock'):
            conversion.append(middle, expected_generation=0)
        assert conversion.state() == before
        conversion.append(middle, financial_clocks=_fx_clocks(), expected_generation=0)
        assert _advance(conversion)[-3:] == [29, 31, 32]
        assert conversion.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        checkpoint = conversion.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, checkpoint) as closing:
        assert closing.continuation_work()['inherited_nonzero_fills'] == 8
        closing.append(terminal, expected_generation=1)
        assert _advance(closing) == [33]
        assert closing.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = closing.result(finalize=True).with_action_fx_basis((root, middle, terminal))
        actions = tuple(_actions(result).values())
        assert [row['completion']['terminal_at_ns'] for row in actions] == [32, 33]
        assert [row['reporting_net_count'] for row in actions] == [75, -96]
        metrics = _metrics(result)
        assert (metrics['closed_count'], metrics['net_pnl'], metrics['allocated_fee'], metrics['win_rate']) == (2, -21, 14, .5)
