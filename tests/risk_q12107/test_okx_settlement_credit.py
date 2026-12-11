"""Quote-authorized linear cash credit and UPL conversion on the native ledger."""

from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.okx_carry import OKX_FORCED_REPAY_UPL_CAPABILITY, okx_forced_repayment
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.risk import OKX_DERIVATIVE_BORROW_CAPABILITY, OkxAccountAutoBorrowProfileV1
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

from .test_okx_derivative_mr8 import account_policy, linear_loss_grid, loan_event, qualify, wallet


def account_with_lots(horizon, lots=1, cash=3):
    data = qualify(account_policy(cash=cash, coin=4, horizon=horizon, modeled_grids=linear_loss_grid).financial)
    return replace(data, opening_positions=((0, 0, -2, 10., 0), (0, 1, lots, 100., 0)))


def with_credit(data, enabled):
    if not enabled:
        return data
    initial = data.order_bundle.initial_risk
    old, = initial.profiles
    profiles = (OkxAccountAutoBorrowProfileV1(**{
        field.name: getattr(old, field.name) for field in fields(OkxAccountAutoBorrowProfileV1) if field.init
    }),)
    return replace(data, order_bundle=replace(data.order_bundle, initial_risk=replace(initial, profiles=profiles)),
                   risk_request=replace(data.risk_request, profiles=profiles))


def ioc(horizon, *, enabled=True, capacity=30, maximum_age=50, limit=90, cash=3):
    data = with_credit(account_with_lots(horizon, lots=2, cash=cash), enabled)
    terms = loan_event(90, 1, "borrow_terms", (0, 1, 10, 0, capacity, 0, maximum_age))
    order = _command(40, 8, 0, -1, 2, limit, tif="ioc", reduce_only=True)
    order = replace(order, command=replace(order.command, symbol=1))
    quote = replace(_quote(65, 7, -1, 1, limit), symbol=1, maximum_age_ns=4)
    primary, linear = data.order_bundle.instruments
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="2", minimum_count=0)
    orders = replace(data.order_bundle, instruments=(primary, replace(linear, maker_fees=(fee,), taker_fees=(fee,))),
                     scheduled_commands=(order,) if horizon >= 8 else (),
                     opportunities=(quote,) if horizon >= 7 else ())
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=orders, carry_bundle=CarryBundle((terms,))))


def test_draw_at_actual_partial_fill_covers_only_settlement_loss_and_fee_after_restore():
    prefix = ioc(6)
    assert OKX_DERIVATIVE_BORROW_CAPABILITY in prefix.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        before = owner.result()
        snapshot = owner.checkpoint(caller_schema="hp13.okx.credit", caller_state=b"no finance yet")
    assert wallet(before, 1)["principal"] == 0
    restored, caller = NativeFinancialStreamSessionV2.restore(prefix, snapshot,
        expected_sha256=sha256(snapshot).hexdigest(), caller_schema="hp13.okx.credit")
    with restored:
        assert caller == b"no finance yet"
        restored.append(ioc(20), expected_generation=0)
        _advance(restored)
        result = restored.result(finalize=True)
    assert _fills(result) == [(40, 0, 8, -1, "90")]
    rows = _rows(result, "account.operations")
    assert [(row["economic_at"], row["correlation_id"], row["count"]) for row in rows
            if row["kind"] == "Borrow"] == [(8, 40, 9)]
    assert [(fee["currency"], fee["count"]) for fee in _rows(result, "account.fees")] == [(1, 2)]
    assert (wallet(result, 1)["available"], wallet(result, 1)["principal"]) == (0, 9)
    assert _fills(_simulate(ioc(20))) == _fills(result)


@pytest.mark.parametrize("inputs", ({"enabled": False}, {"capacity": 8}, {"maximum_age": 2}))
def test_credit_refusal_posts_neither_drawing_nor_fill(inputs):
    result = _simulate(ioc(20, **inputs))
    assert not _fills(result)
    assert not _rows(result, "account.fees")
    assert not any(row["kind"] == "Borrow" for row in _rows(result, "account.operations"))
    assert (wallet(result, 1)["available"], wallet(result, 1)["principal"]) == (3, 0)


def test_fees_can_require_a_draw_when_realized_pnl_is_zero():
    result = _simulate(ioc(20, limit=100, cash=0))
    assert _fills(result) == [(40, 0, 8, -1, "100")]
    assert (wallet(result, 1)["available"], wallet(result, 1)["principal"]) == (0, 2)
    assert [(fee["currency"], fee["count"]) for fee in _rows(result, "account.fees")] == [(1, 2)]


def test_realized_credit_funds_fee_without_drawing_credit():
    result = _simulate(ioc(20, limit=110))
    assert _fills(result) == [(40, 0, 8, -1, "110")]
    assert (wallet(result, 1)["available"], wallet(result, 1)["principal"]) == (11, 0)


def upl_request(horizon, *, option_enabled=True, quota=2, quote_output=5, stale=False):
    data = account_with_lots(horizon)
    terms = loan_event(90, 1, "borrow_terms", (0, 1, 10, quota, 100, 0, 100))
    conversion = okx_forced_repayment(event_id=91, at=8, account=0, source_id=9091, source_sequence=0,
        debt=(1, quote_output), bridge=(0, quote_output), include_unrealized_loss=option_enabled)
    data = replace(data, opening_balances=((0, 0, (50, 0, 0, 0, 0, 0, 0)), *data.opening_balances))
    if stale:
        option, future = data.marks
        data = replace(data, marks=(option, replace(future, maximum_age_ns=3)))
        orders = data.order_bundle
        initial = orders.initial_risk
        old, = initial.profiles
        grid, = old.grids
        anchor = replace(grid.anchor, marks=data.marks)
        profiles = (replace(old, grids=(replace(grid, anchor=anchor),)),)
        data = replace(data, order_bundle=replace(orders, initial_risk=replace(initial, profiles=profiles, frame=anchor)),
                       risk_request=replace(data.risk_request, profiles=profiles, frame=replace(anchor, as_of=horizon)))
    carry = CarryBundle((terms, conversion) if horizon >= 8 else (terms,))
    return FinancialExecutionRequestV1(financial=replace(data, carry_bundle=carry))


def test_unrealized_loss_can_trigger_cash_conversion_without_inventing_a_principal():
    prefix, suffix = upl_request(5), upl_request(20)
    assert OKX_FORCED_REPAY_UPL_CAPABILITY in suffix.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema="hp13.okx.upl", caller_state=b"prior")
    restored, state = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="hp13.okx.upl")
    with restored:
        assert state == b"prior"
        restored.append(suffix, expected_generation=0)
        _advance(restored)
        result = restored.result(finalize=True)
    rows = _rows(result, "account.operations")
    assert [(row["kind"], row["economic_at"]) for row in rows] == [("AssetConversion", 8)]
    assert (wallet(result, 1)["available"], wallet(result, 1)["principal"]) == (8, 0)
    assert wallet(result, 0)["available"] == 45


@pytest.mark.parametrize("inputs", ({"option_enabled": False}, {"quota": 7}, {"quote_output": 6}, {"stale": True}))
def test_unrealized_loss_conversion_respects_mode_free_quota_size_and_mark_clock(inputs):
    result = _simulate(upl_request(20, **inputs))
    assert not _rows(result, "account.operations")
    assert wallet(result, 1)["available"] == 3
    assert wallet(result, 0)["available"] == 50
