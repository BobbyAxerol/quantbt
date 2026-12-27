"""Re-price the mandate from the filled position, even before the client sees it."""

from dataclasses import replace
from fractions import Fraction

import pytest
from tests.algorithms_q12110.test_q12110_public import reports

from .test_business_response_stream_frontier import _continuous
from .test_maintenance_business_ack import maintenance_response_request
from .test_modeled_immediate_match_frontier import _command, _fills, _quote, _request
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import restart


def rows(out, page):
    return out.financial_audit_page(page, 0)["rows"]


def operation_links(out):
    # Static replay and feedback generate different numbers of internal events.
    # Compare their links bijectively, preserving external IDs and all postings.
    aliases = {}
    for row in rows(out, "account.operations"):
        item = row.copy()
        for field in ("causation_id", "correlation_id"):
            value = item[field]
            if value is not None and 1 << 57 <= value < 1 << 58:
                item[field] = ("generated", aliases.setdefault(value, len(aliases)))
        yield item


def compare_restart(prefix, full, out, warm=None):
    if warm is None:
        warm = _continuous(full)[1]
    cold = restart(prefix, full)
    assert warm.nav == cold.nav
    assert reports(warm) == reports(cold)
    assert rows(cold, "account.operations") == rows(warm, "account.operations")
    assert list(operation_links(out)) == list(operation_links(warm))
    assert cold.nav == out.nav
    assert reports(cold) == reports(out)
    for page in (
        "cash_postings",
        "position_postings",
        "fees",
        "terminal_balances",
        "terminal_positions",
    ):
        assert (
            rows(cold, "account." + page)
            == rows(out, "account." + page)
            == rows(warm, "account." + page)
        )


def manual(cross, demand, capacity, tif, horizon=18):
    req = _request(cross, None, horizon=horizon)
    f = req.financial
    b = f.order_bundle
    cmd = _command(301, 8, 0, -1, demand, 60, tif=tif, reduce_only=demand <= 4)
    quotes = b.opportunities
    if horizon >= 10:
        quotes += (_quote(21, 10, -1, capacity, 60),)
    bundle = replace(
        b, scheduled_commands=(*b.scheduled_commands, cmd), opportunities=quotes
    )
    return replace(
        req,
        financial=replace(f, order_bundle=bundle),
    )


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("cut", [9, 10, 11, 13])
@pytest.mark.parametrize(
    "demand,capacity,tif",
    [
        *((n, n, "ioc") for n in range(1, 6)),
        *((4, n, tif) for n in range(1, 4) for tif in ("ioc", "fok")),
    ],
)
def test_manual_exit_before_mandate_arrival(cross, demand, capacity, tif, cut):
    full = manual(cross, demand, capacity, tif)
    out = _simulate(full)
    # Gross IM blocks the reversal, pooled IM permits it. Fixing precedes the exit.
    sold = (
        0
        if (demand > 4 and not cross) or (tif == "fok" and capacity < demand)
        else capacity
    )
    left = 4 - sold
    cash = 218 - 1 - 40 - int(sold > 0) - 40 * min(4, sold)
    equity = cash - 40 * max(left, 0)
    mm = 30 * abs(left)
    if cross:
        equity += 47 - 1 + 10 + 40 + Fraction(10, 3)
        mm += 30
    # The old two-lot mandate must still be valid. Only one lot is available.
    forced = int(left >= 2 and equity < mm)
    expected = [(101, 0, 5, 4, "100")]
    if sold:
        expected.append((301, 0, 10, -sold, "60"))
    if forced:
        expected.append((103, 0, 11, -1, "50"))
    assert [x for x in _fills(out) if x[1] == 0] == expected
    reasons = [
        r["reason"] for r in reports(out) if r["order_id"] == 103 and r["reason"]
    ]
    assert reasons == [
        "IMMEDIATE_REMAINDER_CANCELED" if forced else "MAINTENANCE_MANDATE_CHANGED"
    ]
    for r in reports(out):
        if r["order_id"] in (301, 103) and r["fill_delta_lots"]:
            assert r["received_at"] == r["economic_at"] + 3
    (wallet,) = [
        r
        for r in rows(out, "account.terminal_balances")
        if (r["account"], r["currency"]) == (0, 1)
    ]
    assert (wallet["available"], wallet["reserved"]) == (cash - 51 * forced, 0)
    (pos,) = [r for r in rows(out, "account.terminal_positions") if r["account"] == 0]
    assert (pos["lots"], pos["realized_native_count"]) == (
        left - forced,
        -40 * min(4, sold) - 50 * forced,
    )
    assert [x["count"] for x in rows(out, "account.fees")] == [1] * len(_fills(out))
    views, warm = _continuous(full)
    assert views[13][0][0] == left
    assert views[14][0][0] == left - forced
    compare_restart(manual(cross, demand, capacity, tif, cut), full, out, warm)


def pending_response(cross, demand, horizon=18):
    req = maintenance_response_request(horizon, cross)
    b = req.financial.order_bundle
    cmd = _command(301, 10, 0, -1, demand, 60, tif="ioc", reduce_only=demand <= 4)
    quotes = b.opportunities
    if horizon >= 12:
        quotes += (_quote(21, 12, -1, demand, 60),)
    bundle = replace(
        b, scheduled_commands=(*b.scheduled_commands, cmd), opportunities=quotes
    )
    return replace(req, financial=replace(req.financial, order_bundle=bundle))


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("demand", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("cut", [11, 12, 13, 15])
def test_manual_exit_between_arrival_and_effective_ack(cross, demand, cut):
    # The order arrives at 11, but is effective at 13. Exit trades at 12 and
    # is visible at 15. The mandate result must stay private until 16.
    full = pending_response(cross, demand)
    out = _simulate(full)
    sold = 0 if demand == 5 and not cross else demand
    forced = int(sold <= (1 if cross else 2))
    expected = [(101, 0, 5, 4, "100"), (102, 1, 7, -1, "100")]
    if sold:
        expected.append((301, 0, 12, -sold, "60"))
    if forced:
        expected.append((103, 0, 13, -1, "49"))
    assert _fills(out) == expected
    cash = 218 - 1 - 40 - int(sold > 0) - 40 * min(4, sold) - 52 * forced
    (wallet,) = [
        r
        for r in rows(out, "account.terminal_balances")
        if (r["account"], r["currency"]) == (0, 1)
    ]
    assert (wallet["available"], wallet["reserved"]) == (cash, 0)
    views, warm = _continuous(full)
    assert views[14][0][0] == 4
    assert views[15][0][0] == 4 - sold
    assert views[16][0][0] == 4 - sold - forced
    assert {
        at
        for at, (_, _, batch) in views.items()
        for report in batch
        if report[1] == 103
    } == {16}
    compare_restart(pending_response(cross, demand, cut), full, out, warm)
