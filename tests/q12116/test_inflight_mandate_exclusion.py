"""Pending maintenance retains priority over a second liquidation request."""
from dataclasses import replace

import pytest

from quantbt.core.order_maintenance import maintenance_check
from tests.algorithms_q12110.test_q12110_public import reports
from .test_modeled_immediate_match_frontier import _assert_maintenance_book, _request
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import restart


def competing(cross, cut=18):
    req = _request(cross, None, horizon=cut)
    carry = req.financial.carry_bundle
    # First check dispatched t9. Second check while the first is still
    # pending must not turn the single reduction into two separate IOCs.
    later = maintenance_check(event_id=901, source_id=1000901, source_sequence=0, at=10,
                              account=0, symbol=0, order_id=105, task_id=105, command_id=105,
                              maximum_lots=2, limit_ticks=48, causes=(500,))
    events = carry.events + ((later,) if cut >= 10 else ())
    return replace(req, financial=replace(req.financial, carry_bundle=replace(carry, events=events)))


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("cut", [9, 10, 11, 13])
def test_second_mandate_waits_for_inflight_ioc(cross, cut):
    req = competing(cross)
    direct = _simulate(req)
    cold = restart(competing(cross, cut), req)
    assert reports(cold) == reports(direct)
    assert all(r["order_id"] != 105 for r in reports(cold))
    _assert_maintenance_book(cold, cross, None)
