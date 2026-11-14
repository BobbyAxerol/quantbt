"""No native imports: build admission and exact allowlist source contracts."""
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
    body = source.split("fn controller_source(", 1)[1].split("fn permitted_source_action", 1)[0]
    for name in ("ConfigureBarController", "BarControllerOpen", "BarControllerRange"):
        assert "OrderActionV1::"+name+"(_)" in body
    for name in ("Decision", "Match", "Feedback", "CommandArrival", "ConfigureRiskObservations"):
        assert "OrderActionV1::"+name not in body
    assert "event.source_id == 0 || !permitted_source_action(&event.action)" in source


def test_setup_binding_occurs_after_combined_preflight_at_successful_commit():
    source = (ingress.Context().root/"rust/native_event/src/order_request/mod.rs").read_text()
    checked = source.index("guards::combined(native")
    committed = source.index("let target = carry.get_or_insert_with", checked)
    bound = source.index("guards::bind_controller_setup(&mut target.events", committed)
    assert checked < committed < bound < source.index("target.events.extend(added)", bound)
    assert "controller_setup.push(RISK_OBSERVATIONS_SETUP_ID)" in source
