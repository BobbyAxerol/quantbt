"""In-flight client submissions have no venue exposure before admission."""

from dataclasses import replace
import pytest
from tests.algorithms_q12110.test_q12110_public import reports
from .test_modeled_immediate_match_frontier import (
    _assert_maintenance_book, _command, _fills, _request,
)
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import restart


def in_transit(cross, at, tif, horizon=18, *, reduce=False):
    req = _request(cross, None, horizon=horizon)
    b = req.financial.order_bundle
    place = _command(301, at, 0, -1 if reduce else 1, 2, 100, tif=tif, reduce_only=reduce)
    cmds = b.scheduled_commands + ((place,) if at <= horizon else ())
    return replace(req, financial=replace(req.financial, order_bundle=replace(b, scheduled_commands=cmds)))


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("at", [7, 8, 9, 10, 11, 12])
@pytest.mark.parametrize("tif", ["ioc", "fok", "gtc"])
@pytest.mark.parametrize("cut", [9, 11])
def test_unaccepted_risk_increase_cannot_displace_maintenance(cross, at, tif, cut):
    # The t9 mandate arrives at t11. This order arrives at t+2, is
    # rejected, and must not have spent the available quote in transit.
    full = in_transit(cross, at, tif)
    direct = _simulate(full)
    cold = restart(in_transit(cross, at, tif, cut), full)
    assert reports(direct) == reports(cold)
    reply, = [r for r in reports(cold) if r["order_id"] == 301]
    assert (reply["report_kind"], reply["economic_at"], reply["received_at"]) == (2, at + 2, at + 5)
    assert "maintenance deficit" in reply["reason"]
    _assert_maintenance_book(cold, cross, None)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert cold.financial_audit_page(page, 0)["rows"] == direct.financial_audit_page(page, 0)["rows"]


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("at", [6, 8])
def test_accepted_reduce_only_still_has_priority(cross, at):
    out = _simulate(in_transit(cross, at, "gtc", reduce=True))
    live = [r for r in reports(out) if r["order_id"] == 301]
    assert live[0]["working_count"] == 2
    assert not any(order == 103 for order, *_ in _fills(out))
