"""Funding corrections after physical flat, reopening and cold restore."""

from dataclasses import replace
from hashlib import sha256
import pytest
from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.backends.financial_stream_adapter import (
    NativeFinancialStreamSessionV2 as Session,
)
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_shared_owned_orders import fills, wallets


def _plan(side, reverse, rate, horizon, single=False):
    positions = [("a", 6), ("b", 4)][:: (-1 if reverse else 1)]
    steps = [
        (owner, 11 + i * 3, -1, qty, True) for i, (owner, qty) in enumerate(positions)
    ]
    if side:
        steps.append(("b", 18, side, 3, False))
    orders, quotes, owners = [], [], []
    for i, (owner, t, sign, qty, reduce) in enumerate(steps):
        if t <= horizon:
            orders.append(_command(70 + i, t, 0, sign, qty, 100, reduce_only=reduce))
            owners.append((70 + i, "b" if single else owner))
        if t + 1 <= horizon:
            quotes.append(_quote(10 + i, t + 1, sign, qty, 100))
    base = gross(
        tuple(orders), tuple(quotes), opening_lots=10, horizon=horizon
    ).financial
    book = base.order_bundle
    profile = replace(
        book.profile,
        submit_latency_ns=0,
        amend_latency_ns=1,
        cancel_latency_ns=1,
        feedback_latency_ns=1,
    )
    carry = [
        _event(501, 7, "funding_entitlement", (0, 0, 999), reference="100"),
        _event(
            502, 8, "funding_payment", (501,), rate="0.03", received=10, causes=(501,)
        ),
    ]
    if horizon >= 21:
        carry.append(
            CarryEvent(
                503,
                "funding_correction",
                (502,),
                21,
                21,
                503,
                0,
                rate=rate,
                revision=1,
                received_at=24,
                causes=(502,),
            )
        )
    return SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(
            financial=replace(
                base,
                order_bundle=replace(book, profile=profile),
                carry_bundle=CarryBundle(tuple(carry)),
            )
        ),
        command_owners=tuple(owners),
        opening_splits=() if single else ((0, 0, "a", 6), (0, 0, "b", 4)),
        pooled_maintenance=(),
        opening_owners=((0, 0, "b"),) if single else (),
        reduction_policy="opening_only" if single else "received_release_v2",
    )


@pytest.mark.parametrize("side", [0, 1, -1])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("rate,cash", [("-0.02", 20), ("0", 0), ("0.01", -10)])
def test_correction_follows_fixing_after_both_reductions(side, reverse, rate, cash):
    if side == -1:
        with pytest.raises(ValueError, match="independent owners cannot consume"):
            _plan(side, reverse, rate, 40)
    single = side == -1
    p = _plan(side, reverse, rate, 40, single)
    result = p.simulate()
    # Both reductions filled before the optional new exposure. The payment
    # still belongs to the owners who held the ten lots at fixing.
    closed = [-4, -6] if reverse else [-6, -4]
    assert [row.signed_lots for row in fills(result)] == closed + (
        [3 * side] if side else []
    )

    for owner in ["b"] if single else ["a", "b"]:
        assert result.received_lots(17)[0, 0, "net", owner] == 0
        assert result.received_lots(40)[0, 0, "net", owner] == (
            3 * side if owner == "b" else 0
        )
    (bill,) = result.funding
    assert dict(bill.payment.entitled_lots) == (
        {"b": 10} if single else {"a": 6, "b": 4}
    )
    assert dict(bill.payment.amount_counts) == (
        {"b": cash} if single else {"a": cash * 6 // 10, "b": cash * 4 // 10}
    )
    assert (bill.payment.revision, bill.payment.received_at) == (1, 24)
    assert wallets(result)[0, 1] == (20000 + cash, 0)
    for cut in (17, 22):
        pre = _plan(side, reverse, rate, cut, single)
        with Session(pre.financial_request) as sess:
            _advance(sess)
            data = sess.checkpoint(
                caller_schema="flat.v1", caller_state=p.identity.encode()
            )
        sess, state = Session.restore(
            pre.financial_request,
            data,
            expected_sha256=sha256(data).hexdigest(),
            caller_schema="flat.v1",
        )
        with sess:
            sess.append(p.financial_request, expected_generation=0)
            _advance(sess)
            cold = p.reconcile(
                sess.result(finalize=True), expected_plan_identity=state.decode()
            )
        assert cold.receipts == result.receipts and cold.funding == result.funding
        assert (
            wallets(cold) == wallets(result)
            and cold.physical.nav == result.physical.nav
        )
