"""Restated product cash, funding and actual receipts in a foreign currency."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.outcome_source import OutcomeUnavailable
from quantbt.core.risk import CollateralSchedule, CollateralTier

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from .test_physical_action_imported_receipts import _first_owner
from .test_physical_action_receipts import _actions, _metrics, _run
from .test_physical_late_product_restatement import _balances, _rows
from .test_physical_imported_root_restore import _restore as _restore_import
from .test_product_claim_correction_batch import claim_batch, claims


def foreign_claim_batch(horizon=37, *, cross=False, hedged=False, conversion_delay=0):
    source, plan = claim_batch(horizon, cross=cross)
    financial = source.financial
    bundle = financial.order_bundle
    fx = (FinancialPrice(1., 0, 0, revision=1, maximum_age_ns=100),
          FinancialPrice(2., 0, 0, revision=1, maximum_age_ns=100))
    collateral = CollateralSchedule(1, (CollateralTier(None, 1.),))
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, fx=fx),
        profiles=tuple(replace(p, collateral=(*p.collateral, collateral)) for p in bundle.initial_risk.profiles))

    def foreign_fee(operation):
        payload = operation.payload
        if hedged and operation.kind == 'position_fill' and payload[0] == 1:
            payload = (1, 0, -payload[2])
        return replace(operation, payload=payload, fees=tuple((1, count, owner) for _, count, owner in operation.fees),
            replacement=None if operation.replacement is None else foreign_fee(operation.replacement))

    def foreign_report(report):
        if type(report) is OrderExecutionRecordedReport:
            return replace(report, operation=foreign_fee(report.operation))
        return replace(report, legs=tuple(replace(leg, members=tuple(
            replace(member, operation=foreign_fee(member.operation)) for member in leg.members)) for leg in report.legs))

    quotes = tuple(CarryEvent(event, 'fx', (1, 100), at, at, event, 0, reference=price, revision=revision)
                   for event, at, price, revision in ((601, 9, '2.5', 2), (602, 13, '3', 3),
                                                       (603, 28 + conversion_delay, '1', 4)))
    conversions = tuple(FinancialOperation(event, event, 'spot_fill', (owner, 1, 0, -count), at, at,
                        price=price, fees=((0, 1, 900 + owner),), definition_revision=1)
                        for event, owner, count, at, price in ((50, 0, 124, 27 + conversion_delay, '3'),
                                                               (51, 1, 92 if hedged else 108,
                                                                29 + conversion_delay, '1')))
    products = tuple(replace(row, profile=replace(row.profile, quote_currency=1, settlement_currency=1))
                     if row.profile is not None else row for row in financial.product_bundle.events)
    cash = tuple((owner, currency, (amount, 0, 0, 0, 0, 0, 0)) for owner in (0, 1)
                 for currency, amount in ((0, 1000), (1, 100)))
    commands = tuple(replace(row, command=replace(row.command, side=1, price_ticks=99))
                     if hedged and row.command.account == 1 else row for row in bundle.scheduled_commands)
    funding = tuple(replace(row, payload=(1, 0, -1)) if hedged and row.event_id == 1003 else row
                    for row in financial.carry_bundle.events)
    financial = replace(financial, fx=fx, currencies=(FinancialCurrency('1'), FinancialCurrency('1')),
        instruments=(replace(financial.instruments[0], settlement=1),), opening_balances=cash,
        operations=(*(foreign_fee(row) for row in financial.operations),
                    *(row for row in conversions if row.available_at <= horizon)),
        carry_bundle=replace(financial.carry_bundle, events=(*funding,
            *(row for row in quotes if row.available_at <= horizon))),
        product_bundle=replace(financial.product_bundle, events=products),
        order_bundle=replace(bundle, initial_risk=risk, scheduled_commands=commands,
                             recorded_reports=tuple(map(foreign_report, bundle.recorded_reports))))
    request = FinancialExecutionRequestV1(financial=financial)
    return replace(request, handshake=replace(request.handshake, required_capabilities=tuple(sorted({
        *request.handshake.required_capabilities, *source.handshake.required_capabilities,
    })))), plan


def assert_foreign_outcomes(result, *, horizon, hedged=False, conversion_delay=0):
    assert _balances(result) == {(0, 0): (1371, 0, 0, 0), (0, 1): (0, 0, 0, 0),
                                 (1, 0): (1091 if hedged else 1107, 0, 0, 0), (1, 1): (0, 0, 0, 0)}
    actions = tuple(_actions(result).values())
    beta_closed = horizon >= 35 + conversion_delay
    assert [row['completion']['terminal_at_ns'] for row in actions] == [
        33 + conversion_delay, 35 + conversion_delay if beta_closed else None]
    beta_pnl = -109 if hedged else -93
    assert [row['reporting_net_count'] for row in actions] == [171, beta_pnl if beta_closed else None]
    assert [row['fx_basis_counts']['fee_count'] for row in actions] == [9, 1]
    assert [row['fx_basis_counts']['funding_count'] for row in actions] == [-5, 6 if hedged else -6]
    metrics = _metrics(result)
    assert [metrics[name] for name in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == (
        [2, 171 + beta_pnl, 10, -1 if hedged else 11, .5] if beta_closed else [1, 171, 9, 5, 1.])


def assert_claims_and_funding(result, *, hedged=False):
    assert claims(result) == {2002: (0, 0, 1), 2003: (-10 if hedged else 10, 0, 1)}
    beta_funding = 2 if hedged else -2
    assert [r['amount'] for r in _rows(result, 'carry.funding_payments')] == [-2, beta_funding]
    funding = [r for r in _rows(result, 'account.operations')
               if r['kind'] == 'SettledCashflow' and r['channel'] == 'Funding']
    assert [(r['currency'], r['count']) for r in funding] == [(1, -2), (1, beta_funding)]


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('horizon', (33, 37))
def test_grouped_product_restatement_preserves_original_fx_and_actual_receipt(cross, horizon):
    request, plan = foreign_claim_batch(horizon, cross=cross)
    result = _run(request, plan)
    assert result.closed_outcomes()['closed_action']['status'] == 'unavailable'
    assert_claims_and_funding(result)
    assert_foreign_outcomes(result.with_action_fx_basis(request), horizon=horizon)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('hedged', (False, True), ids=('same-side', 'opposite-side'))
def test_grouped_foreign_claims_restore_before_and_after_restatement(cross, hedged):
    root, plan = foreign_claim_batch(19, cross=cross, hedged=hedged)
    corrected, _ = foreign_claim_batch(20, cross=cross, hedged=hedged)
    final, _ = foreign_claim_batch(cross=cross, hedged=hedged)
    with NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan) as owner:
        _advance(owner)
        first = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, first) as owner:
        owner.append(corrected, expected_generation=0)
        _advance(owner)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        beta = (-10, -6, 1) if hedged else (10, 6, 1)
        assert claims(owner.result()) == {2002: (0, -2, 1), 2003: beta}
        second = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, second) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(final, financial_clocks=clocks, expected_generation=1)
        assert _advance(owner)[-4:] == [31, 32, 33, 35]
        assert owner.continuation_work()['inherited_nonzero_fills'] == 4
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, corrected, final))
        assert_claims_and_funding(result, hedged=hedged)
        assert_foreign_outcomes(result, horizon=37, hedged=hedged)


def _converted_owner(result, request, *, horizon):
    data = request.financial
    cutoff = 32
    positions = tuple((r['account'], r['instrument'], r['lots'], r['average_entry'], r['realized_native_count'])
                      for r in _rows(result, 'account.terminal_positions'))
    buckets = ('available', 'reserved', 'locked', 'principal', 'interest', 'receivable', 'payable')
    cash = tuple((r['account'], r['currency'], tuple(r[key] for key in buckets))
                 for r in _rows(result, 'account.terminal_balances'))
    fx = data.fx[0], FinancialPrice(3., 13, 13, revision=3, maximum_age_ns=100)
    bundle = data.order_bundle
    risk = replace(bundle.initial_risk, frame=replace(bundle.initial_risk.frame, as_of=cutoff, fx=fx))
    successor = replace(data, as_of=horizon, audit_plan=replace(data.audit_plan, opening_at=cutoff),
        opening_positions=positions, opening_balances=cash, fx=fx, product_bundle=None,
        operations=tuple(row for row in data.operations if cutoff < row.available_at <= horizon),
        carry_bundle=CarryBundle(tuple(row for row in data.carry_bundle.events if cutoff < row.available_at <= horizon)),
        order_bundle=replace(bundle, started_at=cutoff, initial_risk=risk, scheduled_commands=(), recorded_reports=()))
    typed = FinancialExecutionRequestV1(financial=successor)
    return replace(typed, handshake=replace(typed.handshake, required_capabilities=tuple(sorted({
        *typed.handshake.required_capabilities, *request.handshake.required_capabilities,
    }))))


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_imported_foreign_claim_carry_preserves_two_action_lifetimes(cross):
    delay = 8
    unreceived, plan = foreign_claim_batch(31, cross=cross, conversion_delay=delay)
    waiting = _first_owner(unreceived, plan).with_action_fx_basis((unreceived,))
    with pytest.raises(OutcomeUnavailable, match='unrestored client receipt authority'):
        waiting.action_prefix_for_import()
    prior_request, _ = foreign_claim_batch(32, cross=cross, conversion_delay=delay)
    prior = _first_owner(prior_request, plan).with_action_fx_basis((prior_request,))
    assert_claims_and_funding(prior)
    assert [row['completion']['terminal_at_ns'] for row in _actions(prior).values()] == [None, None]
    complete_request, _ = foreign_claim_batch(45, cross=cross, conversion_delay=delay)
    root, terminal = (_converted_owner(prior, complete_request, horizon=horizon) for horizon in (32, 45))
    config = dict(execution_source='recorded_reports', outcome_plan=plan,
                  imported_action_prefix=prior.action_prefix_for_import())
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        assert _advance(owner) == []
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore_import(root, packet, config) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        assert _advance(owner)[-2:] == [41, 43]
        assert owner.continuation_work()['inherited_nonzero_fills'] == 0
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))
    assert_foreign_outcomes(result, horizon=45, conversion_delay=delay)
    direct = _run(complete_request, plan).with_action_fx_basis(complete_request)
    assert _metrics(result) == _metrics(direct)
    full = result.closed_outcomes()['closed_action']
    assert len(full['source']['history']['segments']) == 2
    scoped = result.closed_outcomes(start_ns=43, end_ns=45)['closed_action']
    assert scoped['status'] == 'available'
    assert scoped['source']['scope_opening_available_count'] == 2478
    values = {row['metric_id'].rsplit('.', 1)[-1]: row['value'] for row in scoped['metrics']}
    assert [values[k] for k in ('closed_count', 'net_pnl', 'allocated_fee', 'allocated_funding_cost', 'win_rate')] == (
        [1, -93, 1, 6, 0.])
