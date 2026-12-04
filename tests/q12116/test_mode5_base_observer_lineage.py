"""Pinned base caller with recording doubles, not financial qualification."""
import ast
import builtins
from copy import deepcopy
from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
from types import MethodType, SimpleNamespace as NS

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[2]
BASE_SOURCE = "src/quantbt/mode5/runtime.py"
BASE_SHA256 = "32ce8dd0165edf23379738747cbb044c7054fe0c5eb51ddf8a0c86ef9cad344b"
LINEAGE_SOURCE = "src/quantbt/optimization/wfo_work_lineage.py"
LINEAGE_SHA256 = "7b3c4bbd4a8034f06debff5d7d727b84db024818f07c63df3e14f44020aaf136"
GENERATIONS = ((103, 101), (211,), (307, 303, 305))
STAGES = (("mode5.search", 7), ("mode5.local_probe", 7), ("mode5.selected_audit", -1))


def definition(source, pin, name, *, class_name=None):
    path = ROOT / source
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == pin, "review changed source before repinning"
    tree = ast.parse(raw, filename=str(path))
    body = tree.body
    if class_name is not None:
        body = next(node for node in body
            if isinstance(node, ast.ClassDef) and node.name == class_name).body
    matches = [node for node in body if isinstance(node, ast.FunctionDef) and node.name == name]
    assert len(matches) == 1
    return path, matches[0]


def compile_definition(path, node, namespace):
    namespace.setdefault("__name__", "_mode5_base_observer_source_only")
    code = compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
        str(path), "exec")
    exec(code, namespace)
    return namespace[node.name]


def mutate_observer(node, mutation):
    node = deepcopy(node)
    loop = next(child for child in node.body if isinstance(child, ast.For))
    append = next(child for child in loop.body
        if isinstance(child, ast.Expr) and isinstance(child.value, ast.Call)
        and isinstance(child.value.func, ast.Attribute)
        and isinstance(child.value.func.value, ast.Name)
        and child.value.func.value.id == "work_generations")
    if mutation == "generation_before_strategy":
        loop.body.remove(append)
        loop.body.insert(0, append)
        return node
    score = next(child for child in ast.walk(node)
        if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute)
        and child.func.attr == "_score_strategy_outputs_with_scope")
    replacements = {
        "reverse_generations": ("work_generations", "tuple(reversed(work_generations))"),
        "reverse_each_generation": ("work_generations", "tuple(tuple(reversed(ids)) for ids in work_generations)"),
        "last_generation_for_all": ("work_generations", "(work_generations[-1],) * len(tasks)"),
        "selected_replay_role": ("work_roles", '("selected_replay",) * len(tasks)'),
        "nonadaptive_scope": ("adaptive_optimizer", "False"),
        "wrong_study": ("study_id", "1"),
        "wrong_stage": ("stage", '"mode5.search"'),
        "lost_audit_trial": ("trial_id", "0"),
    }
    if mutation == "missing_generations":
        score.keywords = [keyword for keyword in score.keywords if keyword.arg != "work_generations"]
    else:
        name, expression = replacements[mutation]
        keyword = next(keyword for keyword in score.keywords if keyword.arg == name)
        keyword.value = ast.parse(expression, mode="eval").body
    return node


@dataclass(frozen=True)
class Fold:
    train_index: object
    test_index: object
    train_start: object
    train_end: object
    test_start: object
    test_end: object
    cutoff_timestamp: object
    account_policy: str
    fold_id: int
    marker: object


class BoundaryFailure(RuntimeError):
    pass


class ObserverHarness:
    def __init__(self, *, owner_mode="active", mutation=None, fail_at=None,
                 bypass_generation_owner=False, retain_ri_reset_clock=False):
        self.events, self.imports = [], []
        self.preparations, self.outputs, self.slices, self.scores = [], [], [], []
        self.owner_mode, self.fail_at = owner_mode, fail_at
        self.failure = BoundaryFailure("recording boundary failure; no financial execution")
        self.index = pd.date_range("2023-01-01", periods=12, freq="h", tz="UTC")
        # Configured order differs from chronological order; boundaries are inclusive.
        self.expected_indices = tuple(self.index.take(positions)
            for positions in ((7, 8, 9), (0, 1, 2), (4, 5)))
        self.windows = tuple(NS(start_ns=int(index[0].value), end_ns=int(index[-1].value))
            for index in self.expected_indices)
        self.data, self.params = object(), {"period": 13}
        self.original_fold = Fold(self.index, self.index, self.index[0], self.index[-1],
            self.index[0], self.index[-1], self.index[-1], "carry_position", 37, object())
        self.folds = (self.original_fold, object())
        capture = object()
        self.state = NS(capture=None if owner_mode == "no_capture" else capture,
            owner=None if owner_mode == "no_owner" else object())
        self.reference_capture = object() if owner_mode == "foreign_capture" else capture
        self.engine = NS(_prepared_data_through=self.prepare, _call_strategy=self.strategy,
            _score_strategy_outputs_with_scope=self.score, _work_generation_ids=(997,))
        self.bind_reference()
        path, node = definition(LINEAGE_SOURCE, LINEAGE_SHA256, "generation_ids")
        if bypass_generation_owner:
            node = deepcopy(node)
            node.body = [ast.Return(value=ast.parse("engine._work_generation_ids", mode="eval").body)]
        self.read_generation = compile_definition(path, node, dict(
            current_capture=lambda: self.state.capture, owner=lambda: self.state.owner))
        path, node = definition(BASE_SOURCE, BASE_SHA256, "_observe_point",
            class_name="PublicMode5Runtime")
        if mutation is not None:
            node = mutate_observer(node, mutation)
        namespace = dict(replace=replace, perf_counter=iter((10., 12.5)).__next__,
            __package__="quantbt.mode5",
            __builtins__={**vars(builtins), "__import__": self.source_import})
        metadata = {"ri_reset_clock": {"search": {}, "selected_replay": None}} if retain_ri_reset_clock else {}
        self.runtime = NS(engine=self.engine,
            calibration=NS(windows=self.windows, retain_ri_reset_clock=retain_ri_reset_clock),
            data=self.data, index=self.index, evaluation_seconds=7.25, metadata=metadata)
        self.invoke = MethodType(compile_definition(path, node, namespace), self.runtime)
        self.observations = tuple(object() for _ in self.windows)
        self.clocks = tuple(object() for _ in self.windows)

    def bind_reference(self):
        if self.owner_mode != "no_reference":
            self.engine._work_generation_capture = lambda: self.reference_capture

    def source_import(self, name, globals=None, locals=None, fromlist=(), level=0):
        request = (name, tuple(fromlist), level)
        self.imports.append(request)
        if request == ("walkforward", ("_slice_output_to_test",), 2):
            return NS(_slice_output_to_test=self.slice_output)
        if request == ("optimization.wfo_work_lineage", ("generation_ids",), 2):
            return NS(generation_ids=self.generation_ids)
        raise AssertionError("unexpected production import in source-only caller: " + repr(request))

    def prepare(self, data, end, *, strategy_copy):
        ordinal = len(self.preparations)
        self.events.append(("prepare", ordinal))
        if self.fail_at == "prepare" and ordinal == 1:
            raise self.failure
        prefix = NS(data=data, end=end, strategy_copy=strategy_copy, ordinal=ordinal)
        self.preparations.append(prefix)
        return prefix

    def strategy(self, prefix, params, fold):
        ordinal = prefix.ordinal
        self.events.append(("strategy", ordinal))
        if self.fail_at == "strategy" and ordinal == 1:
            raise self.failure
        self.engine._work_generation_ids = GENERATIONS[ordinal]
        self.bind_reference()
        output = NS(prefix=prefix, params=params, fold=fold, ordinal=ordinal)
        self.outputs.append(output)
        return output

    def slice_output(self, output, index):
        self.events.append(("slice", output.ordinal))
        if self.fail_at == "slice" and output.ordinal == 1:
            raise self.failure
        sliced = NS(output=output, index=index)
        self.slices.append(sliced)
        return sliced

    def generation_ids(self, engine):
        assert engine is self.engine
        result = self.read_generation(engine)
        self.events.append(("generation", result))
        return result

    def score(self, data, tasks, **scope):
        self.events.append(("score",))
        self.scores.append((data, tuple(tasks), scope))
        if self.fail_at == "score":
            raise self.failure
        return [
            dict(mode5_observation=observation, mode5_ri_reset_clock=clock)
            for observation, clock in zip(self.observations, self.clocks, strict=True)
        ]


def assert_forwarding(harness, result, stage, trial_id):
    expected_generations = GENERATIONS if harness.owner_mode == "active" else ((),) * 3
    expected_events = []
    for ordinal, generations in enumerate(expected_generations):
        expected_events.extend((("prepare", ordinal), ("strategy", ordinal),
            ("slice", ordinal), ("generation", generations)))
    assert harness.events == [*expected_events, ("score",)]
    assert harness.imports == [("walkforward", ("_slice_output_to_test",), 2),
        ("optimization.wfo_work_lineage", ("generation_ids",), 2)]
    assert len(harness.scores) == 1
    data, tasks, scope = harness.scores[0]
    assert data is harness.data
    assert scope == dict(trial_id=trial_id, params=harness.params, stage=stage,
        adaptive_optimizer=True, study_id=0, work_roles=("candidate_is",) * 3,
        work_generations=expected_generations)
    assert scope["params"] is harness.params
    assert "selected_replay" not in scope["work_roles"]
    assert len(tasks) == len(harness.windows) == 3
    for ordinal, (task, expected_index) in enumerate(zip(tasks, harness.expected_indices, strict=True)):
        sliced, index, fold, params, context = task
        assert sliced is harness.slices[ordinal]
        assert sliced.output is harness.outputs[ordinal] and sliced.index is index
        assert index.equals(expected_index)
        prefix = harness.preparations[ordinal]
        assert prefix.data is harness.data and prefix.end == expected_index[-1]
        assert prefix.strategy_copy is False
        assert sliced.output.prefix is prefix and sliced.output.params is harness.params
        assert sliced.output.fold is fold and params is harness.params and context == stage
        assert fold is not harness.original_fold
        assert fold.train_index is index and fold.test_index is index
        assert fold.train_start == fold.test_start == expected_index[0]
        assert fold.train_end == fold.test_end == fold.cutoff_timestamp == expected_index[-1]
        assert fold.account_policy == "reset_flat"
        assert fold.fold_id == 37 and fold.marker is harness.original_fold.marker
    assert harness.original_fold.train_index is harness.index
    assert harness.original_fold.test_index is harness.index
    assert harness.original_fold.account_policy == "carry_position"
    assert isinstance(result, tuple) and len(result) == 3
    assert all(actual is expected for actual, expected in zip(result, harness.observations, strict=True))
    assert harness.runtime.evaluation_seconds == 9.75


@pytest.mark.parametrize("stage,trial_id", STAGES)
@pytest.mark.parametrize("owner_mode", ["active", "no_owner"])
@pytest.mark.parametrize("retain_ri_reset_clock", [False, True])
def test_pinned_base_caller_forwards_window_lineage_and_declared_scope(
        stage, trial_id, owner_mode, retain_ri_reset_clock):
    harness = ObserverHarness(owner_mode=owner_mode, retain_ri_reset_clock=retain_ri_reset_clock)
    result = harness.invoke(harness.params, harness.folds, trial_id, stage=stage)
    assert_forwarding(harness, result, stage, trial_id)
    if not retain_ri_reset_clock:
        assert harness.runtime.metadata == {}
        return
    assert harness.runtime.metadata["ri_reset_clock"] == {
        "search": {str(trial_id): list(harness.clocks)} if stage == "mode5.search" else {},
        "selected_replay": list(harness.clocks) if stage == "mode5.selected_audit" else None,
    }


@pytest.mark.parametrize("owner_mode", ["no_capture", "no_reference", "foreign_capture"])
def test_unbound_or_foreign_capture_never_forwards_stale_generations(owner_mode):
    harness = ObserverHarness(owner_mode=owner_mode)
    result = harness.invoke(harness.params, harness.folds, -1, stage="mode5.selected_audit")
    assert_forwarding(harness, result, "mode5.selected_audit", -1)


@pytest.mark.parametrize("mutation", ["generation_before_strategy", "reverse_generations",
    "reverse_each_generation", "last_generation_for_all", "missing_generations",
    "selected_replay_role", "nonadaptive_scope", "wrong_study", "wrong_stage", "lost_audit_trial"])
def test_forwarding_oracle_rejects_local_ast_mutations(mutation):
    harness = ObserverHarness(mutation=mutation)
    result = harness.invoke(harness.params, harness.folds, -1, stage="mode5.selected_audit")
    with pytest.raises(AssertionError):
        assert_forwarding(harness, result, "mode5.selected_audit", -1)


@pytest.mark.parametrize("owner_mode", ["no_capture", "no_owner", "no_reference", "foreign_capture"])
def test_empty_generation_oracle_rejects_local_owner_bypass(owner_mode):
    harness = ObserverHarness(owner_mode=owner_mode, bypass_generation_owner=True)
    result = harness.invoke(harness.params, harness.folds, 7, stage="mode5.search")
    with pytest.raises(AssertionError):
        assert_forwarding(harness, result, "mode5.search", 7)


@pytest.mark.parametrize("fail_at", ["prepare", "strategy", "slice", "score"])
def test_boundary_failure_propagates_without_retry_or_later_dispatch(fail_at):
    harness = ObserverHarness(fail_at=fail_at)
    with pytest.raises(BoundaryFailure) as caught:
        harness.invoke(harness.params, harness.folds, 7, stage="mode5.search")
    assert caught.value is harness.failure
    assert harness.runtime.evaluation_seconds == 7.25
    if fail_at == "score":
        assert len(harness.scores) == 1
        assert len(harness.preparations) == len(harness.outputs) == len(harness.slices) == 3
        assert harness.events[-1] == ("score",)
    else:
        assert harness.scores == []
        assert harness.events[:4] == [("prepare", 0), ("strategy", 0),
            ("slice", 0), ("generation", GENERATIONS[0])]
        tail = [("prepare", 1), ("strategy", 1), ("slice", 1)]
        assert harness.events[4:] == tail[:tail.index((fail_at, 1)) + 1]
