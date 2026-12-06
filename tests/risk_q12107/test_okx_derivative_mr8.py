"""Native fee, realized cash and repayment oracles for OKX MR8."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.okx_carry import OKX_FORCED_REPAY_CAPABILITY, okx_forced_repayment
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.risk import OKX_DERIVATIVE_MR8_CAPABILITY, CollateralTier, OkxLoanScheduleV1, OkxStressFrameV1
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

from .test_venue_account_successor import account_policy, loan_event, okx_point


def qualify(data, *, enabled=True):
    risk = data.order_bundle.initial_risk
    profile, = risk.profiles
    loan = OkxLoanScheduleV1(currency=1, initial_rate=.25, maintenance=(CollateralTier(None, .10),))
    profile = replace(profile, loans=(loan, *profile.loans), derivative_mr8=enabled)
    orders = replace(data.order_bundle, initial_risk=replace(risk, profiles=(profile,)))
    currencies = list(data.currencies)
    currencies[1] = replace(currencies[1], principal_limit=500)
    return replace(data, currencies=tuple(currencies), order_bundle=orders,
                   risk_request=replace(data.risk_request, profiles=(profile,)))


def wallet(result, currency):
    rows = _rows(result, "account.terminal_balances")
    return next(row for row in rows if row["currency"] == currency)


def linear_loss_grid(anchor, scenarios):
    loss = replace(anchor.marks[1], value=90.)
    return (OkxStressFrameV1(anchor=replace(anchor, marks=(anchor.marks[0], loss)),
                             scenarios=scenarios, deltas=(.5, None)),)


def loss_request(horizon, *, enabled=True):
    data = account_policy(cash=30, coin=4, horizon=horizon, modeled_grids=linear_loss_grid).financial
    data = qualify(data, enabled=enabled)
    order = _command(40, 3, 0, -1, 1, 90, reduce_only=True)
    order = replace(order, command=replace(order.command, symbol=1))
    quote = replace(_quote(65, 12, -1, 1, 90), symbol=1)
    primary, linear = data.order_bundle.instruments
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="2", minimum_count=0)
    orders = replace(data.order_bundle, instruments=(primary, replace(linear, maker_fees=(fee,), taker_fees=(fee,))),
                     scheduled_commands=(order,), opportunities=(quote,) if horizon >= 12 else ())
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=orders))


def test_mr8_carries_working_fee_to_realized_cash_exactly_once_through_cold_restore():
    initial = loss_request(10)
    assert OKX_DERIVATIVE_MR8_CAPABILITY in initial.handshake.required_capabilities
    legacy = okx_point(_simulate(loss_request(10, enabled=False)))
    assert "MR8_derivative_deficit_usd" not in dict(legacy.venue_components)
    with NativeFinancialStreamSessionV2(initial) as owner:
        _advance(owner)
        pending = owner.result()
        packet = owner.checkpoint(caller_schema="hp12.okx.mr8", caller_state=b"working")
    pending_components = dict(okx_point(pending).venue_components)
    assert pending_components["MR8_derivative_deficit_usd"] == 2.
    assert pending_components["MR8_IM_usd"] == .5
    assert pending_components["MR8_MM_usd"] == pytest.approx(.2)
    assert wallet(pending, 1)["principal"] == 0
    assert not _rows(pending, "account.fees")

    restored, state = NativeFinancialStreamSessionV2.restore(initial, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="hp12.okx.mr8")
    with restored:
        assert state == b"working"
        restored.append(loss_request(30), expected_generation=0)
        _advance(restored)
        filled = restored.result(finalize=True)
    assert [(fee["currency"], fee["count"]) for fee in _rows(filled, "account.fees")] == [(1, 2)]
    assert wallet(filled, 1)["available"] == 18
    assert wallet(filled, 1)["principal"] == 0
    assert dict(okx_point(filled).venue_components)["MR8_derivative_deficit_usd"] == 2.


def repayment_request(horizon, *, coin=4, output=100, principal=250, interest=0, collateral_debt=0):
    terms = loan_event(80, 1, "borrow_terms", (0, 1, 10, 100, 500, 0, 1000))
    sale = okx_forced_repayment(event_id=81, at=6, account=0, source_id=9001, source_sequence=0,
                                debt=(1, output), bridge=(0, output), collateral_sale=(2, 1))
    direct = okx_forced_repayment(event_id=82, at=12, account=0, source_id=9001, source_sequence=1,
                                   debt=(1, 50), bridge=(0, 50))
    events = tuple(event for event in (terms, sale, direct) if event.available_at <= horizon)
    data = qualify(account_policy(cash=0, coin=coin, horizon=horizon).financial)
    return FinancialExecutionRequestV1(financial=replace(data, opening_balances=(
        (0, 0, (50, 0, 0, 0, 0, 0, 0)), (0, 1, (0, 0, 0, principal, interest, 0, 0)),
        (0, 2, (coin, 0, 0, collateral_debt, 0, 0, 0)),
    ), carry_bundle=CarryBundle(events)))


def test_forced_repayment_uses_bounded_bridge_and_stops_at_quota_after_restore():
    prefix = repayment_request(8, principal=240, interest=10)
    assert OKX_FORCED_REPAY_CAPABILITY in prefix.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        intermediate = owner.result()
        packet = owner.checkpoint(caller_schema="hp12.okx.frp", caller_state=b"one-sale")
    assert wallet(intermediate, 2)["available"] == 3
    assert wallet(intermediate, 0)["available"] == 50
    assert wallet(intermediate, 1)["principal"] == 150
    restored, state = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="hp12.okx.frp")
    with restored:
        assert state == b"one-sale"
        restored.append(repayment_request(30, principal=240, interest=10), expected_generation=0)
        _advance(restored)
        result = restored.result(finalize=True)
    rows = _rows(result, "account.operations")
    assert [(row["kind"], row["economic_at"]) for row in rows
            if row["kind"] in ("AssetConversion", "PayInterest", "Repay")] == [
        ("AssetConversion", 6), ("AssetConversion", 6), ("PayInterest", 6), ("Repay", 6),
        ("AssetConversion", 12), ("Repay", 12),
    ]
    assert wallet(result, 2)["available"] == 3
    assert wallet(result, 0)["available"] == 0
    assert (wallet(result, 1)["principal"], wallet(result, 1)["interest"]) == (100, 0)


@pytest.mark.parametrize("coin,output,principal", ((0, 100, 250), (4, 151, 250), (4, 100, 100)))
def test_forced_repayment_does_not_convert_on_shortfall_oversized_quote_or_safe_debt(coin, output, principal):
    result = _simulate(repayment_request(8, coin=coin, output=output, principal=principal))
    assert not any(row["kind"] in ("AssetConversion", "Repay") for row in _rows(result, "account.operations"))
    assert wallet(result, 2)["available"] == coin
    assert wallet(result, 1)["principal"] == principal


def test_forced_repayment_does_not_spend_borrowed_collateral():
    result = _simulate(repayment_request(8, coin=1, collateral_debt=1))
    assert not any(row["kind"] in ("AssetConversion", "Repay") for row in _rows(result, "account.operations"))
    asset = wallet(result, 2)
    assert (asset["available"], asset["principal"]) == (1, 1)
    assert wallet(result, 1)["principal"] == 250
