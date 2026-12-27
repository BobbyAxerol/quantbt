"""R089 control. Change only the delivery times of two book snapshots."""
from dataclasses import replace

import pytest

from tests.q12116 import test_p0_ioc_depth_refund as fixture


@pytest.mark.parametrize("mode", ["cumulative", "incremental"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("levels", [1, 2, 3])
@pytest.mark.parametrize("lag", [0, 1, 3, 4, 5, 7])
def test_owner_release_waits_for_report_not_quote(monkeypatch, mode, side, levels, lag):
    make = fixture.snapshot

    def delayed(sequence, at, side, levels):
        return replace(make(sequence, at, side, levels), received_at=at + lag)

    monkeypatch.setattr(fixture, "snapshot", delayed)
    plan = fixture.build(side, levels, 3, mode, policy="received_release_v2")
    out = plan.simulate()
    fills = [(r.order_id, r.report.received_at, r.signed_lots, r.report.fill_price_ticks)
             for r in out.receipts if r.signed_lots]
    assert fills == [(10, 6, -side, 100-side*i) for i in range(levels)] + [
        (30, 26, -side*(5-levels), 100-2*side)]
    for t in range(31):
        a = 5 if t < 6 else 5-levels if t < 26 else 0
        assert out.received_lots(t) == {(0, 0, "net", "a"): a*side, (0, 0, "net", "b"): 3*side}
    cash, = [r for r in fixture.page(out, "account.terminal_balances") if r["currency"] == 1]
    loss = levels*(levels-1)//2 + 2*(5-levels)
    assert (cash["available"], cash["reserved"]) == (20000-loss-3*(levels+1), 0)
    assert plan.reconcile(out.physical, expected_plan_identity=plan.identity).receipts == out.receipts
