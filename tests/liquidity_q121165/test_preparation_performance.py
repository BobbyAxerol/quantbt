"""Synthetic differential and execution-boundary proofs, not market evidence."""
import random
import subprocess
import sys

import pytest

from tools.q121_runtime.limited165 import adapter, capacity
from tools.q121_runtime.limited165.guard import ExecutionDeny
from tools.q121_runtime.limited165.source import Row
from tools.q121_runtime.limited165.synthetic import ROOT, consume, historical_view, tape
from tools.q121_runtime.limited165.units import MS
from tools.q121_runtime.limited165.view import ReferenceView


requires_monitoring = pytest.mark.skipif(not hasattr(sys, "monitoring"), reason="requires CPython monitoring")


def compare(rows, **kwargs):
    left, right = historical_view()(**kwargs), ReferenceView(**kwargs)
    for row in rows:
        left.apply(row); right.apply(row)
        assert (left.last, left.cursor, left.blocked, left.levels) == (right.last, right.cursor, right.blocked, right.levels)
        for side in (1, -1):
            for level in (1, 5, 400, 401):
                outcomes = []
                for view in (left, right):
                    try:
                        outcomes.append(("VALUE", view.quote(row.at, side, level)))
                    except ValueError as error:
                        outcomes.append(("ERROR", str(error)))
                assert outcomes[0] == outcomes[1]


def test_indexed_reference_matches_original_normal_tape():
    assert consume(historical_view(), tape()) == consume(ReferenceView, tape())


def test_valid_midstream_snapshot_replacement_clears_removed_prices_and_ages():
    compare(tape(20) + (Row(21, 20 * MS, "snapshot", ((1, 9998, 7), (-1, 10_205, 4))),
                       Row(22, 21 * MS, "absolute", ((-1, 10_205, 0), (-1, 10_206, 3)))))


@pytest.mark.parametrize("fault", ["cross", "cursor", "time", "interval", "snapshot", "unknown_age"])
def test_indexed_reference_matches_original_adverse_and_bootstrap(fault):
    rows = list(tape(20))
    kwargs = {}
    if fault == "cross": rows.append(Row(21, 20 * MS, "absolute", ((1, 10_200, 2),)))
    elif fault == "cursor": rows.append(Row(22, 20 * MS, "absolute", ()))
    elif fault == "time": rows.append(Row(21, 18 * MS, "absolute", ()))
    elif fault == "interval": rows.append(Row(21, 520 * MS + 1, "absolute", ()))
    elif fault == "snapshot": rows.append(Row(21, 20 * MS, "snapshot", ((-1, 10_100, 2), (-1, 10_100, 3))))
    else:
        kwargs = dict(bootstrap=((1, 10_000, 1000), (-1, 10_100, 1000)))
        rows = [Row(1, 0, "absolute", ((-1, 10_101, 2000),))]
    compare(rows, **kwargs)


def test_indexed_reference_randomized_updates_and_tail_removal():
    rng = random.Random(731)
    rows = list(tape(1))
    for i in range(1, 256):
        p = 10_100 + rng.randrange(700)
        rows.append(Row(i + 1, i * MS, "absolute", ((-1, p, rng.choice((0, 3, 7))),)))
    compare(rows)


def test_indexed_reference_preserves_known_state_cap_and_independent_instances():
    initial = tuple((-1, 10_100 + i, 1) for i in range(20_001))
    compare((Row(1, 0, "snapshot", initial),))
    left, right = ReferenceView(), ReferenceView()
    left.apply(tape(1)[0])
    assert right.levels == {} and right._prices == {1: [], -1: []}


def test_full_lowering_preserves_descriptors_and_future_mutation(monkeypatch):
    window = dict(start_ms=0, end_exclusive_ms=128, window_id="SYN", lineage_descriptor={})
    slots = [dict(slot=i, decision_offset_ms=at, reference_level=level, quote_fee_inclusive_cap_usdt="50",
                  command_id=i, order_id=100+i, probe_id=200+i) for i, (at, level) in enumerate(((10, 1), (70, 5)), 1)]
    case = dict(case_id="SYN", scenario="BASE", probe_slots=slots)
    rows = tape()
    actual = adapter.lower(window, rows, case)
    old = historical_view()
    with monkeypatch.context() as patch:
        patch.setattr(adapter, "ReferenceView", old); patch.setattr(capacity, "ReferenceView", old)
        expected = adapter.lower(window, rows, case)
    assert actual == expected
    changed = rows[:80] + (Row(81, 80 * MS, "snapshot", ((1, 9000, 7), (-1, 9100, 9))),)
    assert adapter.lower(window, changed, case)["slots"] == actual["slots"]


def fake_function(root, definition):
    namespace = {}
    exec(compile(definition, str(root / "src/quantbt/probe.py"), "exec"), namespace)
    return namespace


@requires_monitoring
def test_monitor_denies_repeated_alias_and_nested_calls_before_body(tmp_path):
    marks = []
    namespace = fake_function(tmp_path, "def outer():\n def simulate(marks):\n  marks.append('BODY')\n return simulate\n")
    guard = ExecutionDeny(tmp_path, tool_id=4).install()
    try:
        alias = namespace["outer"]()
        for _ in range(3):
            with pytest.raises(RuntimeError, match="FORBIDDEN"):
                alias(marks)
        assert marks == [] and len(guard.denied) == 3
    finally:
        guard.close()


@pytest.mark.parametrize("name", ["run_financial_replay", "native_financial_module", "execute", "restore", "_engine_test"])
@requires_monitoring
def test_monitor_retains_all_legacy_forbidden_names(tmp_path, name):
    fn = fake_function(tmp_path, "def " + name + "():\n raise AssertionError('BODY')\n")[name]
    guard = ExecutionDeny(tmp_path, tool_id=4).install()
    try:
        with pytest.raises(RuntimeError, match="FORBIDDEN"):
            fn()
    finally:
        guard.close()


@requires_monitoring
def test_monitor_endpoint_constructor_and_busy_slot_fail_closed(tmp_path):
    cls = fake_function(tmp_path, "class QuantBTEndpoint:\n def __init__(self):\n  raise AssertionError('BODY')\n")["QuantBTEndpoint"]
    guard = ExecutionDeny(tmp_path, tool_id=4).install()
    try:
        with pytest.raises(RuntimeError, match="FORBIDDEN"): cls()
        with pytest.raises(RuntimeError, match="BUSY"): ExecutionDeny(tmp_path, tool_id=4).install()
    finally:
        guard.close()
    assert sys.monitoring.get_tool(4) is None


@requires_monitoring
def test_monitor_checks_runtime_self_even_after_shared_constructor_safe_warmup(tmp_path):
    marks = []
    namespace = fake_function(tmp_path, "class Base:\n def __init__(self, marks):\n  marks.append('BODY')\nclass QuantBTEndpoint(Base):\n pass\n")
    guard = ExecutionDeny(tmp_path, tool_id=4).install()
    try:
        namespace["Base"](marks)
        assert marks == ["BODY"]
        with pytest.raises(RuntimeError, match="FORBIDDEN"):
            namespace["QuantBTEndpoint"](marks)
        assert marks == ["BODY"]
    finally:
        guard.close()


@requires_monitoring
def test_monitor_reinstall_does_not_reuse_safe_site_decision_for_new_scope(tmp_path):
    fn = fake_function(tmp_path, "def simulate():\n return 7\n")["simulate"]
    guard = ExecutionDeny(tmp_path / "other", tool_id=4).install()
    try:
        assert fn() == 7
    finally:
        guard.close()
    guard = ExecutionDeny(tmp_path, tool_id=4).install()
    try:
        with pytest.raises(RuntimeError, match="FORBIDDEN"): fn()
    finally:
        guard.close()


@pytest.mark.parametrize("mode", ["next", "throw"])
@requires_monitoring
def test_monitor_also_denies_already_started_generator_resume(tmp_path, mode):
    fn = fake_function(tmp_path, "def simulate():\n yield 1\n yield 2\n")["simulate"]
    iterator = fn()
    assert next(iterator) == 1
    guard = ExecutionDeny(tmp_path, tool_id=4).install()
    try:
        with pytest.raises(RuntimeError, match="FORBIDDEN"):
            next(iterator) if mode == "next" else iterator.throw(ValueError("probe"))
    finally:
        guard.close()
        iterator.close()


@requires_monitoring
def test_monitor_safe_repeated_sites_disable_without_disarming_denial(tmp_path):
    guard = ExecutionDeny(tmp_path, tool_id=4).install()
    def safe(): return sum(range(10))
    try:
        assert [safe() for _ in range(100)] == [45] * 100
        assert guard.disabled > 0 and guard.snapshot()["mode"] == "CPYTHON_ENTRY_MONITOR_DISABLE_SAFE_SITES"
        guard.active = False
        with pytest.raises(RuntimeError, match="NOT_ACTIVE"): guard.snapshot()
        guard.active = True
    finally:
        guard.close()


def test_monitor_unavailable_rejects_worker_start(tmp_path, monkeypatch):
    monkeypatch.setattr("tools.q121_runtime.limited165.guard.sys", object())
    guard = ExecutionDeny(tmp_path, tool_id=4)
    with pytest.raises(RuntimeError, match="COLD_MONITORING_UNAVAILABLE_OR_BUSY"):
        guard.install()
    assert not guard.active


def test_synthetic_worker_blocks_dirfd_relative_real_payload_open(tmp_path):
    probe = """
from pathlib import Path
import sys
from tools.q121_runtime.campaign164_store import read_file
from tools.q121_runtime.preparation165_worker import real_source_guard

root = Path(sys.argv[1])
directory = root / ".maturin/q121-16-5/attempt-001/one-day-source-01/normalized"
directory.mkdir(parents=True)
basename = "book-0.jsonl.gz"
(directory / basename).write_bytes(b"synthetic probe")
denied = []
sys.addaudithook(real_source_guard(root, {basename}, False, denied))
try:
    read_file(directory, basename, 32)
except RuntimeError as error:
    assert str(error) == "REAL_SOURCE_READ_REQUIRES_SEPARATE_LAUNCH_APPROVAL"
else:
    raise AssertionError("read reached the protected file")
assert denied == [basename]
"""
    finished = subprocess.run(
        [sys.executable, "-B", "-c", probe, str(tmp_path)], cwd=ROOT, capture_output=True, text=True
    )
    assert finished.returncode == 0, finished.stdout + finished.stderr


def test_registered_profile_tape_is_fresh_under_both_reference_views():
    from tools.q121_runtime.limited165.synthetic import consume, historical_view, tape
    rows = tape(128)
    assert rows[-1].at - rows[0].at < 250_000_000
    assert consume(historical_view(), rows) == consume(ReferenceView, rows)
