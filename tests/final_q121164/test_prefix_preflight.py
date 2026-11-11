"""No-finance fixture schema gates for the U07 terminal-at-1 prefix."""
from dataclasses import replace

import pytest

from tools.q121_runtime.final164.u07_prefix import unavailable_prefix
from tools.q121_runtime.u07164 import cases


@pytest.mark.parametrize("kind",("stale","future","missing","venue-exact"))
def test_prefix_successor_changes_only_not_started_package(kind):
    case,=[c for c in cases() if c.key == "U07-unavailable-"+kind]
    old=case.request
    new=unavailable_prefix(old)
    assert new.order_bundle.package_bundle is None
    assert old.order_bundle.package_bundle.plans[0].starts_at > old.as_of
    assert all(e.available_at > old.as_of for e in old.order_bundle.package_bundle.risk_updates)
    assert replace(new,order_bundle=replace(new.order_bundle,
        package_bundle=old.order_bundle.package_bundle)) == old
    assert new.risk_request == old.risk_request
    assert new.as_of == old.as_of == 1
    assert new.order_bundle.scheduled_commands == old.order_bundle.scheduled_commands
    assert new.order_bundle.fee_profiles == old.order_bundle.fee_profiles
