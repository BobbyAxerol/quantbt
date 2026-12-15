"""Count gross lots separately from spent quote across partial fills and revisions."""

from dataclasses import replace

import pytest

from quantbt.core.order_algorithms import AlgorithmChase, AlgorithmSlicing
from tests.algorithms_q12110.test_q12110_public import (
    balances,
    book,
    commands,
    opportunity,
    orders,
    reference,
    reports,
    request,
    scheduled,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import book_event, fills

from .test_depth_definition_epoch import _audited as depth
from .test_literal_fok_chase import _records
from .test_modeled_opportunity_eligibility import _audited as modeled
from .test_native_maintenance_price_grid import _simulate
from .test_order_depth_cash_path import charged
from .test_order_funding_collisions import restart

UNITS = ("quote_notional", "quote_fee_inclusive")


def buy(
    unit,
    target,
    cap,
    fee,
    *,
    books=(),
    pulses=(),
    delay=0,
    rival=False,
    chase=False,
    opening=20000,
):
    policy = (
        AlgorithmChase(
            reference=reference(same_side=True),
            cadence_ns=5,
            max_attempts=5,
            max_distance_ticks=20,
        )
        if chase
        else AlgorithmSlicing(
            child_count=target, minimum_child_count=1, cadence_ns=10, twap=True
        )
    )
    child = template(demand_unit=unit, demand_count=target, post_only=bool(books))
    spec = task(policy, place=child, deadline_at=25)
    others = ()
    if rival:
        peer = template(
            command_id=17, order_id=17, task_id=17, demand_count=1, post_only=True
        )
        others = (scheduled(peer, 4),)
    raw = charged(
        request(
            spec,
            books=books,
            opportunities=pulses,
            feedback_latency=delay,
            commands=others,
        ),
        fee,
    )
    (binding,) = raw.order_bundle.instruments
    bundle = replace(
        raw.order_bundle, instruments=(replace(binding, maximum_lots=cap),)
    )
    return replace(
        raw,
        opening_balances=((0, 0, (opening, 0, 0, 0, 0, 0, 0)), raw.opening_balances[1]),
        order_bundle=bundle,
    )


def trade(seq, at, lots, px=100):
    return book_event(
        seq,
        at,
        kind="trade",
        trade_id=seq,
        previous=seq - 1,
        aggressor_side=-1,
        price_ticks=px,
        lots=lots,
    )


def bid(seq=1, at=1, px=100):
    return book(seq, at, bids=((px, 1),), asks=((110, 5),))


def both(raw, cut, end):
    wrap = depth if raw.order_bundle.liquidity_bundle is not None else modeled
    full = wrap(raw, end)
    batch = _simulate(full)
    restored = restart(wrap(raw, cut), full)
    assert commands(batch) == commands(restored)
    assert reports(batch) == reports(restored)
    for cols in (("task_values",), ("child_values",), ("trace_ids", "trace_values")):
        left, right = (
            _records(out.native.order_execution.algorithms, *cols)
            for out in (batch, restored)
        )
        assert left == right
    return batch, restored


def reconcile(out, unit, target, fee, expected, held, opening=20000):
    assert fills(out) == expected
    assert list(out.native.order_execution.report_fee_counts) == [fee] * len(expected)
    paid = sum(px * n + fee for _, px, n in expected)
    inventory = sum(n for _, _, n in expected)
    cash = balances(out)
    assert cash[0, 0] == (opening - paid - held, held, 0, 0, 0, 0, 0)
    assert cash[0, 1] == (inventory, 0, 0, 0, 0, 0, 0)
    assert out.nav == opening - paid + inventory * 100
    child_fills = [(px, n) for oid, px, n in expected if oid != 17]
    spent = sum(
        px * n + (fee if unit == "quote_fee_inclusive" else 0) for px, n in child_fills
    )
    (row,) = _records(out.native.order_execution.algorithms, "task_values")
    assert row["actual_filled_count"] == spent <= target
    assert row["actual_entry_fill_lots"] == sum(n for _, n in child_fills)
    for actor in ("actual", "known"):
        assert (
            sum(
                row[f"{actor}_{key}_count"]
                for key in (
                    "filled",
                    "working",
                    "pending",
                    "unreleased",
                    "terminal_unfilled",
                )
            )
            == target
        )
    return row


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("sizes", [(4,), (1, 3), (2, 2), (1, 1, 1, 1)])
@pytest.mark.parametrize("cap", [1, 2, 3])
@pytest.mark.parametrize("cut", [2, 3, 5])
def test_opportunity_cap_spans_all_fills(unit, fee, sizes, cap, cut):
    pulses = tuple(opportunity(i, i + 2, n) for i, n in enumerate(sizes, 1))
    raw = buy(unit, 505, cap, fee, pulses=pulses)
    expected = []
    left = cap
    for n in sizes:
        if left:
            expected.append((100, 100, min(n, left)))
            left -= min(n, left)
    for out in both(raw, cut, 9):
        row = reconcile(out, unit, 505, fee, expected, 0)
        (order,) = orders(out)
        assert order["working"] == 0
        assert order["terminal_remainder"] == 505 - row["actual_filled_count"]
        assert row["known_filled_count"] == row["actual_filled_count"]


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("cap", [2, 3])
@pytest.mark.parametrize("px", [98, 101])
@pytest.mark.parametrize("cut", [3, 6, 7, 9])
def test_chase_reprice_preserves_consumed_lots(unit, fee, cap, px, cut):
    events = (bid(), trade(2, 3, 2), bid(3, 6, px), trade(4, 9, 5, px))
    raw = buy(unit, 505, cap, fee, books=events, chase=True)
    for out in both(raw, cut, 11):
        assert [(c["command_kind"], c["requested_at"]) for c in commands(out)] == [
            (0, 2),
            (2, 7),
        ]
        row = reconcile(out, unit, 505, fee, [(100, 100, 1), (100, px, cap - 1)], 0)
        (order,) = orders(out)
        assert order["revision_id"] == 3 and order["working"] == 0
        assert row["known_terminal_unfilled_count"] == 505 - row["actual_filled_count"]


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("short", [0, 1])
@pytest.mark.parametrize("at", [3, 4, 5])
def test_peer_can_use_only_genuinely_free_cash(unit, fee, short, at):
    each = 100 + fee
    opening = 3 * each - short
    raw = buy(
        unit,
        505,
        2,
        fee,
        books=(bid(), trade(2, 3, 2), trade(3, 5, 4)),
        chase=True,
        rival=True,
        opening=opening,
    )
    for out in both(raw, 3, at) if at > 3 else [_simulate(depth(raw, at))]:
        expected = [(100, 100, 1)]
        if at == 5:
            expected.append((100, 100, 1))
            if not short:
                expected.append((17, 100, 1))
        held = {3: each, 4: each * (2 - short), 5: 0}[at]
        reconcile(out, unit, 505, fee, expected, held, opening)
        assert [
            r["order_id"]
            for r in reports(out)
            if r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        ] == ([17] if short and at >= 4 else [])


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("delay", [0, 3, 10])
@pytest.mark.parametrize("cut", [3, 4, 11, 14, 16])
def test_twap_new_child_gets_only_released_quote(unit, fee, delay, cut):
    per_fee = fee if unit == "quote_fee_inclusive" else 0
    target = 400 + 3 * per_fee
    raw = buy(
        unit,
        target,
        2,
        fee,
        delay=delay,
        books=(bid(), trade(2, 3, 2), trade(3, 4, 1), trade(4, 16, 4)),
    )
    for out in both(raw, cut, 29):
        row = reconcile(
            out, unit, target, fee, [(100, 100, 1), (100, 100, 1), (101, 100, 2)], 0
        )
        # With delay 10 the client sees acceptance at 12 and 24, before
        # the terminal fills at 14 and 26. A cancel is still required at
        # each decision. Its later rejection cannot consume more budget.
        expected = [(100, 2, target)]
        if delay == 10:
            expected.append((100, 12, None))
        expected.append((101, max(12, 4 + delay), 200 + per_fee))
        if delay == 10:
            expected.append((101, 24, None))
        assert [
            (c["order_id"], c["requested_at"], c["demand_count"]) for c in commands(out)
        ] == expected
        assert row["known_filled_count"] == target


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("split", [True, False])
def test_exact_fee_boundary_is_distinct_from_lot_exhaustion(unit, fee, offset, split):
    target = (
        200
        + ((2 if split else 1) * fee if unit == "quote_fee_inclusive" else 0)
        + offset
    )
    pulses = (
        (opportunity(1, 3, 1), opportunity(2, 4, 1))
        if split
        else (opportunity(1, 3, 2),)
    )
    raw = buy(unit, target, 8, fee, pulses=pulses)
    n = 1 if offset < 0 else 2
    for out in both(raw, 3, 9):
        row = reconcile(
            out, unit, target, fee, [(100, 100, 1)] * n if split else [(100, 100, n)], 0
        )
        (order,) = orders(out)
        assert order["working"] == target - row["actual_filled_count"]
        assert order["terminal_remainder"] == 0
