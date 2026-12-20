"""Distinguish replacing a snapshot from updating one of two ask levels."""

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_order_depth_cash_path import charged


@pytest.mark.parametrize("fok", [0, 3, 4])
@pytest.mark.parametrize(
    "kind,remove",
    [
        ("snapshot", True),
        ("absolute", True),
        ("absolute", False),
        ("delta", True),
        ("delta", False),
    ],
)
@pytest.mark.parametrize("extra", [0, 1, 2])
def test_follow_on_ioc_reveals_depth_after_fok_and_level_update(
    fok, kind, remove, extra
):
    update = [(-1, 100, extra if kind == "delta" else 3 + extra)]
    if remove and kind != "snapshot":
        update.append((-1, 101, -2 if kind == "delta" else 0))
    events = (
        book_event(1, 1, levels=((-1, 100, 3), (-1, 101, 2))),
        book_event(2, 5, kind=kind, previous=1, levels=update),
    )
    orders = [place(10, 2, price=100, lots=fok, tif="fok")] if fok else []
    orders.extend(
        [
            place(20, 6, price=100, lots=5, tif="ioc"),
            place(30, 8, price=101, lots=2, tif="ioc"),
        ]
    )
    raw = charged(request(events, orders, balances=1000, feedback_latency=1), 2)
    out = run(_audited(raw, 12).financial)
    first = 3 if fok == 3 else 0
    second = 3 + extra - first
    last = 0 if remove else 2
    expected = [
        (oid, px, n)
        for oid, px, n in [(10, 100, first), (20, 100, second), (30, 101, last)]
        if n
    ]
    assert fills(out) == expected
    if fok == 4:
        assert [
            r["reason"] for r in reports(out) if r["order_id"] == 10 and r["reason"]
        ] == ["FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"]
    fees = out.financial_audit_page("account.fees", 0)["rows"]
    assert [(r["currency"], r["count"]) for r in fees] == [(0, 2)] * len(expected)
    cash = 1000 - 100 * (3 + extra) - 101 * last - 2 * len(expected)
    assert balances(out)[0, 0][:2] == (cash, 0)
    assert balances(out)[0, 1][:2] == (3 + extra + last, 0)
    assert out.nav == 1000 - last - 2 * len(expected)
