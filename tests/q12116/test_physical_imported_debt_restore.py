"""Repayment and client receipt preserve the imported action lifetime."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.outcome_source import OutcomeInvalid

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from .test_physical_action_imported_receipts import _first_owner, _imported_requests, _values
from .test_physical_action_receipts import _actions


def _loan_requests(cross, horizon):
    from quantbt.core.financial_replay import FinancialOperation

    clean, current, plan = _imported_requests(horizon, cross=cross)
    currencies = (replace(clean.financial.currencies[0], principal_limit=30),clean.financial.currencies[1])
    first_cash = (0, 0, (120, 0, 0, 20, 4, 0, 0))
    cash=(first_cash,*current.financial.opening_balances[1:])
    borrowed=(FinancialOperation(701,701,'borrow',(0,0,20),1,1,definition_revision=1),
              FinancialOperation(702,702,'accrue_interest',(0,0,4),2,2,definition_revision=1))
    paid=(FinancialOperation(703,703,'repay',(0,0,20),24,24,definition_revision=1),
          FinancialOperation(704,704,'pay_interest',(0,0,4),30,30,definition_revision=1))
    def ordered(rows):
        return tuple(sorted(rows,key=lambda op: (op.available_at,op.operation_id)))
    prior=replace(clean,financial=replace(clean.financial,currencies=currencies,
        operations=ordered((*clean.financial.operations,*borrowed))))
    second=replace(current,financial=replace(current.financial,currencies=currencies,
        opening_balances=cash,operations=ordered((*current.financial.operations,
            *(op for op in paid if op.available_at<=horizon)))))
    return prior,second,plan


def _through(terminal, horizon):
    financial = terminal.financial
    return replace(terminal, financial=replace(financial, as_of=horizon,
        operations=tuple(op for op in financial.operations if op.available_at <= horizon),
        carry_bundle=replace(financial.carry_bundle,
            events=tuple(row for row in financial.carry_bundle.events if row.available_at <= horizon))))


def _restore(root, checkpoint, config):
    restored, tag = NativeFinancialStreamSessionV2.restore(root, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=CALLER_SCHEMA, **config)
    assert tag == CALLER_BYTES
    return restored


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_imported_principal_and_interest_are_owned_across_restore(cross):
    prior, terminal, plan = _loan_requests(cross, 38)
    owner0 = _first_owner(prior, plan).with_action_fx_basis((prior,))
    prefix = owner0.action_prefix_for_import()
    root, middle = (_through(terminal, at) for at in (17, 33))
    config = dict(execution_source='recorded_reports', outcome_plan=plan, imported_action_prefix=prefix)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, saved, config) as owner:
        assert owner.continuation_work()['inherited_nonzero_fills'] == 2
        clocks = tuple(FinancialInputClockV2(operation_id=identity, source_id=identity, source_sequence=0)
                       for identity in (50, 51, 703, 704))
        owner.append(middle, financial_clocks=clocks, expected_generation=0)
        assert _advance(owner) == [29, 30, 31, 33]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 2
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, saved, config) as owner:
        assert owner.continuation_work()['inherited_nonzero_fills'] == 4
        owner.append(terminal, expected_generation=1)
        assert _advance(owner) == [36]
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        final = owner.result(finalize=True).with_action_fx_basis((root, middle, terminal))
    actions = _actions(final)
    assert [(a['completion']['terminal_at_ns'], a['reporting_net_count']) for a in actions.values()] == [(36,119),(33,-99)]
    assert _values(final.closed_outcomes()['closed_action']) == [2,20,12,.5]
    assert _values(final.closed_outcomes(start_ns=34,end_ns=38)['closed_action']) == [1,119,5,1.]
    assert [(row['account'],row['currency'],row['available'],row['principal'],row['interest'])
            for row in final.financial_audit_page('account.terminal_balances',0)['rows']] == [
        (0,0,419,0,0),(0,1,0,0,0),(1,0,201,0,0),(1,1,0,0,0)]


def test_imported_liabilities_require_original_lifetime_authority():
    prior, terminal, plan = _loan_requests(False, 38)
    root = _through(terminal, 17)
    with pytest.raises(OutcomeInvalid, match='complete prior action history'):
        NativeFinancialStreamSessionV2(root, execution_source='recorded_reports', outcome_plan=plan)
    predecessor = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    first, *other = root.financial.opening_balances
    account, currency, counts = first
    bad = replace(root, financial=replace(root.financial, opening_balances=(
        (account,currency,(*counts[:4],0,*counts[5:])),*other)))
    with pytest.raises(OutcomeInvalid, match='seven-bucket opening continuity mismatch'):
        NativeFinancialStreamSessionV2(bad, execution_source='recorded_reports', outcome_plan=plan,
                                       imported_action_prefix=predecessor)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_paid_interest_is_one_cost_and_close_waits_for_its_own_receipt(cross):
    from .test_physical_action_receipts import _run

    prior, final, plan = _loan_requests(cross, 38)
    saved = _first_owner(prior, plan).with_action_fx_basis((prior,))
    before = _through(final, 33)
    early = _run(before, plan).with_action_history(saved).with_action_fx_basis(before)
    alpha, beta = _actions(early).values()
    assert alpha['completion']['status'] == 'open'
    assert any(r.startswith('client-receipt:') for r in alpha['completion']['pending_obligation_ids'])
    assert beta['completion']['terminal_at_ns'] == 33
    assert _values(early.closed_outcomes()['closed_action']) == [1,-99,7,0.]
    settled = _run(final, plan).with_action_history(saved).with_action_fx_basis(final)
    scope = settled.closed_outcomes(start_ns=23,end_ns=38)['closed_action']
    assert _values(scope) == [2,20,12,.5]
    assert scope['contract']['baseline_equity'] == 826
    assert _actions(settled)['alpha']['native_debt_counts'] == {
        'borrowed_principal_count': 20, 'repaid_principal_count': 20,
        'accrued_interest_count': 4, 'paid_interest_count': 4,
    }


@pytest.mark.parametrize('field', ('quantum', 'principal_limit'))
def test_imported_stream_rejects_native_currency_definition_drift_before_owner(field):
    prior, terminal, plan = _loan_requests(False, 38)
    prefix = _first_owner(prior, plan).with_action_fx_basis((prior,)).action_prefix_for_import()
    root = _through(terminal, 17)
    quote, base = root.financial.currencies
    replacement = {'quantum': '2', 'principal_limit': 40}[field]
    misbound = replace(root, financial=replace(root.financial, currencies=(replace(quote, **{field: replacement}), base)))
    with pytest.raises(OutcomeInvalid, match='currency units disagree|native definition/unit/limit continuity mismatch'):
        NativeFinancialStreamSessionV2(misbound, execution_source='recorded_reports', outcome_plan=plan,
                                       imported_action_prefix=prefix)
