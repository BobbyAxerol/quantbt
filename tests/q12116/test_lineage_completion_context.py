"""Pure completion-context declarations; no source seal, native or build calls."""
import os

import pytest

from tools.q121_runtime import lineage167_completion_lane as lane


@pytest.fixture(autouse=True)
def no_execution(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail("context declaration tests cannot execute git, native or sealing")
    for name in ("source_pins", "public_source_pins", "native_identity"):
        monkeypatch.setattr(lane, name, denied)
    monkeypatch.setattr(lane.subprocess, "check_output", denied)
    monkeypatch.setattr(lane.subprocess, "run", denied)
    monkeypatch.setattr(lane.subprocess, "Popen", denied)
    monkeypatch.setattr(lane.q, "pins", denied)


def test_exact_completion_roster_and_new_only_lane():
    context = lane.Context()
    assert context.order == (
        "pure", "architecture", "cold-prefix", "stage", "surface",
        "control-selected-only", "control-exact-alias", "reconcile",
    )
    assert lane.GRANTS == {"control-selected-only": 2, "control-exact-alias": 2}
    assert lane.lanes(context) == (context.root / lane.LANE,)
    assert context.lane not in tuple(context.root / name for name in lane.PREDECESSORS)
    assert len(lane.PREDECESSORS) == 8
    assert context.tests == (*lane.PUBLIC_TEST_FILES, "tests/q12116/test_lineage_completion_context.py",
                             "tests/q12116/test_lineage_retained_clock_assessment.py")
    assert len(context.tests) == 6
    assert all(path.is_relative_to(context.lane / "scratch") for path in context.roots)


@pytest.mark.parametrize("name", lane.ORDER)
def test_registered_commands_use_new_cli_except_original_architecture(name):
    context = lane.Context()
    if name == "architecture":
        assert context.command(name) == lane.BaseContext.command(context, name)
    else:
        assert context.command(name) == [
            context.python, "-B", "-m", "tools.q121_runtime.lineage167_completion_lane", "worker", name,
        ]


@pytest.mark.parametrize("name", ("native-build", "toolchain", "rust-engine", "rust-ffi", "retry", ""))
def test_no_build_or_unregistered_command(name):
    with pytest.raises(ValueError, match="no build or retry"):
        lane.Context().command(name)


@pytest.mark.parametrize("name", lane.ORDER)
def test_cold_metadata_root_only_and_runtime_fresh_native_first(name):
    context = lane.Context()
    env = context.environment(name, {
        "PATH": "/usr/bin", "PYTHONPATH": "/bad", "PYTHONHOME": "/bad",
        "QUANTBT_UNREGISTERED": "yes", "Q121_UNREGISTERED": "yes", "OMP_NUM_THREADS": "99",
    })
    expected = [context.root] if name in ("pure", "architecture", "cold-prefix", "stage") else [
        context.roots[2], context.root / "src", context.root,
    ]
    assert env["PYTHONPATH"].split(os.pathsep) == list(map(str, expected))
    assert "PYTHONHOME" not in env and "QUANTBT_UNREGISTERED" not in env and "Q121_UNREGISTERED" not in env
    assert all(env[key] == "1" for key in (
        "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS",
        "NUMEXPR_NUM_THREADS", "RAYON_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OMP_THREAD_LIMIT",
    ))
    assert env["CARGO_NET_OFFLINE"] == "true"
    assert env["TMPDIR"] == str(context.roots[3])
    assert context.rss_limit(name) == (512 * 1024**2 if name in (
        "pure", "architecture", "cold-prefix"
    ) else 2 * 1024**3)


def test_exact_limits_clock_and_unchanged_native_paths():
    context, original = lane.Context(), lane.BaseContext()
    assert (context.wheels, context.native_receipt, context.native_pins) == (
        original.wheels, original.native_receipt, original.native_pins,
    )
    assert lane.LIMITS == dict(
        command_seconds=900, source_command_seconds=600, control_seconds=120,
        source_rss_bytes=512 * 1024**2, rss_bytes=2 * 1024**3,
        scratch_bytes=512 * 1024**2, retained_bytes=32 * 1024**2,
        protected_previous_bytes=15 * 1024**2, new_native_invocations=4,
        previous_actual_native_invocations=5, maximum_combined_native_invocations=9,
    )
    assert 5 + sum(lane.GRANTS.values()) == 9
    assert lane.FIRST_MAIN_READ == "2026-11-15T08:09:40Z"
    assert lane.DEADLINE == lane.datetime(2026, 11, 15, 9, 9, 40, tzinfo=lane.timezone.utc).timestamp()
    assert lane.PRIOR_COMMAND_SECONDS == 59.457496497780085
    assert lane.PRIOR_CLEANUP_SECONDS == 10.24530835612677


def test_seal_requires_main_writer_confirmation_before_any_source_or_native_call():
    with pytest.raises(ValueError, match="all writers finished"):
        lane.seal(lane.Context())
