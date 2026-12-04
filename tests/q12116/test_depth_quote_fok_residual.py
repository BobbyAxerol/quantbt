"""Check quote FOK atomicity with actual cash, fee and shared-depth oracles."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee

from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request

from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance


def _request(unit, budget, levels, *, cap=1000, fee=0, tif='fok'):
    scheduled = place(10, 2, tif=tif, price=200)
    first = replace(scheduled, command=replace(scheduled.command, demand_unit=unit, demand_count=budget))
    second = place(11, 3, tif='ioc', price=100, lots=1)
    raw = request([book_event(1, 1, levels=tuple((-1, p, q) for p, q in levels))], [first, second])
    orders = raw.order_bundle
    fees = (OrderExecutionFee(currency=0, basis='quote_notional', rate='0', minimum_count=fee),) if fee else ()
    instrument = replace(orders.instruments[0], maximum_lots=cap, maker_fees=fees, taker_fees=fees)
    return replace(raw, order_bundle=replace(orders, instruments=(instrument,)))


def _audited(raw, at):
    plan = FinancialAuditPlanV1(opening_at=0, maximum_operations=96, maximum_cash_postings=512,
        maximum_position_postings=256, maximum_state_cells=128, maximum_auxiliary_rows=4096)
    bundle = raw.order_bundle
    orders = replace(bundle, scheduled_commands=tuple(row for row in bundle.scheduled_commands if row.available_at <= at))
    request_at = replace(raw, order_bundle=orders, as_of=at, carry_bundle=CarryBundle(()))
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(request_at, audit_plan=plan))


def _assert_book(result, expected, fee):
    assert fills(result) == expected
    cost = sum(price*lots+fee for _, price, lots in expected)
    quantity = sum(lots for _, _, lots in expected)
    rows = result.financial_audit_page('account.terminal_balances', 0)['rows']
    assert [(row['available'], row['reserved']) for row in rows] == [(20_000-cost, 0), (quantity, 0)]
    fees = result.financial_audit_page('account.fees', 0)['rows']
    assert [row['count'] for row in fees] == ([fee]*len(expected) if fee else [])
    liquidity = result.native.order_execution.liquidity
    assert dict(zip(liquidity.counter_names, liquidity.counters, strict=True))['lots_consumed'] == quantity


def _run(raw):
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', profile='audit', backend='rust',
                                          accounting_backend='native_currency_v1')
    return endpoint.simulate(financial_request=_audited(raw, 3))


@pytest.mark.parametrize('unit,fee', (('quote_notional', 0), ('quote_fee_inclusive', 1)))
@pytest.mark.parametrize('levels,cap,budget', (
    (((100, 1), (101, 4)), 1000, 200),
    (((100, 4),), 2, 350),
), ids=('depth-shortage', 'order-lot-cap'))
def test_quote_fok_affordable_residual_leaves_money_and_depth_for_next_order(unit, fee, levels, cap, budget):
    raw = _request(unit, budget+2*fee, levels, cap=cap, fee=fee)
    result = _run(raw)
    _assert_book(result, [(11, 100, 1)], fee)
    assert 'FOK_INSUFFICIENT_ELIGIBLE_QUANTITY' in result.native.order_execution.report_reasons
    assert result.native.order_execution.order_quantities.reshape(-1, 8)[0][6] == budget+2*fee


@pytest.mark.parametrize('unit,fee', (('quote_notional', 0), ('quote_fee_inclusive', 1)))
@pytest.mark.parametrize('tif,budget,expected', (
    ('fok', 250, [(10, 100, 1), (10, 101, 1)]),
    ('fok', 201, [(10, 100, 1), (10, 101, 1)]),
    ('ioc', 200, [(10, 100, 1)]),
), ids=('unspendable-dust', 'full-budget', 'ioc-partial'))
def test_fok_keeps_economic_dust_and_ioc_keeps_partial_fill(unit, fee, tif, budget, expected):
    raw = _request(unit, budget+2*fee, ((100, 1), (101, 4)), fee=fee, tif=tif)
    _assert_book(_run(raw), expected, fee)


@pytest.mark.parametrize('unit,fee', (('quote_notional', 0), ('quote_fee_inclusive', 1)))
def test_pending_quote_fok_restores_depth_with_single_suffix_consumption(unit, fee):
    raw = _request(unit, 200+2*fee, ((100, 1), (101, 4)), fee=fee)
    root = _audited(raw, 1)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        owner.append(_audited(raw, 3), expected_generation=0)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, state = NativeFinancialStreamSessionV2.restore(root, packet, expected_sha256=sha256(packet).hexdigest(),
                                                        caller_schema=CALLER_SCHEMA)
    with owner:
        assert state == CALLER_BYTES
        _advance(owner)
        _assert_book(owner.result(finalize=True), [(11, 100, 1)], fee)
        assert owner.continuation_work()['physical_suffix'].original_nonzero_fills == 1
