"""Read native opportunity eligibility from order, fee and cash audit facts."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee, OrderExecutionOpportunity
from quantbt.core.order_execution_rules import OrderExecutionFeeProfile, OrderExecutionFeeSchedule, OrderExecutionFeeTier

from tests.liquidity_q12109.test_public_depth import fills, place, request

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance


def _quote(identity, known_at, *, age, lots=2, role='taker'):
    return OrderExecutionOpportunity(event_id=identity, liquidity_id=identity, source_id=70,
        source_sequence=identity, economic_at=known_at, available_at=known_at, received_at=known_at,
        side=1, symbol=0, lots=lots, price_ticks=100, role=role, maximum_age_ns=age)


def _audited(raw, horizon, *, opening=0):
    orders = raw.order_bundle
    before = lambda rows: tuple(row for row in rows if row.available_at <= horizon)
    raw = replace(raw, as_of=horizon, carry_bundle=CarryBundle(()), order_bundle=replace(orders,
        scheduled_commands=before(orders.scheduled_commands), opportunities=before(orders.opportunities)))
    audit = FinancialAuditPlanV1(opening_at=opening, maximum_operations=96, maximum_cash_postings=256,
        maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=4096)
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=audit))


def _simulate(request):
    route = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                       accounting_backend='native_currency_v1')
    return route.simulate(financial_request=request)


def _quote_request(unit, budget, fee, *, tif='fok', depth=2, horizon=12):
    first = place(10, 4, price=100, tif=tif)
    first = replace(first, command=replace(first.command, demand_unit=unit, demand_count=budget))
    second = place(11, 5, price=100, tif='ioc', lots=1)
    second = replace(second, command=replace(second.command, account=1))
    base = request((), (first, second))
    bundle = base.order_bundle
    fee_rule = OrderExecutionFee(currency=0, basis='quote_notional', rate='0', minimum_count=fee)
    instrument = replace(bundle.instruments[0], maximum_lots=2, maker_fees=(fee_rule,), taker_fees=(fee_rule,))
    orders = replace(bundle, profile=replace(bundle.profile, submit_latency_ns=2, feedback_latency_ns=1),
        instruments=(instrument,), liquidity_bundle=None, opportunities=(_quote(1, 3, age=10, lots=depth),))
    raw = replace(base, accounts=(0, 1), opening_balances=(*base.opening_balances, (1, 0, (20000, 0, 0, 0, 0, 0, 0))),
                  order_bundle=orders)
    return _audited(raw, horizon)


def _assert_books(result, expected, fees):
    assert fills(result) == [(identity, 100, lots) for identity, _, lots in expected]
    cash = {0: 20000, 1: 20000}
    inventory = {0: 0, 1: 0}
    for _, owner, lots in expected:
        cash[owner] -= 100 * lots + fees
        inventory[owner] += lots
    audit = result.financial_audit_page('account.terminal_balances', 0)['rows']
    actual = {(row['account'], row['currency']): (row['available'], row['reserved']) for row in audit}
    for owner in cash:
        assert actual.get((owner, 0), (0, 0)) == (cash[owner], 0)
        assert actual.get((owner, 1), (0, 0)) == (inventory[owner], 0)
    assert [row['count'] for row in result.financial_audit_page('account.fees', 0)['rows'] if row['count']] == (
        [fees] * len(expected) if fees else [])


@pytest.mark.parametrize('unit,fee', (('quote_notional', 0), ('quote_fee_inclusive', 1)))
@pytest.mark.parametrize('tif,budget,depth,expected', (
    ('fok', 350, 2, [(11, 1, 1)]), ('fok', 350, 1, [(11, 1, 1)]),
    ('fok', 250, 2, [(10, 0, 2)]), ('fok', 200, 2, [(10, 0, 2)]), ('ioc', 350, 2, [(10, 0, 2)]),
), ids=('lot-cap', 'capacity', 'true-dust', 'exact', 'ioc-partial'))
def test_modeled_quote_commit_requires_a_complete_fok_budget(unit, fee, tif, budget, depth, expected):
    result = _simulate(_quote_request(unit, budget + fee, fee, tif=tif, depth=depth))
    _assert_books(result, expected, fee)
    if expected[0][0] == 11:
        assert 'FOK_INSUFFICIENT_ELIGIBLE_QUANTITY' in result.native.order_execution.report_reasons


@pytest.mark.parametrize('unit,fee', (('quote_notional', 0), ('quote_fee_inclusive', 1)))
def test_pending_quote_fok_restores_without_using_shared_lots(unit, fee):
    root = _quote_request(unit, 350 + fee, fee, horizon=4)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, caller = NativeFinancialStreamSessionV2.restore(root, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    with owner:
        assert caller == CALLER_BYTES and owner.continuation_work()['inherited_nonzero_fills'] == 0
        owner.append(_quote_request(unit, 350 + fee, fee), expected_generation=0)
        _advance(owner)
        _assert_books(owner.result(finalize=True), [(11, 1, 1)], fee)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 1


def test_rejected_fok_consults_the_next_fee_tier_without_earning_volume():
    request = _quote_request('quote_fee_inclusive', 305, 1)
    data = request.financial
    initial_fee = OrderExecutionFee(currency=0, basis='quote_notional', rate='0', minimum_count=5)
    profile = OrderExecutionFeeProfile(account=0, currency=0, opening_volume_count=0, schedules=(
        OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0, tiers=(
            OrderExecutionFeeTier(minimum_committed_count=0, taker_fees=(initial_fee,)),
            OrderExecutionFeeTier(minimum_committed_count=200, taker_fees=()),
        )),
    ))
    result = _simulate(FinancialExecutionRequestV1(financial=replace(data,
        order_bundle=replace(data.order_bundle, fee_profiles=(profile,)))))
    _assert_books(result, [(11, 1, 1)], 1)
    assert result.native.order_execution.fee_volume_counts.tolist() == [0]


def _post_only_request(published_at, max_age, *, horizon=2200):
    opening = published_at - 1
    maker = place(10, 2000, price=100, lots=1, post_only=True)
    base = request((), (maker,))
    fee = OrderExecutionFee(currency=0, basis='quote_notional', rate='0', minimum_count=1)
    binding = replace(base.order_bundle.instruments[0], maker_fees=(fee,), taker_fees=(fee,))
    orders = replace(base.order_bundle, started_at=opening, instruments=(binding,), liquidity_bundle=None,
        opportunities=(_quote(1, published_at, age=max_age), _quote(2, 2100, age=0, lots=1, role='maker')))
    raw = replace(base, accounts=(0, 1), opening_balances=(*base.opening_balances, (1, 0, (20000, 0, 0, 0, 0, 0, 0))),
                  order_bundle=orders)
    return _audited(raw, horizon, opening=opening)


@pytest.mark.parametrize('published_at,max_age,expected', (
    (1900, 100, []), (1900, 99, [(10, 0, 1)]), (-(1 << 63) + 101, (1 << 63) - 1, [(10, 0, 1)]),
), ids=('exact-expiry', 'expired', 'wide-clock-gap'))
def test_post_only_admission_uses_exchange_opportunity_age(published_at, max_age, expected):
    result = _simulate(_post_only_request(published_at, max_age))
    _assert_books(result, expected, 1)
    assert ('POST_ONLY_WOULD_TAKE' in result.native.order_execution.report_reasons) is not bool(expected)
