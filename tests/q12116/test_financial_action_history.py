"""Literal carry-in journal/fee/ownership controls; zero financial execution."""
from dataclasses import replace
from types import MappingProxyType

import pytest

from quantbt.core.financial_action import FinancialActionBindingV1
from quantbt.core.financial_action_history import (
    FinancialActionHistoryV1, FinancialActionSegmentV1, capture_action_segment)
from quantbt.core.financial_action_plan import FinancialActionPlanV2, FinancialActionScopeV1
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from .test_financial_outcome_history import segment
from .test_financial_partitioned_actions import metric_values


def plan():
    return FinancialActionPlanV2(actions=(FinancialActionScopeV1(
        action_id='carry-action', accounts=(7,), strategy_id='owner-A'),), reporting_currency=0)


def result(which, *, action_plan=None):
    # Authored native doubles, not post-execution attribution of a real account.
    r = segment(which)
    binding = FinancialActionBindingV1(plan=action_plan or plan(),
        executed=r.metadata['financial_execution_binding_v1'])
    return replace(r, metadata=MappingProxyType({**r.metadata, 'financial_action_binding_v1': binding}))


def test_complete_action_lifetime_keeps_entry_fee_and_cost_scope():
    previous, current = result(0), result(1)
    assert current.closed_outcomes()['closed_action']['status'] == 'unavailable'
    joined = current.with_action_history(previous)
    group = joined.closed_outcomes()['closed_action']
    assert group['status'] == 'available', group
    values = metric_values(group)
    assert values['closed_count'] == 1 and values['net_pnl'] == pytest.approx(19.92)
    assert values['win_rate'] == 1.
    assert group['source']['actions'][0]['native_fee_counts'] == {0: 8}
    assert group['contract']['baseline_time_ns'] == 0
    assert group['source']['history']['scope'] == 'COMPLETE_PHYSICAL_ACTION_LIFETIME'
    assert len(group['source']['history']['segments']) == 2
    assert current.closed_outcomes()['closed_action']['status'] == 'unavailable'
    # Mixed action history does not claim a position-episode closed trade source.
    assert joined.closed_outcomes()['status'] == 'unavailable'


def test_native_owner_changes_do_not_erase_stable_logical_action_membership():
    a, b = result(0), result(1)
    assert a.native.header['account_owner'] != b.native.header['account_owner']
    assert b.with_action_history(a).closed_outcomes()['closed_action']['status'] == 'available'


def test_missing_duplicate_reversed_and_mutable_history_refuse():
    a, b = result(0), result(1)
    with pytest.raises(ValueError, match='actual prior'):
        b.with_action_history()
    s = capture_action_segment(a)
    with pytest.raises(OutcomeInvalid, match='duplicate'):
        FinancialActionHistoryV1(segments=(s, s))
    with pytest.raises(OutcomeInvalid):
        FinancialActionHistoryV1(segments=[s])
    with pytest.raises((OutcomeInvalid, OutcomeUnavailable)):
        a.with_action_history(b)


@pytest.mark.parametrize('bucket', ('available', 'reserved', 'locked', 'principal', 'interest', 'receivable', 'payable'))
def test_every_imported_cash_bucket_is_checked(bucket):
    a, b = result(0), result(1)
    # The mismatch may be rejected inside this segment before the boundary.
    b.native.rows['account.opening_balances'][0][bucket] += 1
    with pytest.raises(OutcomeInvalid):
        b.with_action_history(a)


@pytest.mark.parametrize('key,value', [('lots', 4), ('average_entry', 101.), ('realized_native_count', 1)])
def test_imported_inventory_basis_and_realized_cannot_be_guessed(key, value):
    a, b = result(0), result(1)
    b.native.rows['account.opening_positions'][0][key] = value
    with pytest.raises(OutcomeInvalid):
        b.with_action_history(a)


@pytest.mark.parametrize('change', ('strategy', 'action', 'package'))
def test_before_execution_membership_cannot_change_at_import(change):
    p = plan();scope = p.actions[0]
    kwargs = {'strategy_id': 'other'} if change == 'strategy' else (
        {'action_id': 'other'} if change == 'action' else {'package_id': 1})
    changed = replace(p, actions=(replace(scope, **kwargs),))
    with pytest.raises(OutcomeInvalid, match='membership'):
        result(1, action_plan=changed).with_action_history(result(0))


def test_wrong_history_metadata_is_invalid_and_never_pass():
    b = result(1)
    bad = replace(b, metadata={**b.metadata, 'financial_action_history_v1': object()})
    assert bad.closed_outcomes()['closed_action']['status'] == 'invalid'


def test_segment_and_history_validation_never_repairs_tampered_identity():
    s = capture_action_segment(result(0))
    object.__setattr__(s, 'identity', '0' * 64)
    for _ in range(2):
        with pytest.raises(OutcomeInvalid, match='identity changed'):
            s.validate()
        assert s.identity == '0' * 64
    s = capture_action_segment(result(0));h = FinancialActionHistoryV1(segments=(s,))
    object.__setattr__(h, 'identity', '0' * 64)
    for _ in range(2):
        with pytest.raises(OutcomeInvalid, match='identity changed'):
            h.reconcile()
        assert h.identity == '0' * 64


def test_unresolved_order_authority_cannot_disappear_at_import():
    a, b = result(0), result(1)
    s = capture_action_segment(a)
    blocked = replace(s, order_facts=(('carry-action', ('order:99',), '1' * 64),))
    history = FinancialActionHistoryV1(segments=(blocked, capture_action_segment(b)))
    with pytest.raises(OutcomeUnavailable, match='full-state durable'):
        history.reconcile()


def test_explicit_action_history_cannot_be_attached_to_unbound_result():
    with pytest.raises(OutcomeUnavailable, match='before-execution'):
        result(1).with_action_history(segment(0))


def test_capture_is_detached_from_later_mutable_native_double():
    a = result(0);s = capture_action_segment(a);before = s.pages.rows('account.terminal_balances')
    a.native.rows['account.terminal_balances'][0]['available'] -= 100
    s.validate()
    assert s.pages.rows('account.terminal_balances') == before


def rewritten_segment(s, *, opening=None, mutation=None):
    from quantbt.core.financial_outcome_pages import FinancialAuditPagesV1, _encode, _decode
    header = s.pages.metadata()
    rows = {n: [_decode(row) for row in values] for n, values in s.pages.section_rows}
    if mutation is not None:
        mutation(header, rows)
    request = s.binding.executed.request
    if opening is not None:
        header['declared_opening_at'] = opening
        request = replace(request, opening_ns=opening)
    header['sections'] = {n: len(v) for n, v in rows.items()}
    pages = FinancialAuditPagesV1(metadata_json=_encode(header),
        section_rows=tuple((n, tuple(_encode(r) for r in values)) for n, values in rows.items()))
    executed = replace(s.binding.executed, request=request, audit_header_json=_encode(header))
    return replace(s, pages=pages, binding=replace(s.binding, executed=executed))


@pytest.mark.parametrize('opening', (14, 16))
def test_overlap_or_unobserved_gap_cannot_be_called_complete(opening):
    a, b = capture_action_segment(result(0)), capture_action_segment(result(1))
    b = rewritten_segment(b, opening=opening)
    with pytest.raises(OutcomeInvalid, match='contiguous'):
        FinancialActionHistoryV1(segments=(a, b)).reconcile()


@pytest.mark.parametrize('section,key,value', [
    ('account.plan_currencies', 'quantum', '0.1'),
    ('account.plan_currencies', 'rounding', 'Floor'),
    ('account.plan_instruments', 'multiplier', '2'),
    ('account.plan_instruments', 'quantity_quantum', '2'),
    ('account.plan_accounts', 'maximum_operations', 999),
])
def test_exact_native_units_and_limits_survive_owner_change(section, key, value):
    a, b = capture_action_segment(result(0)), capture_action_segment(result(1))
    def mutate(header, rows):
        rows[section][0][key] = value
    b = rewritten_segment(b, mutation=mutate)
    with pytest.raises(OutcomeInvalid, match='definition/unit/limit'):
        FinancialActionHistoryV1(segments=(a, b)).reconcile()


def test_pending_funding_rights_block_import_instead_of_becoming_equity_profit():
    from .financial_funded_report_fixture import make_funded_case
    def mutate(header, rows, trace):
        rows['carry.entitlements'][0]['paid'] = False
    case = make_funded_case(change_raw=mutate)
    accounts = tuple(r['account'] for r in case.native.rows['account.plan_accounts'])
    p = FinancialActionPlanV2(actions=(FinancialActionScopeV1(action_id='funded', accounts=accounts),), reporting_currency=0)
    binding = FinancialActionBindingV1(plan=p, executed=case.result.metadata['financial_execution_binding_v1'])
    r = replace(case.result, metadata={**case.result.metadata, 'financial_action_binding_v1': binding})
    captured = capture_action_segment(r)
    assert any(p.startswith('funding:') for p in captured.boundary_obligations())
