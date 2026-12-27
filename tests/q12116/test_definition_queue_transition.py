"""Working leaves across rule changes, a book outage and a new queue."""

from dataclasses import replace

import pytest

from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)

from .test_fee_tier_working_cash import restore
from .test_modeled_opportunity_eligibility import _audited, _simulate
from .test_order_depth_cash_path import charged


def rules(price, size, received, *, quantum="1"):
    raw = charged(
        request(
            [
                book_event(1, 1, levels=((-1, 99, 2),)),
                book_event(2, 7, epoch=2, reset=True, levels=((-1, 100, 10),)),
            ],
            [place(10, 2, lots=5, price=100), place(11, 8, lots=size, price=price)],
        ),
        2,
    )
    b = raw.order_bundle
    updated = replace(
        b.instruments[0],
        definition_revision=2,
        quantity_quantum=quantum,
        minimum_lots=2,
        maximum_lots=5,
        minimum_quote_notional_count=300,
    )
    change = OrderExecutionDefinition(
        event_id=201,
        source_id=77,
        source_sequence=0,
        economic_at=3,
        available_at=5,
        received_at=received,
        binding=updated,
        display_alias="V2",
        price_tick_multiple=5,
    )
    return replace(raw, order_bundle=replace(b, definition_events=(change,)))


@pytest.mark.parametrize("received", [5, 12])
@pytest.mark.parametrize(
    "price,size,error",
    [
        (100, 1, "QUANTITY_MINIMUM"),
        (100, 2, "NOTIONAL_MINIMUM"),
        (100, 3, None),
        (100, 5, None),
        (100, 6, "QUANTITY_MAXIMUM"),
        (101, 4, "PRICE_TICK_GRID"),
    ],
)
def test_definition_cancel_releases_only_leaves(price, size, error, received):
    raw = rules(price, size, received)
    out = run(raw)
    (cancel,) = [
        r for r in reports(out) if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"
    ]
    assert (cancel["order_id"], cancel["economic_at"]) == (10, 5)
    assert out.native.order_execution.definition_ids.tolist() == [1, 2]
    assert out.native.order_execution.definition_tick_multiples.tolist() == [1, 5]
    assert [
        r["reason"] for r in reports(out) if r["order_id"] == 11 and r["reason"]
    ] == ([error] if error else [])
    expected = [(10, 99, 2)] + ([] if error else [(11, 100, size)])
    assert fills(out) == expected
    assert balances(out)[0, 0][:2] == (19800 - (0 if error else size * 100 + 2), 0)
    assert balances(out)[0, 1][:2] == (2 + (0 if error else size), 0)
    assert out.nav == 20000 - (0 if error else 2)


@pytest.mark.parametrize("quantum", ["2", "3"])
def test_definition_cannot_rescale_existing_inventory(quantum):
    with pytest.raises(ValueError, match="canonical price/quantity encoding"):
        run(rules(100, 3, 9, quantum=quantum))


def outage(horizon, status, ahead, traded, total):
    def trade(i, t, qty, epoch=1):
        return book_event(
            i,
            t,
            kind="trade",
            trade_id=70 + i,
            aggressor_side=-1,
            price_ticks=100,
            lots=qty,
            previous=i - 1,
            epoch=epoch,
        )

    events = [
        book_event(1, 1, levels=((1, 100, 1), (-1, 101, 3))),
        trade(2, 3, 3),
        book_event(3, 4, kind=status, previous=2, received=10),
        trade(4, 5, 100),
        book_event(5, 7, epoch=2, reset=True, levels=((1, 100, ahead), (-1, 101, 3))),
        trade(6, 9, traded, 2),
    ]
    commands = [
        place(10, 2, lots=6, price=100, post_only=True),
        place(
            11,
            8,
            action="amend",
            order_id=10,
            revision_id=2,
            demand_unit="lots",
            demand_count=total,
            price_ticks=100,
        ),
    ]
    raw = charged(
        request(
            [e for e in events if e.available_at <= horizon],
            [c for c in commands if c.available_at <= horizon],
        ),
        1,
    )
    return _audited(raw, horizon)


@pytest.mark.parametrize("status", ["gap", "market_halt"])
@pytest.mark.parametrize("total", [4, 8])
@pytest.mark.parametrize("ahead", [1, 4])
@pytest.mark.parametrize("excess", [-1, 0, 1, 3, 7])
def test_reset_and_amend_after_partial_cannot_reuse_outage_print(
    status, total, ahead, excess
):
    def tape(cut):
        return outage(cut, status, ahead, max(1, ahead + excess), total)

    prefix = tape(6)
    before = _simulate(prefix)
    assert fills(before) == [(10, 100, 2)]
    assert balances(before)[0, 0][:2] == (19395, 404)
    full = tape(15)
    qty = min(total - 2, max(0, excess))
    expected = [(10, 100, 2)] + ([(10, 100, qty)] if qty else [])
    held = (total - 2 - qty) * 101
    results = [_simulate(full)]
    if excess == 1:
        results.append(restore(prefix, full))
    for out in results:
        assert fills(out) == expected
        (row,) = orders(out)
        assert (row["revision_id"], row["working"]) == (2, total - 2 - qty)
        assert balances(out)[0, 0][:2] == (
            20000 - 100 * (2 + qty) - len(expected) - held,
            held,
        )
        assert balances(out)[0, 1][:2] == (2 + qty, 0)
        assert out.nav == 20000 - len(expected)


def test_fractional_lot_change_cannot_bypass_currency_grid():
    with pytest.raises(ValueError, match="OFF_GRID"):
        run(rules(100, 3, 9, quantum="0.5"))
