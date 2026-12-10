"""No native imports: build admission and exact allowlist source contracts."""
import re

import pytest

from tools.q121_runtime import controller_ingress_native as ingress


def test_fresh_lane_and_command_roster_never_authorize_finance_or_retry():
    context = ingress.Context()
    assert context.lane.name == "controller-ingress-native-01"
    assert ingress.ORDER == ("pure", "rust-ffi", "native-build", "stage", "surface", "architecture")
    for name in ("B01", "account", "remaining", "rust-engine"):
        with pytest.raises(ValueError, match="unregistered"):
            context.command(name)


def test_build_default_release_offline_and_test_linkage_is_separate():
    context = ingress.Context()
    command = context.command("native-build")
    assert {"--offline", "--locked", "--release"} <= set(command)
    assert not any(s.startswith(("--features", "--all-features", "--no-default-features")) for s in command)
    assert context.environment("native-build", {})["RUSTFLAGS"] == ""
    assert context.environment("rust-ffi", {})["RUSTFLAGS"] == "-C link-arg=" + str(ingress.LIBPYTHON)
    assert context.roots[0] != context.roots[1]


def test_source_action_allowlist_does_not_admit_internal_order_actions():
    root = ingress.Context().root
    source = (root/"rust/native_event/src/order_request/guards.rs").read_text()
    body = source.split("fn external_order_source(", 1)[1].split("fn permitted_source_action(", 1)[0]
    assert set(re.findall(r"OrderActionV1::(\w+)", body)) == {
        "ConfigureBarController", "ConfigureBarControllerV2", "BarControllerOpen",
        "BarControllerRange", "MaintenanceCheck", "ModeledBarMaintenanceDetectionV1",
        "MaintenanceCheckBySide", "ConfigureHedgeOrderSidesV1", "BinanceTakeoverScopeV1",
        "BinanceTakeoverV1", "BinanceTakeoverNativeIocV1", "OkxLiquidationCheckV1",
        "OkxLiquidationSearchV1",
    }
    assert "!matches!(action, CarryActionV1::Order(_)) || external_order_source(action)" in source
    assert "event.source_id == 0 || !permitted_source_action(&event.action)" in source


def test_setup_binding_occurs_after_combined_preflight_at_successful_commit():
    source = (ingress.Context().root/"rust/native_event/src/order_request/mod.rs").read_text()
    checked = source.index("guards::combined(native")
    committed = source.index("let target = carry.get_or_insert_with", checked)
    setup = source.index("let mut carry_order_setup = vec![SETUP_ID]", committed)
    risk_setup = source.index("carry_order_setup.push(risk_observations_setup_id)", setup)
    bound = source.index("guards::bind_external_order_setup(&mut target.events, &carry_order_setup)", risk_setup)
    assert checked < committed < setup < risk_setup < bound < source.index("target.events.extend(added)", bound)
    assert "if risk_observations.is_some()" in source[setup:risk_setup]
