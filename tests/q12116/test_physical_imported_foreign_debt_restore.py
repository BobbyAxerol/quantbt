"""Native foreign debt uses each actual quote and the paid client receipt."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.outcome_source import OutcomeUnavailable

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner, _values
from .test_physical_action_receipts import _actions, _run
from .test_physical_imported_debt_restore import _loan_requests, _restore, _through


def _foreign_requests(cross, horizon=38):
    prior, current, plan = _loan_requests(cross,horizon)
    original = prior.financial
    quote, foreign = original.currencies
    currencies=(replace(quote,principal_limit=0),replace(foreign,principal_limit=30))
    def debt_currency(operation):
        if operation.operation_id in (701,702,703,704):
            account, _, count = operation.payload
            return replace(operation,payload=(account,1,count))
        return operation
    prior=replace(prior,financial=replace(original,currencies=currencies,
        operations=tuple(debt_currency(op) for op in original.operations)))
    opening=tuple((owner,currency,((120,0,0,20,4,0,0) if currency==1 else (100,0,0,0,0,0,0))
                        if owner==0 else counts) for owner,currency,counts in current.financial.opening_balances)
    operations=tuple(replace(op,payload=(0,1,0,-104)) if op.operation_id==50 else debt_currency(op)
                     for op in current.financial.operations)
    current=replace(current,financial=replace(current.financial,currencies=currencies,
        opening_balances=opening,operations=operations))
    return prior,current,plan


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_foreign_principal_and_interest_keep_original_fixings_across_restore(cross):
    prior, terminal, plan = _foreign_requests(cross)
    root, middle = (_through(terminal, at) for at in (17, 33))
    predecessor = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=predecessor)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        root_checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, root_checkpoint, config) as owner:
        assert owner.continuation_work()['inherited_nonzero_fills'] == 2
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0)
                       for i in (50, 51, 703, 704))
        owner.append(middle, financial_clocks=clocks, expected_generation=0)
        assert _advance(owner) == [29, 30, 31, 33]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        middle_checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, middle_checkpoint, config) as owner:
        assert owner.continuation_work()['inherited_nonzero_fills'] == 4
        owner.append(terminal, expected_generation=1)
        assert _advance(owner) == [36]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        result = owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))
    alpha, beta = _actions(result).values()
    assert [a['completion']['terminal_at_ns'] for a in (alpha, beta)] == [36, 33]
    assert [a['reporting_net_count'] for a in (alpha, beta)] == [111, -99]
    assert _values(result.closed_outcomes()['closed_action']) == [2, 12, 12, .5]
    assert alpha['native_debt_by_currency'] == {
        1: dict(borrowed_principal_count=20, repaid_principal_count=20,
                accrued_interest_count=4, paid_interest_count=4)}
    assert alpha['fx_basis_counts']['accrued_interest_count'] == 8
    assert alpha['fx_basis_counts']['paid_interest_count'] == 4
    scope = result.closed_outcomes(start_ns=23, end_ns=38)['closed_action']
    assert scope['source']['scope_opening_available_count'] == 890
    assert scope['source']['scope_opening_reporting_debt_count'] == 72
    assert scope['contract']['baseline_equity'] == 818
    assert _values(result.closed_outcomes(start_ns=34, end_ns=38)['closed_action']) == [1, 111, 5, 1.]


def test_stale_foreign_quote_does_not_reprice_accrued_interest_from_the_future():
    from quantbt.core.carry import CarryEvent

    prior, _, plan = _foreign_requests(False)
    values = prior.financial
    reporting, foreign = values.fx
    risk_bundle = values.order_bundle
    fx = (reporting, replace(foreign, maximum_age_ns=1))
    policy = replace(risk_bundle.initial_risk, frame=replace(risk_bundle.initial_risk.frame, fx=fx))
    after_interest = CarryEvent(740, 'fx', (1, 100), 3, 3, 740, 0, reference='9', received_at=3, revision=2)
    carry = replace(values.carry_bundle, events=(after_interest,))
    prior = replace(prior, financial=replace(values, fx=fx, carry_bundle=carry,
        order_bundle=replace(risk_bundle, initial_risk=policy)))
    result = _first_owner(prior, plan)
    with pytest.raises(OutcomeUnavailable, match='FX fixing observation is stale at actual dispatch'):
        result.with_action_fx_basis((prior,))


def test_scope_rounds_each_owners_net_foreign_cash_without_rounding_the_debt_twice():
    prior, terminal, plan = _foreign_requests(False)
    source = _first_owner(prior, plan).with_action_fx_basis((prior,))
    data = terminal.financial
    at_scope, later = data.carry_bundle.events
    data = replace(data, carry_bundle=replace(data.carry_bundle, events=(
        replace(at_scope, reference='1.026'), later)))
    terminal = replace(terminal, financial=data)
    report = _run(terminal, plan).with_action_history(source).with_action_fx_basis(terminal)
    scope = report.closed_outcomes(start_ns=23, end_ns=38)['closed_action']
    assert _values(scope) == [2, 12, 12, .5]
    assert scope['source']['scope_opening_available_count'] == 436
    assert scope['source']['scope_opening_reporting_debt_count'] == 24
    assert scope['contract']['baseline_equity'] == 412
