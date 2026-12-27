"""Cross-check signed costs, transfers and forced reductions against one ledger."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1, NettedTargetBatchV1
from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionFee
from .test_modeled_immediate_match_frontier import _command, _event, _quote
from .test_oma_ordinary_margin import gross
from .test_same_tick_feedback import reconcile
from .test_shared_owned_orders import fills, wallets
from .test_netted_risk_attribution import (
    _actor,
    _run,
    _closeout_request,
    _funding_payload,
)
from .test_netted_alpha_intents import market, PX, book_rows
from tests.test_mac_p11_joint import _qualified_request


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fix", [5, 6, 7, 10, 11])
@pytest.mark.parametrize("maker", [0, 1])
@pytest.mark.parametrize("clip", [1, 3])
def test_reduction_and_peer_add_share_one_bill_but_not_fees(side, fix, maker, clip):
    # Owner A reduces an opening position. B adds to the same NET side.
    orders = (
        _command(10, 1, 0, -side, clip, 100, reduce_only=True),
        _command(20, 7, 0, side, 4, 100),
    )
    quotes = tuple(
        replace(_quote(i + 1, t, d, n, 100), role="maker" if i == maker else "taker")
        for i, (t, d, n) in enumerate(((6, -side, clip), (10, side, 4)))
    )
    fee = OrderExecutionFee(
        currency=1, basis="native_per_lot", rate="2", minimum_count=0
    )
    req = gross(orders, quotes, opening_lots=side * 5, fees=(fee,))
    book = req.financial.order_bundle
    instr = replace(book.instruments[0], maker_fees=(replace(fee, rate="-1"),))
    carry = (
        _event(501, fix, "funding_entitlement", (0, 0, 120), reference="100"),
        _event(
            502, 16, "funding_payment", (501,), rate="0.01", received=25, causes=(501,)
        ),
    )
    req = replace(
        req,
        financial=replace(
            req.financial,
            order_bundle=replace(book, instruments=(instr,)),
            carry_bundle=CarryBundle(carry),
        ),
    )
    shared = SharedNettingV1.from_orders(
        financial_request=req,
        command_owners=((10, "a"), (20, "b")),
        opening_splits=((0, 0, "a", 3 * side), (0, 0, "b", 2 * side)),
    )
    out = reconcile(shared) if fix == 10 else shared.simulate()
    fees = (clip * (-1 if maker == 0 else 2), 4 * (-1 if maker == 1 else 2))
    assert [(r.owner, r.signed_lots, r.report.fees) for r in fills(out)] == [
        ("a", -side * clip, ((1, fees[0]),)),
        ("b", side * 4, ((1, fees[1]),)),
    ]
    held = (side * (3 - clip * int(fix > 6)), side * (2 + 4 * int(fix > 10)))
    (bill,) = out.funding
    assert bill.payment.entitled_lots == (("a", held[0]), ("b", held[1]))
    assert bill.payment.amount_counts == (("a", -held[0]), ("b", -held[1]))
    for cut in (8, 9, 12, 13, 25):
        assert out.received_lots(cut) == {
            (0, 0, "net", "a"): side * (3 - clip * int(cut >= 9)),
            (0, 0, "net", "b"): side * (2 + 4 * int(cut >= 13)),
        }
    nav = 20000 - sum(held) - sum(fees)
    assert wallets(out) == {(0, 1): (nav, 0)}
    assert out.physical.nav == nav


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("depth", [1, 7, 33, 79, 80])
@pytest.mark.parametrize("first", [23, 61, 97])
@pytest.mark.parametrize("cut", [None, 30])
def test_odd_closeout_does_not_debit_opposite_sleeve(side, depth, first, cut):
    # Gross 200, net 80. Only the two sleeves on the distressed side participate.
    opening = (
        ("z", side * (140 - first)),
        ("counter", -60 * side),
        ("a", side * first),
    )
    req = _closeout_request(depth, side=side)
    actor, result = _run(req, lambda: _actor(req, opening=opening), cut=cut)
    proof = actor.financial_attribution(result)
    (closed,) = proof.liquidation_fills
    a = depth * first // 140
    expected = {"a": a, "z": depth - a}
    assert dict(closed.realized_quote_counts) == {
        k: -18 * v for k, v in expected.items() if v
    }
    assert {name: -side * q for name, q, _ in closed.portions} == {
        k: v for k, v in expected.items() if v
    }
    assert sum(f for _, _, f in closed.portions) == 2
    assert dict(proof.funding[0].amount_counts) == {
        "a": -(first // 10),
        "counter": first // 10 - int((first - 60) / 10),
        "z": int((first - 60) / 10) - 8,
    }
    total = 0
    for k, n in opening:
        row = actor.accounts[k]
        done = expected.get(k, 0)
        assert row.lots == n - side * done
        assert row.quote_fee_counts == dict((k, f) for k, _, f in closed.portions).get(
            k, 0
        )
        mark = 100 - 20 * side
        gross = -18 * done - 20 * (n * side - done)
        assert row.gross_mark_pnl_tick_lots(mark * 10000) == gross * 10000
        total += gross - row.quote_fee_counts
    assert result.nav == 1650 - 8 + total


@pytest.mark.parametrize("fix,available", [(9, 9), (9, 20), (12, 12), (13, 20)])
@pytest.mark.parametrize("revised", [False, True])
@pytest.mark.parametrize("cut", [None, 12, 17])
@pytest.mark.parametrize("name", ["a", "z"])
def test_internal_transfer_at_different_reference_never_mints_nav(
    fix, available, revised, cut, name
):
    # Cross 20 @97, external 80 @100, then transfer 120 @103.
    peer = "z" if name == "a" else "a"
    first = ((name, 100), (peer, -20))
    last = ((name, -20), (peer, 100))
    root = market(rate="-1").financial
    events = _funding_payload(fix, available, revised=revised)
    req = _qualified_request(
        replace(
            root,
            order_bundle=replace(root.order_bundle, decision_times=(3, 12, 17, 35)),
            carry_bundle=CarryBundle(events),
        )
    )
    batches = tuple(
        NettedTargetBatchV1(
            decision_at=t,
            expires_at=end,
            reference_ticks=price * 10000,
            reference_received_at=t - 1,
            limit_ticks=PX,
            targets=targets,
        )
        for t, end, price, targets in [(3, 11, 97, first), (12, 35, 103, last)]
    )
    actor, result = _run(
        req,
        lambda: _actor(req, opening=((name, 0), (peer, 0)), batches=batches),
        cut=cut,
    )
    assert [
        (r.seller, r.buyer, r.lots, r.price_ticks) for r in actor.internal_transfers
    ] == [(peer, name, 20, 970000), (name, peer, 120, 1030000)]
    (trade,) = actor.fill_allocations
    assert trade.portions == ((name, 80, -80),)
    (bill,) = actor.financial_attribution(result).funding
    lots = first if fix <= 12 else last
    factor = 1 + int(revised)
    assert dict(bill.entitled_lots) == dict(lots)
    assert dict(bill.amount_counts) == {k: -(n // 10) * factor for k, n in lots}
    assert bill.received_at == 30 + int(revised)
    for k, n in last:
        row = actor.accounts[k]
        assert row.lots == n
        assert row.quote_fee_counts == (-80 if k == name else 0)
        assert row.gross_mark_pnl_tick_lots(PX) == (420 if k == name else -420) * 10000
    (wallet,) = book_rows(result, "account.terminal_balances")
    assert result.nav == wallet["available"] == 20000 + 80 - 8 * factor
