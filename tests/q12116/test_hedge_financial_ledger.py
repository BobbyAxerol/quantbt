"""Shared-cash hedge oracles and one-way packet compatibility."""
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

SCHEMA = "quantbt.test.hedge.v1"
CALLER = b"shared-cash"


def request(*, hedge=True, as_of=30, marker=True, late_invalid_close=False):
    # Import only on the hedge route so the same Net root is usable with the predecessor.
    orders = ((101, 10, "100", "long"), (102, -6, "110", "short"))
    if late_invalid_close:
        orders += ((103, -11, "104", "long"),)
    operations = []
    for operation_id, quantity, price, side in orders:
        at = (operation_id - 100) * 10
        if hedge:
            from quantbt.core.financial_hedge import position_fill_by_side
            operation = position_fill_by_side(
                operation_id=operation_id, source_event_id=operation_id + 100, account=0, instrument=0,
                position_side=side, lots=quantity, price=price, economic_at=at, available_at=at,
                fees=((0, 100, operation_id + 100),))
        else:
            operation = FinancialOperation(operation_id, operation_id + 100, "position_fill",
                                           (0, 0, quantity), at, at, price=price,
                                           fees=((0, 100, operation_id + 100),))
        operations.append(operation)
    events = ()
    if hedge and marker:
        from quantbt.core.financial_hedge import hedge_order_sides
        events = (hedge_order_sides(account=0, symbol=0, started_at=0),)
    fx = (FinancialPrice(1., 0, 0, maximum_age_ns=1_000),)
    marks = (FinancialPrice(105., 0, 0, maximum_age_ns=1_000),)
    risk = RiskRequest(RiskFrame(as_of, 0, fx, marks),
                       (RiskProfile(0, 11, 0, 0, 0, 1_000, "gross",
                                    (CollateralSchedule(0, (CollateralTier(None, 1.),)),),
                                    MarginParameters(.05, .01)),))
    return FinancialAuditedReplayRequestV2(
        accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        instruments=(FinancialInstrument(0, "1"),), operations=tuple(operations),
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
        as_of=as_of, reporting_currency=0, fx=fx, marks=marks, risk_request=risk,
        retention="audit", carry_bundle=CarryBundle(events),
        audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=256, maximum_cash_postings=256,
                                      maximum_position_postings=256, maximum_state_cells=2048,
                                      maximum_auxiliary_rows=1024))


def replay(value):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=value))


def drain(owner):
    for _ in range(16):
        if owner.advance_orders() is None:
            return
        owner.submit_orders(())
    pytest.fail("native financial owner did not drain")


def packet(value):
    envelope = FinancialExecutionRequestV1(financial=value)
    with NativeFinancialStreamSessionV2(envelope) as owner:
        drain(owner)
        return owner.checkpoint(caller_schema=SCHEMA, caller_state=CALLER)


def restore(value, payload):
    return NativeFinancialStreamSessionV2.restore(
        FinancialExecutionRequestV1(financial=value), payload, expected_sha256=sha256(payload).hexdigest(),
        caller_schema=SCHEMA)


def expect_two_legs(result):
    cash, = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert cash["available"] == 99_800
    assert result.nav == 1078
    actual, = result.native.risk_summary()["actual"]["units"]
    assert (actual["gross_exposure"], actual["initial_margin"], actual["maintenance_margin"]) == pytest.approx(
        (1680, 84, 16.8))
    positions = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert {row["position_side"]: (row["account"], row["instrument"], row["lots"], row["average_entry"])
            for row in positions} == {"long": (0, 0, 10, 100), "short": (0, 0, -6, 110)}
    assert list(result.native.position_sides) == [1, 2]
    postings = result.financial_audit_page("account.position_postings", 0)["rows"]
    assert [(row["position_side"], row["after_lots"]) for row in postings] == [("long", 10), ("short", -6)]


def test_public_two_legs_share_cash_and_gross_margin():
    expect_two_legs(replay(request()))


def test_side_and_mode_are_preserved_across_detached_restore():
    root = request()
    payload = packet(root)
    assert payload.startswith(b"QBTFC003")
    detached, caller = restore(root, payload)
    assert caller == CALLER
    with detached:
        expect_two_legs(detached.result(finalize=True))
    with pytest.raises((RuntimeError, ValueError)):
        restore(request(hedge=False), payload)


def test_net_packet_preserves_wire_and_single_position():
    root = request(hedge=False)
    payload = packet(root)
    assert payload.startswith(b"QBTFC002")
    detached, caller = restore(root, payload)
    assert caller == CALLER
    with detached:
        positions = detached.result(finalize=True).financial_audit_page("account.terminal_positions", 0)["rows"]
        assert len(positions) == 1
        assert positions[0]["lots"] == 4 and "position_side" not in positions[0]
    with pytest.raises((RuntimeError, ValueError)):
        restore(request(), payload)


def test_hedge_requires_explicit_root_and_cannot_reverse_a_leg():
    with pytest.raises(ValueError, match="UNSUPPORTED_FINANCIAL_HEDGE"):
        replay(request(marker=False))
    with pytest.raises((ValueError, RuntimeError)):
        replay(request(late_invalid_close=True))


def test_stream_rejects_hedge_mode_change_without_replacing_net_checkpoint():
    net = FinancialExecutionRequestV1(financial=request(hedge=False))
    hedge = FinancialExecutionRequestV1(financial=request())
    with NativeFinancialStreamSessionV2(net) as owner:
        drain(owner)
        before = owner.checkpoint(caller_schema=SCHEMA, caller_state=CALLER)
        with pytest.raises((RuntimeError, ValueError), match="cannot change hedge mode"):
            owner.append(hedge, expected_generation=0)
        assert owner.checkpoint(caller_schema=SCHEMA, caller_state=CALLER) == before
