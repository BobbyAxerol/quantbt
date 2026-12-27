"""SOURCE-ONLY: raw contract, isolated scalar probes and economic AST parity.

Never import vectorized, execute an account kernel, access .py_func, or compile
Numba here. Actual enabled/disabled JIT parity and financial golden traces need
a later admitted lane; these cold tests cannot qualify them or scored_bars.
"""

import ast
import builtins
from collections import Counter
from copy import deepcopy
from dataclasses import FrozenInstanceError
import gc
import importlib.util
from pathlib import Path
import pickle
import sys
from textwrap import dedent, indent
import weakref

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "src/quantbt/core/numba_units_work.py"
VECTORIZED = ROOT / "src/quantbt/core/vectorized.py"
SPEC = importlib.util.spec_from_file_location("_q12116_numba_units_work_cold", CONTRACT)
work_contract = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = work_contract
SPEC.loader.exec_module(work_contract)

HELPERS = (
    "_numba_units_work_bump", "_numba_units_work_command", "_numba_units_work_fill",
)


def source_tree():
    return ast.parse(VECTORIZED.read_bytes(), filename=str(VECTORIZED))


def kernel_node():
    nodes = [node for node in source_tree().body
             if isinstance(node, ast.FunctionDef) and node.name == "_engine_units_v2"]
    assert len(nodes) == 1
    return nodes[0]


@pytest.fixture
def scalar_helpers():
    # Only these three scalar functions are executable in this test file.
    nodes = [deepcopy(node) for node in source_tree().body
             if isinstance(node, ast.FunctionDef) and node.name in HELPERS]
    assert tuple(node.name for node in nodes) == HELPERS
    for node in nodes:
        node.decorator_list = []
    namespace = {name: value for name, value in vars(work_contract).items()
                 if name.startswith(("WORK_", "STAGE_")) or name == "UINT64_MAX"}
    namespace.update(np=np, __builtins__={"abs": abs})
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<scalar-probes-only>", "exec"), namespace)
    return tuple(namespace[name] for name in HELPERS)


def returned_prefix(*, steps=2, commands=3, fills=2, reason=0, tail=0):
    """Synthetic raw words only, not an account simulation or expected roster."""
    c = work_contract
    work = c.new_numba_units_work()
    for slot in (c.WORK_ENTERED, c.WORK_STARTED, c.WORK_OPENING_ENTERED,
                 c.WORK_OPENING_COMPLETED, c.WORK_RETURNED):
        work[slot] = 1
    work[c.WORK_EXECUTABLE_ENTERED] = steps
    work[c.WORK_EXECUTABLE_COMPLETED] = steps
    work[c.WORK_LAST_ENTERED_BAR_PLUS_ONE] = steps + 1 if steps else 0
    work[c.WORK_LAST_COMPLETED_BAR_PLUS_ONE] = steps + 1 if steps else 0
    work[c.WORK_SUBMITTED_COMMANDS] = commands
    work[c.WORK_COMMITTED_FILLS] = fills
    work[c.WORK_LIQUIDATION_REASON] = reason
    work[c.WORK_LIQUIDATION_COMPLETED] = 1 if reason else 0
    work[c.WORK_TAIL_ENTERED] = tail
    work[c.WORK_TAIL_COMPLETED] = tail
    work[c.WORK_STAGE] = c.STAGE_RETURNED
    return work


def active_prefix(*, completed=0, commands=0, fills=0):
    c = work_contract
    work = returned_prefix(steps=completed, commands=commands, fills=fills)
    work[c.WORK_RETURNED] = 0
    work[c.WORK_EXECUTABLE_ENTERED] = completed + 1
    work[c.WORK_LAST_ENTERED_BAR_PLUS_ONE] = completed + 2
    work[c.WORK_STAGE] = c.STAGE_EXECUTABLE
    return work


def test_fixed_layout_fresh_ownership_and_no_scored_bar_ratification():
    c = work_contract
    first, second = c.new_numba_units_work(), c.new_numba_units_work()
    assert first.shape == (24,) and first.dtype == np.dtype(np.uint64)
    assert first.nbytes == 192 and first.flags.owndata and first.base is None
    assert first.flags.c_contiguous and first.flags.aligned and first.flags.writeable
    assert not np.shares_memory(first, second)
    assert tuple(int(word) for word in first) == (1, *(0 for _ in range(23)))
    assert len(c.WORK_FIELDS) == len(set(c.WORK_FIELDS)) == 24
    assert c.WORK_RESERVED == (20, 21, 22, 23)
    c.validate_numba_units_work(first, fresh=True)
    frozen = c.freeze_numba_units_work(first)
    assert frozen.value(c.WORK_ENTERED) == 0
    assert frozen.scored_bars is None
    assert frozen.scored_bars_reason == "NUMBA_SCORING_CALENDAR_MAPPING_UNRATIFIED"


@pytest.mark.parametrize("kind", [
    "list", "subclass", "signed", "foreign_endian", "wrong_shape", "wrong_length",
    "strided", "view", "readonly", "unaligned", "version", "reserved",
])
def test_strict_storage_and_layout_rejection_before_delegation(kind):
    c = work_contract
    work = c.new_numba_units_work()
    if kind == "list":
        work = work.tolist()
    elif kind == "subclass":
        work = work.view(type("ArraySubclass", (np.ndarray,), {}))
    elif kind == "signed":
        work = np.zeros(24, dtype=np.int64)
    elif kind == "foreign_endian":
        work = np.zeros(24, dtype=np.dtype(np.uint64).newbyteorder("S"))
    elif kind == "wrong_shape":
        work = np.zeros((2, 12), dtype=np.uint64)
    elif kind == "wrong_length":
        work = np.zeros(25, dtype=np.uint64)
    elif kind == "strided":
        work = np.zeros(48, dtype=np.uint64)[::2]
    elif kind == "view":
        work = work.view()
    elif kind == "readonly":
        work.flags.writeable = False
    elif kind == "unaligned":
        work = np.ndarray((24,), dtype=np.uint64, buffer=np.zeros(193, dtype=np.uint8), offset=1)
    elif kind == "version":
        work[c.WORK_VERSION] = 2
    elif kind == "reserved":
        work[c.WORK_RESERVED[-1]] = 1
    for reader in (c.validate_numba_units_work, c.freeze_numba_units_work):
        with pytest.raises((TypeError, ValueError)):
            reader(work)


@pytest.mark.parametrize("fresh", [0, 1, None, np.bool_(True), "yes"])
def test_fresh_requires_exact_boolean(fresh):
    with pytest.raises(TypeError):
        work_contract.validate_numba_units_work(work_contract.new_numba_units_work(), fresh=fresh)


def test_used_prefix_cannot_be_admitted_as_fresh_and_is_never_reset():
    c = work_contract
    work = returned_prefix()
    before = work.copy()
    c.validate_numba_units_work(work)
    with pytest.raises(ValueError, match="not fresh"):
        c.validate_numba_units_work(work, fresh=True)
    np.testing.assert_array_equal(work, before)


@pytest.mark.parametrize("bad", [
    [], (1,), tuple([True] + [0] * 23), tuple([np.uint64(1)] + [0] * 23),
    tuple([1, -1] + [0] * 22), tuple([1, 1 << 64] + [0] * 22),
])
def test_snapshot_constructor_rejects_coercion_mutability_and_out_of_range_words(bad):
    with pytest.raises((TypeError, ValueError)):
        work_contract.NumbaUnitOwnerSnapshot(bad)


@pytest.mark.parametrize("slot,bit", [(18, 0), (18, 15), (18, 16), (18, 23), (19, 0), (19, 23)])
def test_unknown_or_noncount_overflow_bits_are_rejected(slot, bit):
    work = returned_prefix()
    work[slot] = 1 << bit
    with pytest.raises(ValueError, match="bits"):
        work_contract.freeze_numba_units_work(work)


def test_overflow_flag_requires_preserved_maximum_prefix():
    c = work_contract
    work = returned_prefix()
    work[c.WORK_OVERFLOW_MASK] = 1 << c.WORK_SUBMITTED_COMMANDS
    with pytest.raises(ValueError, match="maximum raw prefix"):
        c.freeze_numba_units_work(work)


def test_detached_exact_integers_pickle_and_fresh_metadata():
    c = work_contract
    work = returned_prefix(commands=(1 << 53) + 7, fills=1)
    owner = weakref.ref(work)
    frozen = c.freeze_numba_units_work(work)
    assert type(frozen.values) is tuple and all(type(word) is int for word in frozen.values)
    assert frozen.value(c.WORK_SUBMITTED_COMMANDS) == (1 << 53) + 7
    clone = pickle.loads(pickle.dumps(frozen))
    assert clone == frozen == deepcopy(frozen)
    with pytest.raises(FrozenInstanceError):
        frozen.values = ()
    metadata = frozen.metadata()
    metadata["raw"]["submitted_commands"] = -1
    metadata["observations"]["entered"] = None
    assert frozen.metadata()["raw"]["submitted_commands"] == (1 << 53) + 7
    assert frozen.metadata()["observations"]["entered"] == 1
    work[:] = 0
    del work
    gc.collect()
    assert owner() is None and clone.value(c.WORK_COMMITTED_FILLS) == 1
    assert frozen.scored_bars is None


@pytest.mark.parametrize("slot", [True, np.int64(1), -1, 0, 18, 19, 20, 24, "entered"])
def test_observation_accessor_rejects_foreign_slots(slot):
    frozen = work_contract.freeze_numba_units_work(returned_prefix())
    with pytest.raises(ValueError):
        frozen.value(slot)


def test_valid_early_frontiers_and_unfinished_step_remain_prefixes():
    c = work_contract
    work = c.new_numba_units_work()
    frontiers = [c.freeze_numba_units_work(work)]
    for slot, stage in (
        (c.WORK_ENTERED, c.STAGE_ENTERED), (c.WORK_STARTED, c.STAGE_STARTED),
        (c.WORK_OPENING_ENTERED, c.STAGE_OPENING),
        (c.WORK_OPENING_COMPLETED, c.STAGE_OPENING_COMPLETED),
    ):
        work[slot] = 1
        work[c.WORK_STAGE] = stage
        frontiers.append(c.freeze_numba_units_work(work))
    assert [s.value(c.WORK_STARTED) for s in frontiers] == [0, 0, 1, 1, 1]
    assert [s.value(c.WORK_OPENING_COMPLETED) for s in frontiers] == [0, 0, 0, 0, 1]
    unfinished = c.freeze_numba_units_work(active_prefix(commands=1, fills=1))
    assert unfinished.value(c.WORK_EXECUTABLE_ENTERED) == 1
    assert unfinished.value(c.WORK_EXECUTABLE_COMPLETED) == 0
    assert unfinished.value(c.WORK_COMMITTED_FILLS) == 1
    assert unfinished.value(c.WORK_RETURNED) == 0
    assert unfinished.value(c.WORK_LAST_ENTERED_BAR_PLUS_ONE) == 2


def test_opening_only_return_has_no_commands_fills_or_executable_steps():
    c = work_contract
    work = returned_prefix(steps=0, commands=0, fills=0)
    frozen = c.freeze_numba_units_work(work)
    assert frozen.value(c.WORK_OPENING_COMPLETED) == frozen.value(c.WORK_RETURNED) == 1
    assert frozen.value(c.WORK_EXECUTABLE_COMPLETED) == 0
    for slot in (c.WORK_SUBMITTED_COMMANDS, c.WORK_COMMITTED_FILLS, c.WORK_UNRESOLVED_TARGET_REJECTS):
        work[slot] = 1
        with pytest.raises(ValueError):
            c.freeze_numba_units_work(work)
        work[slot] = 0


@pytest.mark.parametrize("reason", [1, 2, 3])
def test_transition_failure_and_tail_frontiers_keep_distinct_raw_progress(reason):
    c = work_contract
    transition = active_prefix(commands=2, fills=1)
    transition[c.WORK_LIQUIDATION_REASON] = reason
    transition[c.WORK_STAGE] = c.STAGE_LIQUIDATION_TRANSITION
    failed = c.freeze_numba_units_work(transition)
    assert failed.value(c.WORK_LIQUIDATION_COMPLETED) == 0
    assert failed.value(c.WORK_EXECUTABLE_COMPLETED) == 0
    assert failed.value(c.WORK_COMMITTED_FILLS) == 1
    tail = returned_prefix(steps=1, commands=2, fills=1, reason=reason)
    tail[c.WORK_RETURNED] = 0
    tail[c.WORK_EXECUTABLE_ENTERED] = 2
    tail[c.WORK_LAST_ENTERED_BAR_PLUS_ONE] = 3
    tail[c.WORK_TAIL_ENTERED] = 1
    tail[c.WORK_STAGE] = c.STAGE_LIQUIDATION_TAIL
    prefix = c.freeze_numba_units_work(tail)
    assert prefix.value(c.WORK_TAIL_ENTERED) == 1 and prefix.value(c.WORK_TAIL_COMPLETED) == 0
    complete = c.freeze_numba_units_work(returned_prefix(steps=4, reason=reason, tail=3))
    assert complete.value(c.WORK_LIQUIDATION_COMPLETED) == 1
    assert complete.value(c.WORK_TAIL_COMPLETED) == 3
    assert complete.value(c.WORK_EXECUTABLE_COMPLETED) == 4
    assert complete.scored_bars is None


@pytest.mark.parametrize("changes", [
    {"WORK_ENTERED": 2}, {"WORK_STARTED": 0}, {"WORK_OPENING_ENTERED": 0},
    {"WORK_OPENING_COMPLETED": 0}, {"WORK_RETURNED": 2}, {"WORK_STAGE": 99},
    {"WORK_LIQUIDATION_REASON": 4}, {"WORK_LIQUIDATION_COMPLETED": 2},
    {"WORK_LIQUIDATION_COMPLETED": 1}, {"WORK_TAIL_ENTERED": 1},
    {"WORK_TAIL_COMPLETED": 1}, {"WORK_EXECUTABLE_COMPLETED": 3},
    {"WORK_EXECUTABLE_ENTERED": 5, "WORK_LAST_ENTERED_BAR_PLUS_ONE": 6},
    {"WORK_LAST_ENTERED_BAR_PLUS_ONE": 2}, {"WORK_LAST_COMPLETED_BAR_PLUS_ONE": 2},
    {"WORK_COMMITTED_FILLS": 4}, {"WORK_STAGE": 5}, {"WORK_RETURNED": 0},
    {"WORK_STAGE": 1, "WORK_RETURNED": 0}, {"WORK_STAGE": 2, "WORK_RETURNED": 0},
    {"WORK_STAGE": 3, "WORK_RETURNED": 0}, {"WORK_STAGE": 4, "WORK_RETURNED": 0},
    {"WORK_LIQUIDATION_REASON": 1},
])
def test_strict_cross_field_frontier_rejection(changes):
    c = work_contract
    work = returned_prefix()
    for name, value in changes.items():
        work[getattr(c, name)] = value
    with pytest.raises(ValueError):
        c.freeze_numba_units_work(work)


@pytest.mark.parametrize("slot", work_contract.WORK_COUNT_SLOTS)
def test_checked_unsigned_bump_never_wraps_or_changes_another_counter(slot, scalar_helpers):
    c = work_contract
    bump, _, _ = scalar_helpers
    work = c.new_numba_units_work()
    work[slot] = c.UINT64_MAX - 1
    with np.errstate(over="raise", invalid="raise"):
        bump(work, slot)
        assert int(work[slot]) == c.UINT64_MAX and int(work[c.WORK_OVERFLOW_MASK]) == 0
        bump(work, slot)
        bump(work, slot)
    assert int(work[slot]) == c.UINT64_MAX
    assert int(work[c.WORK_OVERFLOW_MASK]) == 1 << slot
    assert int(work[c.WORK_INTEGRITY_MASK]) == 0
    assert all(int(work[other]) == 0 for other in c.WORK_COUNT_SLOTS if other != slot)


@pytest.mark.parametrize("target,position,delta,count,invalid", [
    (3.0, 0.0, 3.0, 1, False), (0.0, 2.0, -2.0, 1, False),
    (1.0, 2.0, -1.0, 1, False), (-1.0, 2.0, -3.0, 1, False),
    (1e-12, 0.0, 1e-12, 1, False), (-1e-12, 0.0, -1e-12, 1, False),
    (9e-13, 0.0, 9e-13, 0, False), (0.0, 0.0, 0.0, 0, False),
    (float("nan"), 0.0, float("nan"), 0, False),
    (float("inf"), 0.0, float("inf"), 0, False),
    (-float("inf"), 0.0, -float("inf"), 0, False),
    (1.0, float("nan"), float("nan"), 0, True),
    (1.0, float("inf"), -float("inf"), 0, True),
    (1e308, -1e308, float("inf"), 0, True),
])
def test_resolved_command_scalar_rule(target, position, delta, count, invalid, scalar_helpers):
    c = work_contract
    _, command, _ = scalar_helpers
    work = c.new_numba_units_work()
    command(work, target, position, delta)
    assert int(work[c.WORK_SUBMITTED_COMMANDS]) == count
    assert int(work[c.WORK_INTEGRITY_MASK]) == ((1 << c.WORK_SUBMITTED_COMMANDS) if invalid else 0)
    assert int(work[c.WORK_COMMITTED_FILLS]) == 0
    assert int(work[c.WORK_UNRESOLVED_TARGET_REJECTS]) == 0


@pytest.mark.parametrize("target,delta,valid", [
    (3.0, 3.0, True), (0.0, -2.0, True), (-1.0, -3.0, True),
    (1e-12, 1e-12, True), (-1e-12, -1e-12, True),
    (0.0, 0.0, False), (9e-13, 9e-13, False),
    (float("nan"), 1.0, False), (float("inf"), 1.0, False),
    (1.0, float("nan"), False), (1.0, float("inf"), False),
])
def test_live_fill_scalar_rule_and_nonfinite_integrity(target, delta, valid, scalar_helpers):
    c = work_contract
    _, _, fill = scalar_helpers
    work = c.new_numba_units_work()
    fill(work, target, delta)
    assert int(work[c.WORK_COMMITTED_FILLS]) == int(valid)
    assert int(work[c.WORK_INTEGRITY_MASK]) == (0 if valid else (1 << c.WORK_COMMITTED_FILLS))
    assert int(work[c.WORK_SUBMITTED_COMMANDS]) == 0


def test_repeated_admissions_and_reversal_are_events_not_symbol_cells(scalar_helpers):
    c = work_contract
    _, command, fill = scalar_helpers
    work = c.new_numba_units_work()
    for _ in range(3):
        command(work, 1.0, 0.0, 1.0)
    assert int(work[c.WORK_SUBMITTED_COMMANDS]) == 3
    assert int(work[c.WORK_COMMITTED_FILLS]) == 0
    command(work, -1.0, 2.0, -3.0)
    fill(work, -1.0, -3.0)
    command(work, 0.0, -1.0, 1.0)
    fill(work, 0.0, 1.0)
    assert int(work[c.WORK_SUBMITTED_COMMANDS]) == 5
    assert int(work[c.WORK_COMMITTED_FILLS]) == 2


@pytest.mark.parametrize("slot,flag", [
    (work_contract.WORK_SUBMITTED_COMMANDS, work_contract.WORK_OVERFLOW_MASK),
    (work_contract.WORK_COMMITTED_FILLS, work_contract.WORK_INTEGRITY_MASK),
    (work_contract.WORK_EXECUTABLE_ENTERED, work_contract.WORK_OVERFLOW_MASK),
    (work_contract.WORK_EXECUTABLE_COMPLETED, work_contract.WORK_OVERFLOW_MASK),
])
def test_unavailable_field_keeps_prefix_without_bogus_dependent_invariants(slot, flag):
    c = work_contract
    work = returned_prefix()
    work[slot] = c.UINT64_MAX
    work[flag] = 1 << slot
    frozen = c.freeze_numba_units_work(work)
    assert frozen.value(slot) is None and frozen.values[slot] == c.UINT64_MAX
    assert frozen.value(c.WORK_STARTED) == 1
    assert frozen.scored_bars is None
    assert frozen.metadata()["observations"][c.WORK_FIELDS[slot]] is None


def test_scalar_submission_and_commit_failure_masks_do_not_stop_later_observations(scalar_helpers):
    c = work_contract
    _, command, fill = scalar_helpers
    work = active_prefix()
    command(work, 1e308, -1e308, float("inf"))
    fill(work, 1e308, float("inf"))
    command(work, 1.0, 0.0, 1.0)
    fill(work, 1.0, 1.0)
    frozen = c.freeze_numba_units_work(work)
    assert frozen.values[c.WORK_SUBMITTED_COMMANDS] == frozen.values[c.WORK_COMMITTED_FILLS] == 1
    assert frozen.value(c.WORK_SUBMITTED_COMMANDS) is frozen.value(c.WORK_COMMITTED_FILLS) is None
    assert frozen.value(c.WORK_EXECUTABLE_ENTERED) == 1


def test_core_contract_import_boundary(monkeypatch):
    imports = [node for node in ast.walk(ast.parse(CONTRACT.read_bytes()))
               if isinstance(node, (ast.Import, ast.ImportFrom))]
    assert {name for node in imports for name in (
        (node.module,) if isinstance(node, ast.ImportFrom) else tuple(alias.name for alias in node.names)
    )} == {"__future__", "dataclasses", "numpy"}
    original = builtins.__import__
    denied = []

    def guarded(name, *args, **kwargs):
        if name == "numba" or name.startswith(("numba.", "quantbt.")):
            denied.append(name)
            raise AssertionError("forbidden core contract import: " + name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    spec = importlib.util.spec_from_file_location("_q12116_numba_units_work_guarded", CONTRACT)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    assert module.freeze_numba_units_work(module.new_numba_units_work()).values[0] == 1
    assert denied == []


def dump(node):
    return ast.dump(node, include_attributes=False)


def statement(source):
    nodes = ast.parse(dedent(source)).body
    assert len(nodes) == 1
    return nodes[0]


def index_of(body, source):
    matches = [i for i, node in enumerate(body) if dump(node) == dump(statement(source))]
    assert len(matches) == 1, source
    return matches[0]


def is_probe(node):
    return isinstance(node, ast.If) and dump(node.test) == dump(ast.parse("work is not None", mode="eval").body)


def assert_probe_only(node):
    assert is_probe(node) and not node.orelse
    for child in ast.walk(node):
        assert not isinstance(child, (ast.Return, ast.Raise, ast.Break, ast.Continue,
                                      ast.For, ast.While, ast.Try, ast.With, ast.FunctionDef))
        if isinstance(child, ast.Name):
            assert not isinstance(child.ctx, ast.Store)
        if isinstance(child, ast.Subscript) and isinstance(child.ctx, ast.Store):
            assert isinstance(child.value, ast.Name) and child.value.id == "work"
            assert isinstance(child.slice, ast.Name) and child.slice.id.startswith("WORK_")
        if isinstance(child, ast.Call):
            assert ast.unparse(child.func) in {*HELPERS, "np.uint64", "np.isfinite"}


class RemoveProbes(ast.NodeTransformer):
    def visit_If(self, node):
        if is_probe(node):
            assert_probe_only(node)
            return None
        return self.generic_visit(node)


def test_single_kernel_original_arguments_and_all_twelve_economic_returns_unchanged():
    engine = kernel_node()
    historical = dedent(ORIGINAL_KERNEL)
    previous_guard = "            if (not reduction and required > avail) or fee_cost + slip_cost > equity + 1e-12:"
    # EP-04 and EP-09 admit paid reductions of actual zero-MMR inventory
    # and require new exposure to clear projected maintenance after costs.
    # The historical returns and every unrelated statement remain pinned.
    approved_guard = indent(dedent("""\
        projected_mm = max(0.0, close_mm + (abs(target) - abs(current_pos[s])) * c * cs * maint_ratio)
        deficit_close = maint_ratio == 0.0 and reduction and equity <= 0.0
        maintenance_breach = projected_mm > 0.0 and equity - fee_cost - slip_cost <= projected_mm
        increase_unfunded = not reduction and (equity <= 0.0 or required > avail or maintenance_breach)
        costs_unfunded = fee_cost + slip_cost > equity + 1e-12
        if not package_prechecked and (increase_unfunded or (costs_unfunded and not deficit_close)):
    """).rstrip(), " " * 12)
    assert historical.count(previous_guard) == 1
    position_commit = "            current_pos[s] = target\n"
    assert historical.count(position_commit) == 1
    expected_source = historical.replace(previous_guard, approved_guard, 1).replace(
        position_commit, position_commit + "            close_mm = projected_mm\n", 1,
    )
    expected = ast.parse(expected_source).body[0]
    # Atomic packages bypass this per-leg guard only by explicit request.
    assert [(arg.arg, default.value) for arg, default in
            zip(engine.args.args[-2:], engine.args.defaults[-2:], strict=True)] == [
        ("work", None), ("package_prechecked", False)]
    stripped = RemoveProbes().visit(deepcopy(engine))
    del stripped.args.args[-2:]
    del stripped.args.defaults[-2:]
    binding, terminal = stripped.body[-2:]
    assert isinstance(binding, ast.Assign) and len(binding.targets) == 1
    assert dump(binding.targets[0]) == dump(ast.Name(id="_economic_result", ctx=ast.Store()))
    assert dump(terminal) == dump(statement("return _economic_result"))
    assert dump(binding.value) == dump(expected.body[-1].value)
    assert sum(isinstance(node, ast.Name) and node.id == "_economic_result"
               for node in ast.walk(stripped)) == 2
    # Undo only this exact tuple-ready binding; no other return rewrite is allowed.
    stripped.body[-2:] = [ast.Return(value=binding.value)]
    assert dump(stripped) == dump(expected)
    assert len(binding.value.elts) == 12
    assert tuple(node.id for node in binding.value.elts) == (
        "equity_curve", "pos_out", "fee_arr", "turnover_arr", "funding_arr",
        "init_margin", "maint_margin", "rejected", "reject_code", "liq_flag", "liq_idx", "liq_reason",
    )
    assert not any(isinstance(node, ast.Name) and node.id == "work" for node in ast.walk(stripped))
    assert sum(isinstance(node, ast.Name) and node.id == "package_prechecked"
               for node in ast.walk(stripped)) == 1


def test_all_eighteen_probe_sites_and_every_loop_exit_are_exactly_audited():
    engine = kernel_node()
    audited = set()

    def check(node, expected):
        assert_probe_only(node)
        assert dump(ast.Module(body=node.body, type_ignores=[])) == dump(ast.parse(dedent(expected)))
        audited.add(id(node))

    check(engine.body[0], """
        _numba_units_work_bump(work, WORK_ENTERED)
        work[WORK_STAGE] = STAGE_ENTERED
    """)
    assert dump(engine.body[1]) == dump(statement("equity_curve = np.zeros(n_bars, dtype=np.float64)"))
    opening = index_of(engine.body, "equity_curve[0] = equity")
    assert dump(engine.body[opening - 3]) == dump(statement("liq_reason = LIQ_NONE"))
    check(engine.body[opening - 2], """
        _numba_units_work_bump(work, WORK_STARTED)
        work[WORK_STAGE] = STAGE_STARTED
    """)
    check(engine.body[opening - 1], """
        _numba_units_work_bump(work, WORK_OPENING_ENTERED)
        work[WORK_STAGE] = STAGE_OPENING
    """)
    check(engine.body[opening + 1], """
        _numba_units_work_bump(work, WORK_OPENING_COMPLETED)
        work[WORK_STAGE] = STAGE_OPENING_COMPLETED
    """)
    loop = next(node for node in engine.body if isinstance(node, ast.For))
    assert ast.unparse(loop.iter) == "range(1, n_bars)"
    check(loop.body[0], """
        _numba_units_work_bump(work, WORK_EXECUTABLE_ENTERED)
        work[WORK_LAST_ENTERED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
        work[WORK_STAGE] = STAGE_EXECUTABLE
    """)
    tail = loop.body[1]
    assert isinstance(tail, ast.If) and ast.unparse(tail.test) == "liq_flag"
    check(tail.body[0], """
        _numba_units_work_bump(work, WORK_TAIL_ENTERED)
        work[WORK_STAGE] = STAGE_LIQUIDATION_TAIL
    """)
    assert isinstance(tail.body[-3], ast.For)
    assert ast.unparse(tail.body[-3].body[-1]) == "pos_out[i, s] = 0.0"
    check(tail.body[-2], """
        _numba_units_work_bump(work, WORK_TAIL_COMPLETED)
        _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
        work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
        work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED
    """)
    assert isinstance(tail.body[-1], ast.Continue)

    transitions = []
    for branch in loop.body:
        if not isinstance(branch, ast.If) or is_probe(branch):
            continue
        for i, node in enumerate(branch.body):
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "liq_reason"):
                transitions.append((branch, i, node.value.id))
    assert tuple(reason for _, _, reason in transitions) == (
        "LIQ_INTRABAR", "LIQ_AFTER_FUNDING", "LIQ_AFTER_REBALANCE",
    )
    for branch, reason_index, reason in transitions:
        check(branch.body[reason_index + 1], f"""
            work[WORK_LIQUIDATION_REASON] = {reason}
            work[WORK_STAGE] = STAGE_LIQUIDATION_TRANSITION
        """)
        assert ast.unparse(branch.body[reason_index + 2].test) == "attribution is not None"
        check(branch.body[-2], """
            _numba_units_work_bump(work, WORK_LIQUIDATION_COMPLETED)
            _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
            work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
            work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED
        """)
        assert isinstance(branch.body[-1], ast.Continue)
        assert ast.unparse(branch.body[-3]) == (
            "maint_margin[i] = 0.0" if reason == "LIQ_AFTER_REBALANCE" else "equity_curve[i] = 0.0"
        )

    orders = next(node for node in loop.body if isinstance(node, ast.For)
                  and ast.unparse(node.body[0]) == "target = target_units[i, s]")
    assert ast.unparse(orders.body[1]) == "delta = target - current_pos[s]"
    assert ast.unparse(orders.body[2].test) == "abs(delta) < 1e-12"
    assert isinstance(orders.body[2].body[0], ast.Continue)
    check(orders.body[3], "_numba_units_work_command(work, target, current_pos[s], delta)")
    assert ast.unparse(orders.body[4]) == "c = closes[i, s]"
    invalid = orders.body[5]
    assert ast.unparse(invalid.test) == "not np.isfinite(target) or not np.isfinite(c) or c <= 0.0"
    assert ast.unparse(invalid.body[-3]) == "reject_code[i] = REJECT_INVALID_TARGET"
    check(invalid.body[-2], """
        if not np.isfinite(target):
            _numba_units_work_bump(work, WORK_UNRESOLVED_TARGET_REJECTS)
    """)
    assert isinstance(invalid.body[-1], ast.Continue)
    reject_codes = [node.value.id for node in ast.walk(orders)
                    if isinstance(node, ast.Assign) and any(
                        isinstance(target, ast.Subscript) and ast.unparse(target) == "reject_code[i]"
                        for target in node.targets)]
    assert set(reject_codes) == {
        "REJECT_INVALID_TARGET", "REJECT_NON_TRADABLE", "REJECT_MIN_QTY",
        "REJECT_MIN_NOTIONAL", "REJECT_INSUFFICIENT_MARGIN",
    }
    assert len(reject_codes) == 5
    commit = index_of(orders.body, "current_pos[s] = target")
    check(orders.body[commit + 1], "_numba_units_work_fill(work, target, delta)")
    assert ast.unparse(orders.body[commit - 1]) == "equity -= fee_cost + slip_cost"
    assert ast.unparse(orders.body[commit + 2]) == "close_mm = projected_mm"
    assert ast.unparse(orders.body[commit + 3]) == "fee_arr[i] += fee_cost"
    position_writes = [node for node in ast.walk(engine) if isinstance(node, ast.Assign)
                       and any(ast.unparse(target) == "current_pos[s]" for target in node.targets)]
    assert Counter(ast.unparse(node.value) for node in position_writes) == Counter({"0.0": 3, "target": 1})

    assert ast.unparse(loop.body[-2]) == "equity_curve[i] = equity"
    check(loop.body[-1], """
        _numba_units_work_bump(work, WORK_EXECUTABLE_COMPLETED)
        work[WORK_LAST_COMPLETED_BAR_PLUS_ONE] = np.uint64(i) + np.uint64(1)
        work[WORK_STAGE] = STAGE_EXECUTABLE_COMPLETED
    """)
    check(engine.body[-2], """
        _numba_units_work_bump(work, WORK_RETURNED)
        work[WORK_STAGE] = STAGE_RETURNED
    """)
    assert isinstance(engine.body[-3], ast.Assign) and isinstance(engine.body[-3].value, ast.Tuple)
    assert len(engine.body[-3].value.elts) == 12
    assert ast.unparse(engine.body[-3].targets[0]) == "_economic_result"
    assert ast.unparse(engine.body[-1]) == "return _economic_result"
    guards = [node for node in ast.walk(engine) if is_probe(node)]
    assert len(guards) == 18 and {id(node) for node in guards} == audited
    # Only outer calendar exits complete executable steps, never symbol no-ops/rejects.
    outer_exits = [node for node in loop.body if isinstance(node, ast.If)
                   and node.body and isinstance(node.body[-1], ast.Continue)]
    assert len(outer_exits) == 4
    assert all(is_probe(node.body[-2]) for node in outer_exits)
    bumps = Counter(node.args[1].id for node in ast.walk(engine)
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "_numba_units_work_bump")
    assert bumps == Counter({
        "WORK_ENTERED": 1, "WORK_STARTED": 1, "WORK_OPENING_ENTERED": 1,
        "WORK_OPENING_COMPLETED": 1, "WORK_EXECUTABLE_ENTERED": 1,
        "WORK_EXECUTABLE_COMPLETED": 5, "WORK_LIQUIDATION_COMPLETED": 3,
        "WORK_TAIL_ENTERED": 1, "WORK_TAIL_COMPLETED": 1,
        "WORK_UNRESOLVED_TARGET_REJECTS": 1, "WORK_RETURNED": 1,
    })


def assert_inlined_scalar_probe(helper):
    assert len(helper.decorator_list) == 1
    assert dump(helper.decorator_list[0]) == dump(ast.parse('njit(cache=True, inline="always")', mode="eval").body)
    body = ast.Module(body=helper.body, type_ignores=[])
    for node in ast.walk(body):
        assert not isinstance(node, (ast.Raise, ast.Return, ast.For, ast.While, ast.Try, ast.With))
        if isinstance(node, ast.Call):
            assert ast.unparse(node.func) in {"np.uint64", "np.isfinite", "abs", "_numba_units_work_bump"}
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            assert ast.unparse(node.value) == "work"


def test_only_inlined_scalar_probes_no_new_executor_callback_or_allocation():
    tree = source_tree()
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    assert tuple(node.name for node in functions) == (*HELPERS, "_engine_units_v2")
    for helper in functions[:-1]:
        assert_inlined_scalar_probe(helper)
    assert not any(isinstance(node, (ast.Global, ast.Nonlocal)) for node in ast.walk(tree))
    assignments = {node.targets[0].id: node.value.value for node in tree.body
                   if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    assert assignments == {
        "REJECT_NONE": 0, "REJECT_INSUFFICIENT_MARGIN": 1, "REJECT_INVALID_TARGET": 2,
        "REJECT_NON_TRADABLE": 3, "REJECT_MIN_QTY": 7, "REJECT_MIN_NOTIONAL": 8,
        "LIQ_NONE": 0, "LIQ_INTRABAR": 1, "LIQ_AFTER_FUNDING": 2, "LIQ_AFTER_REBALANCE": 3,
    }


@pytest.mark.parametrize("call", ["njit()", "np.zeros(1)", "external_callback()"])
def test_scalar_body_guard_still_rejects_compilation_allocation_and_callbacks(call):
    helper = deepcopy(next(node for node in source_tree().body if isinstance(node, ast.FunctionDef)))
    helper.body.append(ast.parse(call).body[0])
    with pytest.raises(AssertionError):
        assert_inlined_scalar_probe(helper)


def test_cursor_unsigned_addition_is_bounded_by_original_numpy_allocations():
    c = work_contract
    limit = int(np.iinfo(np.intp).max)
    assert 1 < limit < c.UINT64_MAX
    with np.errstate(over="raise", invalid="raise"):
        for i in (1, limit - 1):
            assert int(np.uint64(i) + np.uint64(1)) == i + 1 <= limit
    engine = kernel_node()
    loop = next(node for node in engine.body if isinstance(node, ast.For))
    assert ast.unparse(loop.iter) == "range(1, n_bars)"
    allocation = index_of(engine.body, "equity_curve = np.zeros(n_bars, dtype=np.float64)")
    assert allocation < engine.body.index(loop)
    cursors = [node for node in ast.walk(engine) if isinstance(node, ast.Assign)
               and any(isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
                       and target.value.id == "work" and isinstance(target.slice, ast.Name)
                       and target.slice.id in {"WORK_LAST_ENTERED_BAR_PLUS_ONE", "WORK_LAST_COMPLETED_BAR_PLUS_ONE"}
                       for target in node.targets)]
    assert len(cursors) == 6
    expected = ast.parse("np.uint64(i) + np.uint64(1)", mode="eval").body
    assert all(dump(node.value) == dump(expected) for node in cursors)


# Literal pre-instrumentation source at 0969ffeba78f2f0e905ceaf658c8ad75c46e0dc0.
# This string is parsed, never compiled or executed, including without JIT.
ORIGINAL_KERNEL = """
@njit(cache=True)
def _engine_units_v2(
    n_bars: int,
    n_syms: int,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    target_units: np.ndarray,
    funding_rates: np.ndarray,
    is_funding_bar: np.ndarray,
    init_capital: float,
    leverages: np.ndarray,
    maint_ratio: float,
    fee_rates: np.ndarray,
    contract_sizes: np.ndarray,
    slippage: float,
    use_funding: bool,
    min_qtys=None,
    min_notionals=None,
    tradable=None,
    attribution=None,
):
    equity_curve = np.zeros(n_bars, dtype=np.float64)
    pos_out = np.zeros((n_bars, n_syms), dtype=np.float64)
    fee_arr = np.zeros(n_bars, dtype=np.float64)
    turnover_arr = np.zeros(n_bars, dtype=np.float64)
    funding_arr = np.zeros(n_bars, dtype=np.float64)
    init_margin = np.zeros(n_bars, dtype=np.float64)
    maint_margin = np.zeros(n_bars, dtype=np.float64)
    rejected = np.zeros(n_bars, dtype=np.int64)
    reject_code = np.zeros(n_bars, dtype=np.int64)

    current_pos = np.zeros(n_syms, dtype=np.float64)
    equity = init_capital
    liq_flag = False
    liq_idx = -1
    liq_reason = LIQ_NONE

    equity_curve[0] = equity

    for i in range(1, n_bars):
        if liq_flag:
            equity_curve[i] = 0.0
            for s in range(n_syms):
                pos_out[i, s] = 0.0
            continue

        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                equity += p * (closes[i, s] - closes[i - 1, s]) * contract_sizes[s]

        worst_equity = equity
        worst_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p == 0.0:
                continue
            worst_p = lows[i, s] if p > 0.0 else highs[i, s]
            worst_equity += p * (worst_p - closes[i, s]) * contract_sizes[s]
            worst_mm += abs(p) * worst_p * contract_sizes[s] * maint_ratio

        if worst_mm > 0.0 and worst_equity <= worst_mm:
            liq_flag = True
            liq_idx = i
            liq_reason = LIQ_INTRABAR
            if attribution is not None:
                _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes,
                                                np.zeros(n_syms), attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
            equity_curve[i] = 0.0
            continue

        if is_funding_bar[i] and use_funding:
            for s in range(n_syms):
                p = current_pos[s]
                if p != 0.0:
                    cost = p * closes[i, s] * contract_sizes[s] * funding_rates[i, s]
                    equity -= cost
                    funding_arr[i] += cost
                    if attribution is not None:
                        attribution[i, s, 2] += cost

        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                close_mm += abs(p) * closes[i, s] * contract_sizes[s] * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            liq_flag = True
            liq_idx = i
            liq_reason = LIQ_AFTER_FUNDING
            if attribution is not None:
                _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes,
                                                np.zeros(n_syms), attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
            equity_curve[i] = 0.0
            continue

        cur_im = 0.0
        for s in range(n_syms):
            cur_im += abs(current_pos[s]) * closes[i, s] * contract_sizes[s] / leverages[s]

        avail = equity - cur_im
        if avail < 0.0:
            avail = 0.0

        for s in range(n_syms):
            target = target_units[i, s]
            delta = target - current_pos[s]
            if abs(delta) < 1e-12:
                continue

            c = closes[i, s]
            if not np.isfinite(target) or not np.isfinite(c) or c <= 0.0:
                rejected[i] += 1
                reject_code[i] = REJECT_INVALID_TARGET
                continue
            if tradable is not None and not tradable[i, s]:
                rejected[i] += 1
                reject_code[i] = REJECT_NON_TRADABLE
                continue

            cs = contract_sizes[s]
            reduction = current_pos[s] * target >= 0.0 and abs(target) <= abs(current_pos[s])
            if not reduction:
                if min_qtys is not None and abs(delta) + 1e-12 < min_qtys[s]:
                    rejected[i] += 1
                    reject_code[i] = REJECT_MIN_QTY
                    continue
                if min_notionals is not None and abs(delta) * c * cs + 1e-12 < min_notionals[s]:
                    rejected[i] += 1
                    reject_code[i] = REJECT_MIN_NOTIONAL
                    continue

            exec_p = c * (1.0 + slippage if delta > 0.0 else 1.0 - slippage)
            trade_notional = abs(delta) * exec_p * cs
            fee_cost = trade_notional * fee_rates[s]
            slip_cost = abs(delta) * abs(exec_p - c) * cs

            old_im = abs(current_pos[s]) * c * cs / leverages[s]
            new_im = abs(target) * exec_p * cs / leverages[s]
            margin_delta = new_im - old_im
            required = fee_cost + slip_cost
            if margin_delta > 0.0:
                required += margin_delta

            if (not reduction and required > avail) or fee_cost + slip_cost > equity + 1e-12:
                rejected[i] += 1
                reject_code[i] = REJECT_INSUFFICIENT_MARGIN
                continue

            equity -= fee_cost + slip_cost
            current_pos[s] = target
            fee_arr[i] += fee_cost
            if attribution is not None:
                attribution[i, s, 0] += fee_cost
                attribution[i, s, 1] += slip_cost
            turnover_arr[i] += trade_notional
            if reduction:
                cur_im = 0.0
                for k in range(n_syms):
                    cur_im += abs(current_pos[k]) * closes[i, k] * contract_sizes[k] / leverages[k]
                avail = max(0.0, equity - cur_im)
            else:
                avail -= fee_cost + slip_cost + margin_delta
                if avail < 0.0:
                    avail = 0.0

        close_im = 0.0
        close_mm = 0.0
        for s in range(n_syms):
            p = current_pos[s]
            if p != 0.0:
                notional = abs(p) * closes[i, s] * contract_sizes[s]
                close_im += notional / leverages[s]
                close_mm += notional * maint_ratio

        if close_mm > 0.0 and equity <= close_mm:
            liq_flag = True
            liq_idx = i
            liq_reason = LIQ_AFTER_REBALANCE
            if attribution is not None:
                _allocate_portfolio_liquidation(equity, current_pos, closes[i], contract_sizes,
                                                np.zeros(n_syms), attribution, i)
            equity = 0.0
            for s in range(n_syms):
                current_pos[s] = 0.0
                pos_out[i, s] = 0.0
            equity_curve[i] = 0.0
            init_margin[i] = 0.0
            maint_margin[i] = 0.0
            continue

        for s in range(n_syms):
            pos_out[i, s] = current_pos[s]

        init_margin[i] = close_im
        maint_margin[i] = close_mm
        equity_curve[i] = equity

    return (
        equity_curve,
        pos_out,
        fee_arr,
        turnover_arr,
        funding_arr,
        init_margin,
        maint_margin,
        rejected,
        reject_code,
        liq_flag,
        liq_idx,
        liq_reason,
    )
"""
