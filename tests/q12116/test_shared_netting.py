"""Two independent alpha clocks share one native wallet under partial delivery."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import NettedMarketV1, NettedNavBatchV1, NettedTargetBatchV1, SharedNettingV1
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_bb_native_causal_session import PX, book_rows, fill_rows, native_request
from tests.test_mac_p11_joint import _opportunity, _qualified_request


def request(*, cash=20_000, multiplier="1", quantity="1", liquidity=7, carry=(), fee=2):
    quotes = tuple(replace(_opportunity(i+1, at=4, symbol=i, side=1, price=PX, lots=lots),
                           maximum_age_ns=2) for i, lots in enumerate((liquidity, 100)))
    base = native_request(markets=2, times=(3, 12, 17, 28, 35), opportunities=quotes).financial
    rule = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee)
    bindings = tuple(replace(row, taker_fees=(rule,), quantity_quantum=quantity if row.symbol else "1")
                     for row in base.order_bundle.instruments)
    definitions = (base.instruments[0], replace(base.instruments[1], multiplier=multiplier, quantity_quantum=quantity))
    return _qualified_request(replace(base, instruments=definitions, carry_bundle=CarryBundle(carry),
        order_bundle=replace(base.order_bundle, instruments=bindings),
        opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),)))


def weights(at, a, b):
    return NettedNavBatchV1(decision_at=at, expires_at=at+9, reference_ticks=PX,
        reference_received_at=at-1, maximum_age_ns=1, limit_ticks=PX, weights_bps=(("B", b), ("A", a)))


def market(symbol, *batches, cap=250):
    return NettedMarketV1(symbol=symbol, opening=(("A", 0), ("B", 0)), opening_mark_ticks=PX,
                           gross_lot_cap=cap, batches=batches)


def run(req, markets):
    actor = SharedNettingV1(financial_request=req, markets=markets)
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
                                            accounting_backend="native_currency_v1")
    result = endpoint.simulate(financial_request=req, strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
    return actor, result


@pytest.mark.parametrize("multiplier,quantity,lots", [("1", "1", 20), ("10", "1", 2), ("10", "0.5", 4)])
@pytest.mark.parametrize("reverse", [True, False])
def test_same_wallet_internal_cross_partial_and_signed_fees(multiplier, quantity, lots, reverse):
    req = request(multiplier=multiplier, quantity=quantity)
    markets = (market(0, weights(3, 1000, -500)), market(1, weights(3, 500, 500)))
    actor, result = run(req, markets[::-1] if reverse else markets)
    assert fill_rows(result) == [(200000, 5, 7, Fraction(100)), (200002, 5, lots, Fraction(100))]
    assert actor.sizing_receipts[0] == ((3, "20000.0", (("A", 20), ("B", -10))),)
    assert actor.sizing_receipts[1][0][1] == "20000.0"
    assert {owner: book.lots for owner, book in actor.accounts[0].items()} == {"A": 17, "B": -10}
    assert actor.fill_allocations[0][0].portions == (("A", 7, 2),)
    assert actor.fill_allocations[1][0].portions == (("A", lots//2, 1), ("B", lots//2, 1))
    assert actor.internal_transfers[0][0].lots == 10 and not actor.internal_transfers[1]
    assert sum(row["count"] for row in book_rows(result, "account.fees")) == 4
    assert result.nav == 19996
    proof = actor.financial_attribution(result)
    assert proof[0].execution_identity == proof[1].execution_identity
    assert proof[0].audit_identity == proof[1].audit_identity
    assert not proof[0].funding and not proof[1].funding


def test_active_margin_is_shared_and_does_not_depend_on_input_permutation():
    req = request(cash=250, liquidity=10, fee=1)
    targets = NettedTargetBatchV1(decision_at=3, reference_received_at=2, expires_at=10,
                                 reference_ticks=PX, limit_ticks=PX, targets=(("A", 10), ("B", 0)))
    pair = (market(0, targets), market(1, targets))
    for markets in (pair, pair[::-1]):
        actor, result = run(req, markets)
        assert fill_rows(result) == [(200000, 5, 10, Fraction(100))]
        assert actor.accounts[1]["A"].lots == 0
        assert actor.accounts[0]["A"].lots == 10
        assert not actor.outstanding_target_times[1]
        assert result.nav == 249
        actor.financial_attribution(result)


@pytest.mark.parametrize("rate,after", [("0.01", 19986), ("-0.01", 20006)])
@pytest.mark.parametrize("cut", [None, 3, 12, 17])
def test_same_instrument_funding_and_sizing_at_receipt_across_restore(rate, after, cut):
    # Entitlement on 20/-10 at t9. The t10 payment is not visible at t12 or t17.
    events = (
        CarryEvent(601, "funding_entitlement", (0, 0, 10), 9, 9, 701, 0, reference="100"),
        CarryEvent(602, "funding_payment", (601,), 10, 10, 701, 1,
                   rate=rate, received_at=22, causes=(601,)),
    )
    req = request(carry=events, liquidity=10)
    pair = (market(0, weights(3, 1000, -500)),
            market(1, weights(3, 500, 500), weights(12, 1000, 0), weights(28, 1000, 0)))
    if cut is None:
        actor, result = run(req, pair)
    else:
        actor = SharedNettingV1(financial_request=req, markets=pair)
        session = NativeFinancialStreamSessionV2(req, feedback_policy="SEQUENTIAL_FEEDBACK")
        try:
            while (view := session.advance_orders()) is not None:
                nav = (session.received_nav_at_pending_decision(view.decision_id, view.event_id)
                       if actor.needs_received_nav(view.received_at) else None)
                context = FinancialOrderContext(view, 8, received_nav=nav)
                actor.on_order_event(context)
                session.submit_orders(context._finished_commands(None))
                if view.received_at == cut:
                    packet = session.checkpoint(caller_schema="test.shared.v1", caller_state=actor.snapshot_state())
                    session.close()
                    session, saved = NativeFinancialStreamSessionV2.restore(
                        req, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema="test.shared.v1",
                        feedback_policy="SEQUENTIAL_FEEDBACK")
                    actor = SharedNettingV1(financial_request=req, markets=pair[::-1])
                    actor.restore_state(saved)
                    assert actor.snapshot_state() == saved
                    cut = None
            assert cut is None
            result = session.result(finalize=True)
        finally:
            session.close()
    assert actor.sizing_receipts[1][1:] == (
        (12, "19996.0", (("A", 19), ("B", 0))),
        (28, str(float(after)), (("A", after//1000), ("B", 0))),
    )
    proof = actor.financial_attribution(result)
    assert not proof[1].funding
    bill, = proof[0].funding
    assert bill.entitled_lots == (("A", 20), ("B", -10))
    sign = -1 if rate.startswith("-") else 1
    assert bill.amount_counts == (("A", -20 * sign), ("B", 10 * sign))
    assert result.nav == after
    assert sum(book.lots for book in actor.accounts[1].values()) == 20


def test_allocation_refuses_wrong_identity_stale_reference_and_virtual_overcommit():
    req = request()
    one = market(0, weights(3, 1000, 0))
    with pytest.raises(ValueError, match="exactly once"):
        SharedNettingV1(financial_request=req, markets=(one, one))
    with pytest.raises(ValueError, match="stale sizing"):
        replace(weights(3, 1000, 0), reference_received_at=1)
    with pytest.raises(ValueError, match="duplicate"):
        replace(weights(3, 1000, 0), weights_bps=(("A", 1), ("A", 2)))
    with pytest.raises(ContractError, match="VIRTUAL_GROSS_CAP"):
        run(req, (one, market(1, weights(3, 1000, -1000), cap=39)))
    with pytest.raises(ContractError, match="NETTING_NAV_UNAVAILABLE"):
        weights(3, 1000, 0).resolve(None, Fraction(1))


def test_fee_history_survives_internal_transfer_and_disagrees_with_mutated_caller():
    import json
    from quantbt.core.outcome_source import OutcomeInvalid

    req = request()
    pair = (market(0, weights(3, 1000, -500)), market(1, weights(3, 500, 500)))
    actor, result = run(req, pair)
    saved = json.loads(actor.snapshot_state())
    state = json.loads(saved[0][1])
    state["books"]["A"]["quote_fee_counts"] += 1
    state["books"]["B"]["quote_fee_counts"] -= 1
    saved[0][1] = json.dumps(state)
    original = actor.snapshot_state()
    with pytest.raises(OutcomeInvalid, match="signed fees"):
        actor.restore_state(json.dumps(saved).encode())
    assert actor.snapshot_state() == original
    actor.financial_attribution(result)


@pytest.mark.parametrize("reverse", (True, False))
@pytest.mark.parametrize("partial", (True, False))
def test_p0_contested_capacity_with_700_used_200_pending_and_two_requests(reverse, partial):
    from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, OrderCapitalReceipt
    from tests.test_mac_p10_capital import _apply, _resources

    controller = CapitalController(("A", "B", "C"), 1200)
    for alpha, count in (("A", 150), ("B", 150), ("C", 900)):
        _apply(controller, CapitalIntent("grant"+alpha, "grant", alpha, count))
    _apply(controller, CapitalIntent("prior", "reserve", "C", 200, order_id=9),
           resources=_resources(2, headroom=300, margins=(("C", 700),)))
    controller.observe_order_receipt(OrderCapitalReceipt(1, "C", 9, "accepted", 200, 0))
    intents = tuple(CapitalIntent("new"+key, "reserve", key, 80, allow_partial=partial, order_id=oid)
                    for oid, key in enumerate(("A", "B"), 10))
    # Account cap=1,000, independently of the 1,200 owner claims.
    state = _resources(3, headroom=100, margins=(("C", 700),))
    decisions = controller.apply(intents[::-1] if reverse else intents, resources=state,
                                 expected_version=controller.view().version)
    assert [row.accepted_count for row in decisions] == [80, 20 if partial else 0]
    controller.observe_order_receipt(OrderCapitalReceipt(2, "A", 10, "accepted", 80, 0))
    controller.observe_order_receipt(OrderCapitalReceipt(3, "A", 10, "partial", 40, 40))
    assert controller.view().holds["A", 10] == 40
    saved = controller.checkpoint()
    cold = CapitalController.restore(saved, expected_sha256=sha256(saved).hexdigest())
    for current in (controller, cold):
        current.observe_order_receipt(OrderCapitalReceipt(4, "A", 10, "canceled", 0, 40))
        assert current.view().holds.get(("A", 10), 0) == 0
        assert current.view().holds["C", 9] == 200
        assert current.view().holds.get(("B", 11), 0) == (20 if partial else 0)
    assert cold.checkpoint() == controller.checkpoint()
