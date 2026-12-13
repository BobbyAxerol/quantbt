"""A fourth owner's rejected request cannot change the other three owners' debt."""
from dataclasses import replace
from hashlib import sha256

import pytest
from . import test_shared_capital_pressure as c


def competitor(side, at, owner, depth):
    plan = c.scenario(side, 214, depth=depth)
    f = plan.financial_request.financial
    b = f.order_bundle
    late = c._command(80, at, 0, side, 2, 100, tif="ioc")
    orders = replace(b, scheduled_commands=(*b.scheduled_commands, late))
    req = replace(plan.financial_request, financial=replace(f, order_bundle=orders))
    return c.SharedNettingV1.from_orders(financial_request=req, command_owners=(*c.OWNERS, (80, owner)),
                                         pooled_maintenance=(50,))


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("at", [18, 19, 20, 21, 22])
@pytest.mark.parametrize("owner", ["a", "d"])
@pytest.mark.parametrize("depth", [1, 4])
def test_owner_placement_does_not_take_mandate_or_capital(side, at, owner, depth):
    ref = c.scenario(side, 214, depth=depth).simulate()
    plan = competitor(side, at, owner, depth)
    actual = plan.simulate()
    # Initial 10 lots, 10 fee, 10 funding, mark loss 200. The deficit
    # exists for both signs, so the IOC must consume the quoted depth.
    fills = c.fills(actual)
    assert [(r.order_id, r.signed_lots) for r in fills] == [
        (10, 3 * side), (10, side), (20, 4 * side), (40, 2 * side), (50, -depth * side)]
    rejected, = [r for r in actual.receipts if r.order_id == 80]
    assert (rejected.report.kind, rejected.report.economic_at) == ("Rejected", at + 2)
    assert c.reserved_after(actual, 22) == 0
    assert c.wallets(actual) == {(0, 1): (194 - 20 * depth - round(c.Fraction((100 - side * 20) * depth, 100)), 0)}
    assert fills[-1].portions == c.fills(ref)[-1].portions
    for when in (19, 22, 24, 25, 27):
        quantities = actual.received_lots(when)
        assert all(quantities[key] == n for key, n in ref.received_lots(when).items())
        assert quantities.get((0, 0, "net", "d"), 0) == 0
    with c.Stream(plan.financial_request) as session:
        while (view := session.advance_orders()) is not None:
            session.submit_orders(())
            if view.received_at == 25:
                packet = session.checkpoint(caller_schema="owners.v1", caller_state=b"partial")
                break
        else:
            pytest.fail("missing funding/IOC receipt frontier")
    cold, state = c.Stream.restore(plan.financial_request, packet, expected_sha256=sha256(packet).hexdigest(),
                                   caller_schema="owners.v1")
    with cold:
        assert state == b"partial"
        c._advance(cold)
        restored = plan.reconcile(cold.result(finalize=True), expected_plan_identity=plan.identity)
    assert restored.receipts == actual.receipts
    assert restored.funding == actual.funding
    for page in c.PAGES:
        assert c.rows(restored, page) == c.rows(actual, page)
