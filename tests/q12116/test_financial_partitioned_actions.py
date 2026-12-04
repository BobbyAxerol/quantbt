"""Independent authored money vectors and immutable native doubles; zero accounts."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest

from quantbt import FinancialActionPlanV2, FinancialActionScopeV1, QuantBTEndpoint
from quantbt.core.financial_action import prepare_financial_action, bind_financial_action, financial_action_metrics
from quantbt.core.financial_action_cash import reconcile_action_cash
from quantbt.core.financial_action_partition import partition_pending
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from .financial_outcome_report_fixture import make_case, synthetic_rows


def plan(*accounts, currency=0):
    return FinancialActionPlanV2(actions=tuple(FinancialActionScopeV1(
        action_id='action-' + str(a), accounts=(a,), strategy_id='strategy-' + str(a))
        for a in (accounts or (7,))), reporting_currency=currency)


def pages(rows):
    return NS(rows=lambda name: tuple(deepcopy(rows.get(name, ()))),
              metadata=lambda: dict(declared_opening_at=0, requested_as_of=100,
                                    sections={name: len(values) for name, values in rows.items()}))


def metric_values(group):
    return {row['metric_id'].split('.')[-1]: row['value'] for row in group['metrics']}


def cash_rows(*, second=True, foreign=False):
    rows = synthetic_rows('NO_TRADES')
    if second:
        rows['account.plan_accounts'].append(dict(row=1, account=8, maximum_operations=100))
        for side in ('opening', 'terminal'):
            row = dict(rows['account.' + side + '_balances'][0], row=1, account=8, available=50000)
            rows['account.' + side + '_balances'].append(row)
    if foreign:
        rows['account.plan_currencies'].append(dict(row=1, currency=1, quantum='0.001',
                                                   rounding='HalfEven', principal_limit=0))
    return rows


def operation(rows, *, owner, currency, before, after, bucket='Available', kind='Fee', **extra):
    number = len(rows['account.operations'])
    op = dict(row=number, parent_row=None, operation_id=number + 100,
              source_event_id=number + 900, economic_at=number + 1,
              available_at=number + 1, definition_revision=7, kind=kind, account=owner, **extra)
    rows['account.operations'].append(op)
    posting(rows, op, owner, currency, before, after, bucket)
    return op


def posting(rows, op, owner, currency, before, after, bucket='Available'):
    rows['account.cash_postings'].append(dict(
        row=len(rows['account.cash_postings']), operation_id=op['operation_id'],
        source_event_id=op['source_event_id'], economic_at=op['economic_at'],
        available_at=op['available_at'], definition_revision=op['definition_revision'],
        account=owner, currency=currency, bucket=bucket, before_count=before, after_count=after))
    terminal = rows['account.terminal_balances']
    target = next((r for r in terminal if (r['account'], r['currency']) == (owner, currency)), None)
    if target is None:
        target = dict(row=len(terminal), account=owner, currency=currency,
                      available=0, reserved=0, locked=0, principal=0, interest=0, receivable=0, payable=0)
        terminal.append(target)
    target[bucket.lower()] = after


@pytest.mark.parametrize('bad', [[], (), (True,), (7, 7), (-1,), (1 << 32,)])
def test_scope_rejects_missing_mutable_duplicate_or_invalid_accounts(bad):
    with pytest.raises(OutcomeInvalid):
        FinancialActionScopeV1(action_id='x', accounts=bad)


def test_plan_requires_a_disjoint_before_execution_partition():
    scope = FinancialActionScopeV1(action_id='x', accounts=(7,))
    with pytest.raises(OutcomeInvalid, match='distinct action'):
        FinancialActionPlanV2(actions=(scope, scope), reporting_currency=0)
    with pytest.raises(OutcomeInvalid, match='overlapping'):
        FinancialActionPlanV2(actions=(scope, replace(scope, action_id='y')), reporting_currency=0)
    case = make_case()
    with pytest.raises(OutcomeInvalid, match='partition every'):
        prepare_financial_action(plan(7, 8), case.request)
    with pytest.raises(OutcomeInvalid, match='reporting currency differs'):
        prepare_financial_action(plan(7, currency=1), case.request)


def test_plan_identity_covers_membership_strategy_and_package_labels():
    original = plan()
    scope = original.actions[0]
    assert original.identity != replace(original, actions=(replace(scope, strategy_id='other'),)).identity
    assert original.identity != replace(original, actions=(replace(scope, package_id=1),)).identity


def test_two_owner_money_vectors_keep_profit_and_loss_separate():
    rows = cash_rows()
    operation(rows, owner=7, currency=0, before=100000, after=101992)
    operation(rows, owner=8, currency=0, before=50000, after=47992)
    opening, terminal, changes, capital, fees, units = reconcile_action_cash(pages(rows), plan(7, 8))
    assert changes == {(7, 0): 1992, (8, 0): -2008}
    assert sum(changes.values()) == -16
    assert capital == fees == {(7, 0): 0, (8, 0): 0}
    assert str(units[0]) == '1/100'


def test_cross_action_capital_is_neither_loss_nor_profit():
    rows = cash_rows()
    op = operation(rows, owner=7, currency=0, before=100000, after=99000, kind='Capital')
    posting(rows, op, 8, 0, 50000, 51000)
    rows['account.capital_flows'] = [dict(row=0, operation_id=op['operation_id'],
        economic_at=op['economic_at'], **{'from': 7, 'to': 8}, currency=0, count=1000)]
    _, _, changes, capital, _, _ = reconcile_action_cash(pages(rows), plan(7, 8))
    assert {k: changes[k] - capital[k] for k in changes} == {(7, 0): 0, (8, 0): 0}


def test_borrow_then_interest_payment_and_repayment_charges_three_once():
    rows = cash_rows(second=False)
    op = operation(rows, owner=7, currency=0, before=100000, after=100100, kind='Borrow')
    posting(rows, op, 7, 0, 0, 100, 'Principal')
    operation(rows, owner=7, currency=0, before=0, after=3, bucket='Interest', kind='AccrueInterest')
    op = operation(rows, owner=7, currency=0, before=100100, after=100097, kind='PayInterest')
    posting(rows, op, 7, 0, 3, 0, 'Interest')
    op = operation(rows, owner=7, currency=0, before=100097, after=99997, kind='Repay')
    posting(rows, op, 7, 0, 100, 0, 'Principal')
    _, terminal, delta, _, _, _ = reconcile_action_cash(pages(rows), plan())
    assert delta[7, 0] == -3
    assert partition_pending(pages(rows), plan().actions[0], {7}, terminal, 0) == []


def test_receivable_accrual_and_payment_are_one_income():
    rows = cash_rows(second=False)
    operation(rows, owner=7, currency=0, before=0, after=50, bucket='Receivable', kind='AccrueReceivable')
    op = operation(rows, owner=7, currency=0, before=100000, after=100050, kind='SettleReceivable')
    posting(rows, op, 7, 0, 50, 0, 'Receivable')
    assert reconcile_action_cash(pages(rows), plan())[2][7, 0] == 50


def test_two_currency_actual_roundtrip_needs_no_invented_fx_conversion():
    rows = cash_rows(second=False, foreign=True)
    op = operation(rows, owner=7, currency=0, before=100000, after=99000, kind='AssetConversion')
    posting(rows, op, 7, 1, 0, 2500)
    op = operation(rows, owner=7, currency=0, before=99000, after=100100, kind='AssetConversion')
    posting(rows, op, 7, 1, 2500, 0)
    _, terminal, delta, _, _, _ = reconcile_action_cash(pages(rows), plan())
    assert delta == {(7, 0): 100, (7, 1): 0}
    assert partition_pending(pages(rows), plan().actions[0], {7}, terminal, 0) == []


@pytest.mark.parametrize('bucket', ['Reserved', 'Locked', 'Principal', 'Interest', 'Receivable', 'Payable'])
def test_obligation_is_assigned_to_actual_owner_only(bucket):
    rows = cash_rows()
    operation(rows, owner=8, currency=0, before=0, after=7, bucket=bucket)
    _, terminal, _, _, _, _ = reconcile_action_cash(pages(rows), plan(7, 8))
    assert partition_pending(pages(rows), plan(7, 8).actions[0], {7, 8}, terminal, 0) == []
    assert any(bucket.lower() in name for name in partition_pending(
        pages(rows), plan(7, 8).actions[1], {7, 8}, terminal, 0))


def test_foreign_cash_is_pending_and_product_claim_does_not_disappear():
    rows = cash_rows(second=False, foreign=True)
    operation(rows, owner=7, currency=1, before=0, after=10)
    rows['carry.products.claims'] = [dict(account=7, claim_id=99, remaining=5)]
    _, terminal, _, _, _, _ = reconcile_action_cash(pages(rows), plan())
    pending = partition_pending(pages(rows), plan().actions[0], {7}, terminal, 0)
    assert 'balance:7:1:available' in pending
    assert 'carry.products.claims:7:99' in pending


def test_future_events_without_owner_authority_cannot_complete_any_action():
    rows = cash_rows()
    rows['carry.frontier'] = [dict(pending_events=1)]
    terminal = reconcile_action_cash(pages(rows), plan(7, 8))[1]
    for scope in plan(7, 8).actions:
        assert 'carry:unassigned-future-events' in partition_pending(pages(rows), scope, {7, 8}, terminal, 0)


@pytest.mark.parametrize('mutation', ['cash', 'clock', 'owner', 'duplicate', 'extra-position-owner', 'outside-scope'])
def test_missing_or_mutated_authority_is_refused(mutation):
    rows = cash_rows(second=False)
    operation(rows, owner=7, currency=0, before=100000, after=100001)
    if mutation == 'cash': rows['account.terminal_balances'][0]['available'] += 1
    if mutation == 'clock': rows['account.cash_postings'][0]['economic_at'] += 1
    if mutation == 'owner': rows['account.cash_postings'][0]['account'] = 8
    if mutation == 'duplicate': rows['account.opening_balances'].append(dict(rows['account.opening_balances'][0]))
    if mutation == 'extra-position-owner': rows['account.terminal_positions'].append(dict(account=8, instrument=0, lots=1))
    if mutation == 'outside-scope': rows['account.operations'][0]['economic_at'] = -1
    with pytest.raises(OutcomeInvalid):
        _, terminal, _, _, _, _ = reconcile_action_cash(pages(rows), plan())
        partition_pending(pages(rows), plan().actions[0], {7}, terminal, 0)


def test_imported_opening_cost_and_foreign_capital_are_not_guessed():
    rows = cash_rows(second=False, foreign=True)
    opening = dict(rows['account.opening_balances'][0], row=1, currency=1, available=10)
    rows['account.opening_balances'].append(opening)
    with pytest.raises(OutcomeUnavailable, match='foreign opening capital|Foreign opening capital'):
        reconcile_action_cash(pages(rows), plan())
    rows = cash_rows(second=False)
    rows['account.opening_positions'][0]['lots'] = 1
    with pytest.raises(OutcomeUnavailable, match='prior action history'):
        reconcile_action_cash(pages(rows), plan())


def test_public_endpoint_binds_v2_before_delegate_and_keeps_v1_money(monkeypatch):
    case = make_case()
    import quantbt.backends.financial_replay_adapter as adapter
    called = []
    def original(request):
        called.append(request)
        return case.native
    monkeypatch.setattr(adapter, 'run_financial_replay', original)
    result = QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit').backtest(
        financial_request=case.request, outcome_plan=plan())
    group = result.closed_outcomes()['closed_action']
    assert group['status'] == 'available', group
    assert metric_values(group)['closed_count'] == 1
    assert metric_values(group)['net_pnl'] == pytest.approx(19.92)
    assert metric_values(group)['win_rate'] == 1.
    assert group['source']['actions'][0]['native_fee_counts'] == {0: 8}
    assert len(called) == 1


def test_invalid_plan_refuses_before_public_execution(monkeypatch):
    case = make_case()
    import quantbt.backends.financial_replay_adapter as adapter
    def forbidden(request):
        pytest.fail('invalid partition must refuse before financial delegate')
    monkeypatch.setattr(adapter, 'run_financial_replay', forbidden)
    with pytest.raises(OutcomeInvalid, match='partition every'):
        QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit').backtest(
            financial_request=case.request, outcome_plan=plan(7, 8))


def test_v2_native_header_mutation_stays_invalid():
    case = make_case()
    result = bind_financial_action(case.result, prepare_financial_action(plan(), case.request))
    case.native.header['account_owner'] -= 1
    assert result.closed_outcomes()['closed_action']['status'] == 'invalid'


def test_corrected_fee_uses_current_replacement_but_cash_only_once():
    rows = cash_rows(second=False)
    original = operation(rows, owner=7, currency=0, before=100000, after=99995)
    correction = operation(rows, owner=7, currency=0, before=99995, after=99993,
                           kind='Correction', target=original['operation_id'], replacement_row=2)
    rows['account.operations'].append(dict(original, row=2, parent_row=1, available_at=2))
    rows['account.fees'] = [dict(operation_row=0, ordinal=0, currency=0, count=5, source_id=101),
                            dict(operation_row=2, ordinal=0, currency=0, count=7, source_id=102)]
    _, _, delta, _, costs, _ = reconcile_action_cash(pages(rows), plan())
    assert delta[7, 0] == -7
    assert costs[7, 0] == 7


def test_order_obligations_filter_selected_owner_but_validate_all_owner_masks():
    from .test_financial_action_order_authority import fixture
    from quantbt.core.financial_action_orders import order_obligations
    result = fixture(working=1)
    assert order_obligations(result, (8,), all_accounts=(7, 8))[0] == []
    assert order_obligations(result, (7,), all_accounts=(7, 8))[0] == ['order:17']
    with pytest.raises(OutcomeInvalid, match='owner'):
        order_obligations(result, (8,), all_accounts=(8,))


@pytest.mark.parametrize('field', ['lots', 'average_entry', 'realized_native_count'])
def test_terminal_position_mutation_cannot_manufacture_completion(field):
    case = make_case()
    result = bind_financial_action(case.result, prepare_financial_action(plan(), case.request))
    case.native.rows['account.terminal_positions'][0][field] += 1
    group = result.closed_outcomes()['closed_action']
    assert group['status'] == 'invalid', group
    assert group['metrics'] == []
