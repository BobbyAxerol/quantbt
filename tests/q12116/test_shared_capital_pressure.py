"""Three alphas share scarce IM, FIFO depth, a late bill and one recovery IOC."""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.backends.financial_stream_adapter import (
    NativeFinancialStreamSessionV2 as Stream,
)
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_maintenance import maintenance_check
from .test_modeled_immediate_match_frontier import _command, _event, _quote
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_physical_action_durable_receipts import _advance
from .test_seeded_owner_priority import amend
from .test_shared_owned_orders import fills, wallets


OWNERS = ((10, "a"), (20, "b"), (30, "a"), (40, "c"))
PAGES = (
    "account.cash_postings",
    "account.position_postings",
    "account.fees",
    "carry.entitlements",
    "carry.funding_payments",
    "carry.execution_links",
)


def scenario(
    side,
    cash,
    *,
    total=4,
    third=2,
    second_depth=7,
    depth=4,
    fix=13,
    cancel_at=None,
    credit=False,
):
    # One lot is worth 100 quote at entry. The risk profile requires 20%
    # initial and 5% maintenance. Bound the short's fee price explicitly.
    end = 100 - 20 * side
    orders = (
        _command(10, 1, 0, side, 5, 100),
        _command(20, 1, 0, side, 4, 100),
        amend(30, 10, 8, total),
        _command(40, 9, 0, side, third, 100),
    )
    owners = OWNERS
    if cancel_at is not None:
        orders += (cancel(41, 10, cancel_at),)
        owners += ((41, "a"),)
    quotes = (
        _quote(1, 6, side, 3, 100),
        _quote(2, 12, side, second_depth, 100),
        _quote(3, 22, -side, depth, end),
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 20), reference="100"),
        _event(
            502,
            16,
            "funding_payment",
            (501,),
            rate="0.01" if (side == 1) != credit else "-0.01",
            received=25,
            causes=(501,),
        ),
        _event(503, 18, "mark", (0, 1000), reference=str(end)),
        maintenance_check(
            event_id=504,
            source_id=1000504,
            source_sequence=0,
            at=20,
            account=0,
            symbol=0,
            order_id=50,
            task_id=50,
            command_id=50,
            maximum_lots=5,
            limit_ticks=end,
            causes=(503,),
        ),
    )
    fee = OrderExecutionFee(
        currency=1, minimum_count=0, basis="quote_notional", rate="0.01"
    )
    f = gross(orders, quotes, horizon=50, fees=(fee,)).financial
    instr = replace(f.order_bundle.instruments[0], upper_price_ticks=120)
    risk = f.risk_request
    marks = (replace(f.marks[0], value=float(end), economic_at=18, available_at=18),)
    req = FinancialExecutionRequestV1(
        financial=replace(
            f,
            order_bundle=replace(f.order_bundle, instruments=(instr,)),
            risk_request=replace(risk, frame=replace(risk.frame, marks=marks)),
            opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
            carry_bundle=CarryBundle(events),
        )
    )
    return SharedNettingV1.from_orders(
        financial_request=req, command_owners=owners, pooled_maintenance=(50,)
    )


def rows(out, page):
    return out.physical.financial_audit_page(page, 0)["rows"]


def check_book(out, side, cash, entries, eligible, closed, *, reserve=0, credit=False, payment_at=16):
    """Replay signed lots, cash and risk from the input schedule and integer oracles."""
    end = 100 - 20 * side
    total = sum(n for _, n in entries)
    expected = [
        (6 if i == 0 else 12, order, side * n, 100)
        for i, (order, n) in enumerate(entries)
    ]
    if closed:
        expected.append((22, 50, -side * closed, end))
    trades = fills(out)
    assert [
        (f.report.economic_at, f.order_id, f.signed_lots, f.report.fill_price_ticks)
        for f in trades
    ] == expected
    assert all(f.report.received_at == f.report.economic_at + 3 for f in trades)
    # Funding cost is economic even though the receipt arrives at t25.
    (payment,) = out.funding
    bill = payment.payment
    assert (bill.economic_at, bill.received_at) == (payment_at, 25)
    assert (bill.payment_id, bill.entitlement_id, bill.revision) == (502, 501, 0)
    assert bill.entitled_lots == tuple(
        zip("abc", (side * n for n in eligible), strict=True)
    )
    sign = 1 if credit else -1
    assert bill.amount_counts == tuple(
        zip("abc", (sign * n for n in eligible), strict=True)
    )
    bill_delta = sign * sum(eligible)
    close_fee = round(Fraction(end * closed, 100))
    balance = cash - total + bill_delta - 20 * closed - close_fee
    assert wallets(out) == {(0, 1): (balance - reserve, reserve)}
    assert [f.report.fees for f in trades] == [((1, n),) for _, n in entries] + (
        [((1, close_fee),)] if closed else []
    )
    assert sum(f.physical_realized_count for f in trades) == -20 * closed
    # No release, reserve or fee is allowed to create capital between fills.
    led = {"Available": cash, "Reserved": 0}
    changes = {}
    for row in rows(out, "account.cash_postings"):
        assert (row["account"], row["currency"]) == (0, 1)
        key = row["bucket"]
        assert led[key] == row["before_count"]
        assert row["after_count"] >= 0
        led[key] = row["after_count"]
        at = row["economic_at"]
        changes[at] = changes.get(at, 0) + row["after_count"] - row["before_count"]
    assert {t: v for t, v in changes.items() if v} == {
        6: -3,
        12: 3 - total,
        payment_at: bill_delta,
        **({22: -20 * closed - close_fee} if closed else {}),
    }
    assert led == {"Available": balance - reserve, "Reserved": reserve}
    held = 0
    for post, (at, _, qty, _) in zip(
        rows(out, "account.position_postings"), expected, strict=True
    ):
        assert (post["economic_at"], post["before_lots"], post["after_lots"]) == (
            at,
            held,
            held + qty,
        )
        held += qty
        assert post["after_average_entry"] == 100
        assert post["after_realized_native_count"] == (-20 * closed if at == 22 else 0)
    (risk,) = out.physical.native.risk_summary()["actual"]["units"]
    nav = balance - 20 * (total - closed)
    assert out.physical.nav == risk["nav"] == nav
    assert risk["position_lots"] == [[0, side * (total - closed)]]
    gross_value = end * (total - closed)
    for kind, den in (("initial", 5), ("maintenance", 20)):
        margin = Fraction(gross_value, den)
        assert risk[kind + "_margin"] == pytest.approx(float(margin))
        assert risk[kind + "_shortfall"] == pytest.approx(float(max(0, margin - nav)))


def reserved_after(out, at):
    amount = 0
    for row in rows(out, "account.cash_postings"):
        if row["economic_at"] <= at and row["bucket"] == "Reserved":
            amount += row["after_count"] - row["before_count"]
    return amount


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("depth", [1, 4, 7])
def test_shrinking_partial_total_releases_only_its_leaves(side, gap, depth):
    # A and B open 5+4. After 3 actual lots, A amends TOTAL to 4.
    # C can add 2 exactly at IM 200 + paid fee 3 + fee witnesses
    # for pending 1,4,2 (sells use upper 120 and round per order).
    cash = (210 if side == 1 else 211) + gap
    out = scenario(side, cash, depth=depth).simulate()
    c = 2 if gap >= 0 else 0
    assert [
        (r.report.kind, r.report.working)
        for r in out.receipts
        if r.report.economic_at in (8, 11)
    ] == [("Amended", 1), ("Accepted" if c else "Rejected", c)]
    entries = [(10, 3), (10, 1), (20, 4)] + ([(40, 2)] if c else [])
    # Without C, long NAV 33 covers 32 MM, short NAV 34 is below 48.
    closed = min(5, depth) if c or side < 0 else 0
    check_book(out, side, cash, entries, (4, 4, c), closed)

    # Ceiling per minimum tradable block at the adverse fee price,
    # distinct from both commission posted and the IM projection.
    block = 1 if side > 0 else 2
    assert [reserved_after(out, t) for t in (3, 6, 8, 11, 12, 16)] == [
        block * n for n in (9, 6, 5, 5 + c, 0, 0)
    ]

    def key(owner):
        return (0, 0, "net", owner)

    assert out.received_lots(8) == {key(owner): 0 for owner in "abc"}
    assert out.received_lots(14) == {key("a"): 3 * side, key("b"): 0, key("c"): 0}
    before = (4, 4, c)
    assert out.received_lots(24) == {
        key(o): side * n for o, n in zip("abc", before, strict=True)
    }
    # Independent cumulative quotas for the filled IOC, not the 5-lot cap.
    a = 4 * closed // (8 + c)
    ab = 8 * closed // (8 + c)
    allocated = (a, ab - a, closed - ab)
    assert out.received_lots(25) == {
        key(o): side * (n - d) for o, n, d in zip("abc", before, allocated, strict=True)
    }
    if closed:
        forced = fills(out)[-1]
        assert forced.forced and forced.owner is None
        assert [
            (p.owner, p.signed_lots, p.physical_realized_count) for p in forced.portions
        ] == [
            (o, -side * n, -20 * n) for o, n in zip("abc", allocated, strict=True) if n
        ]
        fee = round(Fraction(closed * (100 - 20 * side), 100))
        first = fee * a // closed
        both = fee * ab // closed
        assert [p.fees for p in forced.portions] == [
            ((1, v),)
            for n, v in zip(allocated, (first, both - first, fee - both), strict=True)
            if n
        ]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("credit", [False, True])
@pytest.mark.parametrize("fix", [12, 13])
def test_rejected_amend_preserves_priority_and_exact_maintenance_boundary(
    side, gap, credit, fix
):
    # Increasing TOTAL to 15 requires more than all available capital.
    # A keeps priority. At t12 the fixing precedes both fills. t13 sees both.
    eligible = (3, 0, 0) if fix == 12 else (5, 4, 0)
    cost = sum(eligible) * (-1 if credit else 1)
    mm = 36 if side > 0 else 54
    cash = 9 + cost + 180 + mm + gap
    out = scenario(
        side, cash, total=15, third=6, second_depth=6, credit=credit, fix=fix
    ).simulate()
    assert [
        (r.order_id, r.report.working)
        for r in out.receipts
        if r.report.kind == "Rejected"
    ] == [(10, 2), (40, 0)]
    assert [reserved_after(out, t) for t in (6, 8, 11)] == [6 if side > 0 else 12] * 3
    # Ordinary gross mandates require positive deficit, not just an IM breach.
    check_book(
        out,
        side,
        cash,
        [(10, 3), (10, 2), (20, 4)],
        eligible,
        4 if gap < 0 else 0,
        credit=credit,
    )
    assert out.funding[0].payment.fixing_at == fix


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cancel_at", [None, 17, 18, 19])
@pytest.mark.parametrize("fix", [12, 13])
def test_increased_total_moves_back_and_cancel_controls_one_mandate(
    side, cancel_at, fix
):
    cash = 227 if side > 0 else 245
    out = scenario(
        side, cash, total=6, third=6, second_depth=6, cancel_at=cancel_at, fix=fix
    ).simulate()
    assert [
        (r.order_id, r.report.working)
        for r in out.receipts
        if r.report.kind == "Amended"
    ] == [(10, 3)]
    assert [
        r.report.economic_at for r in out.receipts if r.report.kind == "Canceled"
    ] == ([] if cancel_at is None else [cancel_at + 2])
    closed = 4 if cancel_at in (17, 18) else 0
    reserve = (1 if side > 0 else 2) if cancel_at is None else 0
    assert reserved_after(out, 20) == (0 if closed else (1 if side > 0 else 2))
    check_book(
        out,
        side,
        cash,
        [(10, 3), (20, 4), (10, 2)],
        (3, 0, 0) if fix == 12 else (5, 4, 0),
        closed,
        reserve=reserve,
    )
    assert bool([r for r in out.receipts if r.forced]) == bool(closed)


@pytest.mark.parametrize("side", [-1, 1])
def test_cold_at_each_feedback_including_same_tick_receipts(side):
    plan = scenario(side, 214)
    req = plan.financial_request
    out = plan.simulate()
    check_book(out, side, 214, [(10, 3), (10, 1), (20, 4), (40, 2)], (4, 4, 2), 4)
    checkpoints = []
    with Stream(req) as session:
        while (view := session.advance_orders()) is not None:
            checkpoints.append(view.received_at)
            session.submit_orders(())
            payload = str(len(checkpoints)).encode()
            packet = session.checkpoint(
                caller_schema="qbt.pressure.v1", caller_state=payload
            )
            cold, state = Stream.restore(
                req,
                packet,
                expected_sha256=sha256(packet).hexdigest(),
                caller_schema="qbt.pressure.v1",
            )
            with cold:
                assert state == payload
                _advance(cold)
                result = cold.result(finalize=True)
            after = plan.reconcile(result, expected_plan_identity=plan.identity)
            assert after.receipts == out.receipts
            assert after.funding == out.funding
            assert wallets(after) == wallets(out)
            assert result.native.risk_summary() == out.physical.native.risk_summary()
            for page in PAGES:
                assert rows(after, page) == rows(out, page)
    assert checkpoints.count(6) == 2 and checkpoints.count(15) == 3
    assert checkpoints.count(25) >= 2
