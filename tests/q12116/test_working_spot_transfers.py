"""Working spot reductions must respect custody changes and exchange time."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialInstrument, FinancialOperation
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills

from .test_modeled_immediate_match_frontier import _event
from .test_native_maintenance_price_grid import _simulate
from .test_spot_fee_debt_frontier import maker
from .test_spot_liability_frontier import fact, replay, view


def transfer(i, at, kind, payload, *, cost=0):
    row = _event(
        i,
        at,
        "transfer_" + kind,
        payload,
        received=at + 5,
        causes=() if kind == "request" else (payload[0],),
    )
    return replace(row, fees=((0, cost, i + 2000),)) if cost else row


def account(
    route="depth",
    *,
    owned=8,
    peer=6,
    demand=18,
    fee=0,
    prints=((5, 2), (10, 30)),
    late=None,
    ops=(),
    events=(),
):
    base = maker(owned, demand, prints, route=route, step=1, charge=fee, liability=None)
    b = base.order_bundle
    if late is not None:
        depth = b.liquidity_bundle
        last = replace(depth.events[-1], economic_at=late)
        b = replace(
            b, liquidity_bundle=replace(depth, events=(*depth.events[:-1], last))
        )
    return replace(
        base,
        accounts=(0, 1),
        operations=ops,
        order_bundle=b,
        opening_balances=(
            *base.opening_balances,
            (1, 0, (500, 0, 0, 0, 0, 0, 0)),
            (1, 1, (peer, 0, 0, 0, 0, 0, 0)),
        ),
        carry_bundle=CarryBundle(events) if events else None,
    )


def change(route, kind, amount=3, **kw):
    if kind == "unlock":
        return account(
            route, ops=(fact(71, "lock", 4, 2), fact(72, "unlock", amount, 7)), **kw
        )
    if kind == "cancel":
        return account(
            route,
            events=(
                _event(71, 2, "redeem_request", (0, 1, 0, 4, 40, 4, 1), rate="100"),
                _event(72, 7, "redeem_cancel", (71,), received=12, causes=(71,)),
            ),
            **kw,
        )
    src = int(kind == "credit")
    return account(
        route,
        events=(
            transfer(71, 2, "request", (src, 1 - src, 1, 4)),
            transfer(72, 7, kind, (71, amount)),
        ),
        **kw,
    )


def reconcile(out, *, sold, locked=0, own=8, peer=6, pending=0, sender=0, cash_fee=0):
    # own and peer are the respective inventories *after* settled cross-account
    # capital flows but before sales. In-transit money still belongs to sender.
    money = balances(out)
    for owner, total in enumerate((own, peer)):
        claim = pending if owner == sender else 0
        frozen = locked if owner == 0 else 0
        units = total - (sold if owner == 0 else 0)
        cash = (20000 + sold * 101 if owner == 0 else 500) - (
            cash_fee if owner == sender else 0
        )
        available, held, *rest = money[owner, 1]
        assert min(available, held) >= 0
        assert available + held + frozen + claim == units
        assert rest == [frozen, 0, 0, claim, 0]
        assert money[owner, 0] == (cash, 0, 0, 0, 0, 0, 0)
    assert out.nav == 20500 + 100 * (own + peer) + sold - cash_fee
    assert all(r["received_at"] == r["available_at"] + 4 for r in reports(out))


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize(
    "kind,amount",
    [(k, n) for k in ("unlock", "credit", "return") for n in (1, 3, 4)]
    + [("cancel", 4)],
)
@pytest.mark.parametrize("cut", [2, 4, 6, 7, 10, 12])
def test_more_units_back_a_working_sale_only_after_release(route, kind, amount, cut):
    raw = change(route, kind, amount)
    credited = kind == "credit"
    moved = amount if credited else 0
    sent = kind in ("credit", "return")
    before = _simulate(view(raw, 6))
    reconcile(
        before,
        sold=2,
        locked=0 if sent else 4,
        pending=4 if sent else 0,
        sender=int(credited),
    )
    assert balances(before)[0, 1][:2] == (0, 6 if credited else 2)
    out = replay(raw, cut)
    available = (6 if credited else 2) + amount
    assert fills(out) == [(12, 101, 2), (12, 101, available)]
    reconcile(
        out,
        sold=2 + available,
        locked=0 if sent else 4 - amount,
        pending=4 - amount if sent else 0,
        sender=int(credited),
        own=8 + moved,
        peer=6 - moved,
    )
    times = out.native.order_execution.account_report_times.reshape(-1, 3).tolist()
    assert times.count([7, 7, 11 if kind == "unlock" else 12]) == 1


@pytest.mark.parametrize("kind", ["credit", "return", "unlock", "cancel"])
@pytest.mark.parametrize("economic", [6, 8])
@pytest.mark.parametrize("cut", [5, 7, 11])
def test_late_trade_cannot_fill_the_rejoined_quantity(kind, economic, cut):
    raw = change("depth", kind, 4, late=economic)
    out = replay(raw, cut)
    extra = 4 if kind == "credit" else 0
    second = 6 + extra if economic > 7 else 0
    assert fills(out) == [(12, 101, 2)] + ([(12, 101, second)] if second else [])
    reconcile(out, sold=2 + second, own=8 + extra, peer=6 - extra)


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("credit_first", [True, False])
@pytest.mark.parametrize("cut", [3, 6, 7, 8, 10, 12])
@pytest.mark.parametrize("direct", [True, False])
def test_partial_credit_and_refund_have_distinct_owners(
    route, credit_first, cut, direct
):
    parts = [("credit", 2), ("return", 3)]
    if not credit_first:
        parts.reverse()
    if direct:
        ops = [
            FinancialOperation(
                71, 71, "transfer_pending", (71, 1, 0, 1, 5), 2, 2, fees=((0, 2, 401),)
            )
        ]
        for i, (kind, amount) in enumerate(parts):
            action = "settle_transfer" if kind == "credit" else "return_transfer"
            ops.append(
                FinancialOperation(72 + i, 72 + i, action, (71, amount), 7 + i, 7 + i)
            )
        raw = account(route, ops=tuple(ops))
    else:
        raw = account(
            route,
            events=(
                transfer(71, 2, "request", (1, 0, 1, 5), cost=2),
                *(
                    transfer(72 + i, 7 + i, kind, (71, amount))
                    for i, (kind, amount) in enumerate(parts)
                ),
            ),
        )
    mid = _simulate(view(raw, 7))
    move = 2 if credit_first else 0
    reconcile(
        mid,
        own=8 + move,
        peer=6 - move,
        pending=5 - parts[0][1],
        sender=1,
        sold=2,
        cash_fee=2,
    )
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, 8)]
    reconcile(out, sold=10, own=10, peer=4, sender=1, cash_fee=2)
    assert out.native.transfer_claims.tolist() == []
    flows = out.native.capital_flows.reshape(-1, 6).tolist()
    assert [r[1:] for r in flows] == [[7 if credit_first else 8, 1, 0, 1, 2]]


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("cut", [5, 6, 9, 11])
@pytest.mark.parametrize("size", [3, 4, 5])
def test_pending_amount_excludes_held_units(route, cut, size):
    raw = account(
        route, demand=4, events=(transfer(71, 6, "request", (0, 1, 1, size)),)
    )
    mid = _simulate(view(raw, 6))
    sent = size if size <= 4 else 0
    assert balances(mid)[0, 1] == (4 - sent, 2, 0, 0, 0, sent, 0)
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, 2)]
    reconcile(out, sold=4, pending=sent)
    assert out.native.transfer_claims.tolist() == ([71, 0, 1, 1, sent] if sent else [])


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("cut", [5, 6, 7, 8, 10, 12])
@pytest.mark.parametrize("kind", ["return", "credit"])
def test_funding_and_transfer_own_their_exact_wallet_change(route, before, cut, kind):
    src = int(kind == "credit")
    events = (
        transfer(71, 2, "request", (src, 1 - src, 1, 4), cost=1),
        _event(501, 4, "funding_entitlement", (0, 0, 1), reference="100"),
        _event(
            502, 7, "funding_payment", (501,), rate="0.02", received=13, causes=(501,)
        ),
        transfer(72, 6 if before else 8, kind, (71, 3)),
    )
    raw = account(route, owned=10, events=events)
    raw = replace(
        raw,
        instruments=(FinancialInstrument(1, "1"),),
        marks=(raw.fx[1],),
        opening_positions=((0, 0, 1, 100.0, 0),),
    )
    out = replay(raw, cut)
    own = 11 if src else 8
    sold = 11 if src else 7
    assert fills(out) == [(12, 101, 2), (12, 101, sold - 2)]
    reconcile(
        out, sold=sold, own=own, peer=6 - 3 * src, sender=src, pending=1, cash_fee=1
    )
    assert (
        out.native.order_execution.account_report_times.reshape(-1, 3)
        .tolist()
        .count([7, 7, 13])
        == 1
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("count", [4, 5])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_lock_cannot_displace_an_order(route, count, cut):
    raw = account(route, demand=4, ops=(fact(71, "lock", count, 6),))
    if count == 4:
        out = replay(raw, cut)
        reconcile(out, sold=4, locked=4)
        return
    prior = _simulate(view(raw, 5)).native
    with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
        _simulate(view(raw, 20))
    failed = caught.value.quantbt_financial_partial
    assert failed.balance_counts.tolist() == prior.balance_counts.tolist()
    assert failed.order_execution.original_fill_count == 1


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("cut", [4, 6, 9])
@pytest.mark.parametrize("cost", [1, 2, 3])
def test_transfer_cannot_pay_its_fee_from_a_live_order(route, cut, cost):
    # At t6 the seller holds two of six. Moving two leaves exactly
    # two spendable units for the transfer fee.
    move = replace(transfer(71, 6, "request", (0, 1, 1, 2)), fees=((1, cost, 911),))
    raw = account(route, demand=4, events=(move,))
    if cost > 2:
        before = _simulate(view(raw, 5)).native
        with pytest.raises(ValueError, match="InsufficientSpendable") as failure:
            _simulate(view(raw, 20))
        partial = failure.value.quantbt_financial_partial
        assert partial.balance_counts.tolist() == before.balance_counts.tolist()
        assert partial.transfer_claims.tolist() == []
        return
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, 2)]
    reconcile(out, sold=4, own=8 - cost, pending=2)


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("resolution", ["return", "credit"])
@pytest.mark.parametrize("cut", [3, 7, 9])
def test_resolution_cannot_reuse_settled_principal(route, resolution, cut):
    raw = account(
        route,
        events=(
            transfer(71, 2, "request", (1, 0, 1, 4)),
            transfer(72, 7, "credit", (71, 3)),
            transfer(73, 8, resolution, (71, 2)),
        ),
    )
    before = _simulate(view(raw, 7)).native
    with pytest.raises(ValueError, match="partial transfer count") as caught:
        _simulate(view(raw, 20))
    failed = caught.value.quantbt_financial_partial
    assert failed.balance_counts.tolist() == before.balance_counts.tolist()
    assert failed.transfer_claims.tolist() == [71, 1, 0, 1, 1]
    allowed = replace(
        raw,
        carry_bundle=CarryBundle(
            (*raw.carry_bundle.events[:-1], transfer(73, 8, resolution, (71, 1)))
        ),
    )
    out = replay(allowed, cut)
    move = 3 + int(resolution == "credit")
    reconcile(out, sold=8 + move, own=8 + move, peer=6 - move)
    assert out.native.transfer_claims.tolist() == []


@pytest.mark.parametrize("cut", [2, 6, 8, 11])
@pytest.mark.parametrize("route", ["quote", "depth"])
def test_blocked_withdrawal_never_creates_a_claim(route, cut):
    raw = account(
        route,
        demand=4,
        events=(
            _event(70, 2, "withdrawal_permission", (0, 1, 0)),
            transfer(71, 6, "request", (0, 1, 1, 3)),
        ),
    )
    out = replay(raw, cut)
    assert fills(out) == [(12, 101, 2), (12, 101, 2)]
    assert out.native.transfer_claims.tolist() == []
    assert out.native.capital_flows.tolist() == []
    reconcile(out, sold=4)
