"""Physical fills and funding with independent exact virtual count oracles."""

from dataclasses import replace
from hashlib import sha256
from itertools import permutations

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio.netted_intents import NettedAlphaIntentsV1, NettedTargetBatchV1
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_bb_native_causal_session import PX, book_rows, native_request
from tests.q12116.test_netted_alpha_intents import CALLER, INTENTS, market
from tests.test_mac_p11_joint import _opportunity, _qualified_request


def _actor(request, *, opening=INTENTS, batches=()):
    return NettedAlphaIntentsV1(financial_request=request, account=0, symbol=0, opening=dict(opening),
                              opening_mark_ticks=PX, gross_lot_cap=240, batches=batches)


def _run(request, make, *, cut=None, policy="SEQUENTIAL_FEEDBACK"):
    actor = make()
    owner = NativeFinancialStreamSessionV2(request, feedback_policy=policy)
    try:
        while (view := owner.advance_orders()) is not None:
            context = FinancialOrderContext(view, 8)
            actor.on_order_event(context)
            owner.submit_orders(context._finished_commands(None))
            if view.received_at == cut:
                packet = owner.checkpoint(caller_schema=CALLER, caller_state=actor.snapshot_state())
                owner.close()
                owner, state = NativeFinancialStreamSessionV2.restore(request, packet,
                    expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER,
                    feedback_policy=policy)
                actor = make()
                actor.restore_state(state)
                cut = None
        assert cut is None
        return actor, owner.result(finalize=True)
    finally:
        owner.close()


def _funding_payload(fixing_at, available, *, rate="0.001", revised=False):
    events = (
        CarryEvent(601, "funding_entitlement", (0, 0, 80), fixing_at, available, 701, 0, reference="100"),
        CarryEvent(602, "funding_payment", (601,), available + 1, available + 1, 701, 1,
                   rate=rate, received_at=30, causes=(601,)),
    )
    if revised:
        events += (CarryEvent(603, "funding_correction", (602,), 28, 28, 701, 2, rate="0.002",
                              revision=1, received_at=31, causes=(602,)),)
    return events


@pytest.mark.parametrize("fixing_at, available", [(9, 9), (9, 20), (12, 12)])
@pytest.mark.parametrize("revised", [False, True])
def test_funding_uses_actual_sleeves_at_fixing_and_not_the_receipt_position(fixing_at, available, revised):
    base = market().financial
    orders = replace(base.order_bundle, decision_times=(3, 12, 17, 35))
    request = _qualified_request(replace(base, order_bundle=orders,
        carry_bundle=CarryBundle(_funding_payload(fixing_at, available, revised=revised))))
    open_ = NettedTargetBatchV1(decision_at=3, expires_at=11, reference_ticks=PX, reference_received_at=2,
                                limit_ticks=PX, targets=INTENTS)
    transfer = NettedTargetBatchV1(decision_at=12, expires_at=35, reference_ticks=PX, reference_received_at=11,
        limit_ticks=PX, targets=(("1h", 20), ("4h", -80), ("6h", 140)))
    make = lambda: _actor(request, opening=tuple((key, 0) for key, _ in INTENTS), batches=(open_, transfer))
    actor, result = _run(request, make, cut=17)
    assert {key: row.lots for key, row in actor.accounts.items()} == {"1h": 20, "4h": -80, "6h": 140}
    funding, = actor.financial_attribution(result).funding
    assert funding.entitled_lots == INTENTS
    factor = 2 if revised else 1
    assert funding.amount_counts == (("1h", -12 * factor), ("4h", 8 * factor), ("6h", -4 * factor))
    assert (funding.fixing_at, funding.received_at, funding.revision) == (fixing_at, 31 if revised else 30, int(revised))
    assert result.nav == 20_000 - 2 - 8 * factor


def _closeout_request(depth, *, side=1):
    mark = 80 if side > 0 else 120
    px = 82 if side > 0 else 118
    quote = replace(_opportunity(1, at=11, symbol=0, side=-side, price=px * 10_000, lots=max(depth, 1)),
                    maximum_age_ns=2)
    check = maintenance_check(event_id=605, source_id=705, source_sequence=0, at=9, account=0, symbol=0,
        order_id=1001, task_id=1001, command_id=1001, maximum_lots=80, limit_ticks=px * 10_000, causes=(602,))
    events = (CarryEvent(604, "mark", (0, 10_000), 6, 6, 704, 0, reference=str(mark)),
              *_funding_payload(7, 7, rate="0.001" if side > 0 else "-0.001"), check)
    template = native_request(times=(), opportunities=(quote,) if depth else (), carry=events).financial
    fees = market().financial.order_bundle.instruments[0].taker_fees
    orders = template.order_bundle
    return _qualified_request(replace(template, opening_positions=((0, 0, side * 80, 100.0, 0),),
        opening_balances=((0, 0, (1650, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(orders, instruments=(replace(orders.instruments[0], taker_fees=fees),))))


@pytest.mark.parametrize("side", (1, -1), ids=("net-long", "net-short"))
@pytest.mark.parametrize("depth", (0, 32, 80), ids=("no-fill", "partial-closeout", "flat"))
def test_native_maintenance_uses_real_fills_and_preserves_offsets(side, depth):
    request = _closeout_request(depth, side=side)
    opening = tuple((owner, side * lots) for owner, lots in INTENTS)
    actor, result = _run(request, lambda: _actor(request, opening=opening), cut=30)
    proof = actor.financial_attribution(result)
    assert proof.funding[0].amount_counts == (("1h", -12), ("4h", 8), ("6h", -4))
    first = depth * 120 // 160
    other = depth - first
    expected = {"1h": side * (120 - first), "4h": -side * 80, "6h": side * (40 - other)}
    assert {key: item.lots for key, item in actor.accounts.items()} == expected
    if depth:
        lot, = proof.liquidation_fills
        assert lot.order_id == 1001 and lot.received_at == 14
        assert lot.portions == (("1h", -side * first, 1), ("6h", -side * other, 1))
        assert lot.realized_quote_counts == (("1h", -18 * first), ("6h", -18 * other))
    else:
        assert proof.liquidation_fills == ()
    cash, = book_rows(result, "account.terminal_balances")
    assert cash["available"] == 1650 - 8 - 18 * depth - (2 if depth else 0)
    assert result.nav == cash["available"] - 20 * (80 - depth)


def test_public_native_attribution_deterministic_under_owner_order_and_scope():
    request = _closeout_request(32)
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
        accounting_backend="native_currency_v1")
    captured = set()
    for permutation in permutations(INTENTS):
        actor = _actor(request, opening=permutation)
        result = endpoint.simulate(financial_request=request, strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
        proof = actor.financial_attribution(result)
        captured.add((proof.liquidation_fills[0].portions, proof.funding[0].amount_counts))
    assert len(captured) == 1
    mismatched = _actor(_closeout_request(80))
    with pytest.raises(OutcomeInvalid, match="does not bind"):
        mismatched.financial_attribution(result)


def test_funding_receipt_wakes_a_new_target_after_the_native_partial_closeout():
    request = _closeout_request(32)
    base = request.financial
    opportunity = _opportunity(2, at=32, symbol=0, side=-1, price=82 * 10_000, lots=8)
    orders = replace(base.order_bundle, opportunities=(*base.order_bundle.opportunities, opportunity))
    request = _qualified_request(replace(base, order_bundle=orders, as_of=40))
    batch = NettedTargetBatchV1(decision_at=30, expires_at=40, reference_ticks=82 * 10_000,
        reference_received_at=29, limit_ticks=82 * 10_000, targets=(("1h", 88), ("4h", -80), ("6h", 32)))
    actor, result = _run(request, lambda: _actor(request, batches=(batch,)), cut=30)
    proof = actor.financial_attribution(result)
    assert proof.funding[0].entitled_lots == INTENTS
    assert proof.liquidation_fills[0].portions == (("1h", -24, 1), ("6h", -8, 1))
    assert actor.outstanding_target_times == ()
    assert {name: row.lots for name, row in actor.accounts.items()} == {"1h": 88, "4h": -80, "6h": 32}
    assert book_rows(result, "account.terminal_positions")[0]["lots"] == 40


def test_net_flat_funding_does_not_create_a_virtual_cashflow():
    base = native_request(times=(10, 35), carry=_funding_payload(7, 7)).financial
    request = _qualified_request(base)
    actor, result = _run(request, lambda: _actor(request, opening=(("a", 3), ("b", -3))))
    funding, = actor.financial_attribution(result).funding
    assert funding.entitled_lots == (("a", 3), ("b", -3))
    assert funding.amount_counts == (("a", 0), ("b", 0))
    assert book_rows(result, "account.cash_postings") == []


def test_funding_wake_cannot_transfer_lots_before_closeout_receipt():
    base = _closeout_request(32).financial
    events = tuple(replace(row, received_at=12) if row.kind == "funding_payment" else row
                   for row in base.carry_bundle.events)
    request = _qualified_request(replace(base, carry_bundle=CarryBundle(events)))
    batch = NettedTargetBatchV1(decision_at=12, expires_at=20, reference_ticks=PX, reference_received_at=10,
        limit_ticks=PX, targets=(("1h", 80), ("4h", -80), ("6h", 80)))
    actor, result = _run(request, lambda: _actor(request, batches=(batch,)), cut=12)
    assert actor.outstanding_target_times == (12,)
    assert actor.internal_transfers == ()
    assert actor.financial_attribution(result).liquidation_fills[0].portions == (("1h", -24, 1), ("6h", -8, 1))


def test_netting_and_bb_refuse_a_physical_hedge_binding_at_ingress(monkeypatch):
    from tests.q12116.test_hedge_order_lifecycle import hedge_case
    from upgrade.causal_bb_session import BBMarket, BBNativeIntents

    request = hedge_case(horizon=0)
    with pytest.raises(ValueError, match="NET account"):
        _actor(request, opening=(("a", 0), ("b", 0)))
    caps = tuple(sorted((*request.handshake.required_capabilities, "financial_stream_committed_risk_report_v1")))
    request = replace(request, handshake=replace(request.handshake, required_capabilities=caps))
    actor = BBNativeIntents((BBMarket(0, 0, "1", "1", "1", (), (), maximum_lots=100),))

    def forbidden(*args, **kwargs):
        pytest.fail("physical HEDGE must be refused before native session creation")

    monkeypatch.setattr(NativeFinancialStreamSessionV2, "__init__", forbidden)
    with pytest.raises(ValueError, match="NET account"):
        actor.open(request)


@pytest.mark.parametrize("cut", [None, 8, 30])
@pytest.mark.parametrize("policy", [None, "SEQUENTIAL_FEEDBACK", "SEALED_BATCH_FEEDBACK"])
def test_transfer_at_order_feedback_is_bound_to_the_exact_callback(cut, policy):
    quote = replace(_opportunity(1, at=4, symbol=0, side=1, price=PX, lots=10), maximum_age_ns=2)
    request = _qualified_request(native_request(times=(3, 8, 30, 35), opportunities=(quote,),
                                                carry=_funding_payload(10, 10)).financial)
    batches = tuple(NettedTargetBatchV1(decision_at=t, expires_at=t + 5, reference_ticks=PX,
                    reference_received_at=t - 1, limit_ticks=PX, targets=(("a", a), ("b", 10 - a)))
                    for t, a in [(3, 10), (8, 0), (30, 10)])
    actor, result = _run(request, lambda: _actor(request, opening=(("a", 0), ("b", 0)), batches=batches),
                         cut=cut, policy=policy)
    bill, = actor.financial_attribution(result).funding
    assert dict(bill.entitled_lots).get("b") == 10
    assert dict(bill.amount_counts).get("b") == -1
    first, second = actor.internal_transfers
    assert (first.decision_at, second.decision_at) == (8, 30)
    for forged in {first.decision_event_id - 2, (1 << 56) + 2, second.decision_event_id} - {first.decision_event_id}:
        actor._transfers[0] = replace(first, decision_event_id=forged)
        with pytest.raises(OutcomeInvalid, match="decision clock"):
            actor.financial_attribution(result)


@pytest.mark.parametrize("cut", [None, 30])
def test_exact_callback_for_generated_decision_after_funding_receipt(cut):
    request = _closeout_request(32)
    batch = NettedTargetBatchV1(decision_at=30, expires_at=40, reference_ticks=82 * 10_000,
        reference_received_at=29, limit_ticks=82 * 10_000, targets=(("1h", 86), ("4h", -80), ("6h", 42)))
    actor, result = _run(request, lambda: _actor(request, batches=(batch,)), cut=cut, policy=None)
    transfer, = actor.internal_transfers
    assert (transfer.seller, transfer.buyer, transfer.lots) == ("1h", "6h", 10)
    assert transfer.callback_id != transfer.decision_event_id
    assert actor.financial_attribution(result).funding[0].entitled_lots == INTENTS
    actor._transfers[0] = replace(transfer, decision_event_id=transfer.callback_id)
    with pytest.raises(OutcomeInvalid, match="decision clock"):
        actor.financial_attribution(result)
    for forged in (transfer.callback_id + 1, transfer.decision_event_id):
        actor._transfers[0] = replace(transfer, callback_id=forged)
        with pytest.raises(OutcomeInvalid, match="decision clock"):
            actor.financial_attribution(result)
