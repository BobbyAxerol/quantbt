"""Cold execution-runner capture protocol; no extension or account execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

from quantbt.optimization.legacy_native_bridge import prepare_native_work
from quantbt.optimization.legacy_native_work import ExpectedWorkRow, ROUTE_UNITS
from quantbt.optimization.legacy_work_capture import direct_identity, legacy_invocation
from quantbt.optimization.work_capture import capture_actual_work

REVISION, PY_FINGERPRINT, FINGERPRINT = "a" * 64, "b" * 64, "c" * 64
ROUTE = "GENERIC_EXECUTION"
UNIT = ROUTE_UNITS[ROUTE]
_MISSING = object()
_OWNERS = (
    ("NativeTargetExecutionRequestCore", "DIRECT_TARGET"),
    ("NativeSharedPortfolioTargetRequestCore", "SHARED_PORTFOLIO_TARGET"),
    ("NativeExecutionRequestCore", ROUTE),
    ("NativeIntrabarRequestCore", "INTRABAR"),
)


def packet(fingerprint):
    return dict(schema="quantbt.execution.actual_work_capture.v1",
        probe_schema="quantbt.execution.actual_work.v1", call_id=17,
        call_status="COMPLETE", capture_status="COMPLETE", capture_complete=True,
        invalid_reason=None, expected_rows=1, received_rows=1, rows=[dict(
            input_ordinal=0, output_ordinal=0, request_fingerprint=fingerprint, route=ROUTE,
            runtime_id=None, runtime_generation=None, candidate_id=None, fold_id=None,
            scenario_id=None, received=True, outcome="NATIVE_SUCCESS", native_status="COMPLETE",
            native_capture_complete=True, progress_valid=True, scoring_unit=UNIT,
            capture_status="COMPLETE", capture_complete=True, unavailable_reason=None,
            account_starts=1, entered_scoring_bars=3, scored_bars=3,
            opening_baseline_observations=1, commands=5, fills=2,
            last_entered_bar=2, last_completed_bar=2)])


@pytest.fixture
def native(monkeypatch):
    module = ModuleType("_quantbt_native")
    module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = 1
    module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION = 1
    module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = tuple(ROUTE_UNITS.items())
    capsules, calls = [], []
    output = NS(fill_count=2, command_count=5)

    class Batch:
        def __init__(self, value): self.value = value
        def as_dict(self): return deepcopy(self.value)

    class Capsule:
        def __init__(self, *, max_rows):
            self.max_rows, self.value = max_rows, None
            capsules.append(self)
        def snapshot(self): return Batch(self.value)

    def execute(owner, method, capsule):
        calls.append((method, owner, capsule))
        if capsule is not None:
            assert type(capsule) is Capsule
            capsule.value = packet(owner.fingerprint)
        return output

    class Generic:
        fingerprint = FINGERPRINT
        def execute(self, *, work_capture=None):
            return execute(self, "execute", work_capture)
        def execute_typed(self, *, work_capture=None):
            return execute(self, "execute_typed", work_capture)

    class Runner:
        def __init__(self, fingerprint=FINGERPRINT): self._fingerprint = fingerprint
        @property
        def fingerprint(self): return self._fingerprint
        def execute(self, *, work_capture=None):
            return execute(self, "execute", work_capture)
        def execute_typed(self, *, work_capture=None):
            return execute(self, "execute_typed", work_capture)

    module.NativeActualWorkCaptureCore = Capsule
    module.NativeActualWorkBatchCore = Batch
    module.NativeExecutionRunnerCore = Runner
    module.NativeExecutionRequestCore = Generic
    for name, _ in _OWNERS:
        if name != "NativeExecutionRequestCore":
            setattr(module, name, type(name, (), {"fingerprint": FINGERPRINT}))
    module.NativePreparedEvaluationRuntimeCore = type("Runtime", (), {"runtime_id": 13, "generation": 7})
    module.NativePreparedEvaluationBindingCore = type("Binding", (), {
        "runtime_id": 13, "runtime_generation": 7, "candidate_id": 1,
        "fold_id": 2, "scenario_id": 3, "request_fingerprint": FINGERPRINT,
    })
    module.NativePackageScenarioBatchCore = type("Scenario", (), {
        "scenario_count": 1, "request_fingerprints": (FINGERPRINT,),
    })
    monkeypatch.setitem(sys.modules, "_quantbt_native", module)
    return NS(module=module, runner=Runner(), request=Generic(), capsules=capsules,
        calls=calls, output=output)


@pytest.mark.parametrize("method", ["execute", "execute_typed"])
@pytest.mark.parametrize("units", [((ROUTE, UNIT),), tuple(ROUTE_UNITS.items())])
def test_runner_marker_and_units_bind_immutable_fingerprint_rows(native, method, units):
    native.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = units
    plan = prepare_native_work(native.runner)
    assert plan.expected == (ExpectedWorkRow(0, FINGERPRINT, ROUTE),)
    assert type(plan.capsule) is native.module.NativeActualWorkCaptureCore
    assert plan.capsule is native.capsules[0] and plan.capsule.max_rows == 1
    assert plan.batch_type is native.module.NativeActualWorkBatchCore
    assert native.calls == []
    assert getattr(native.runner, method)(work_capture=plan.capsule) is native.output
    assert native.calls == [(method, native.runner, plan.capsule)]
    batch = plan.read()
    row = batch.rows[0]
    assert batch.capture_complete and batch.call_status == "COMPLETE"
    assert row.request_fingerprint == FINGERPRINT and row.route == ROUTE and row.scoring_unit == UNIT
    assert (row.runtime_id, row.runtime_generation, row.candidate_id, row.fold_id, row.scenario_id) == (None,) * 5
    assert (row.account_starts, row.commands, row.fills, row.scored_bars) == (1, 5, 2, 3)
    with pytest.raises(AttributeError): native.runner.fingerprint = "d" * 64
    with pytest.raises(FrozenInstanceError): plan.expected[0].request_fingerprint = "d" * 64
    plan.capsule.value["rows"][0]["fills"] = 999
    assert row.fills == 2


@pytest.mark.parametrize("dictionary", [False, True])
def test_capture_preserves_runner_capsule_output_and_python_native_identities(native, dictionary):
    with capture_actual_work(run_id="cold-runner", producer_revision=REVISION, legacy=True, lineage=True) as capture:
        with legacy_invocation(lambda: direct_identity(NS(signature=PY_FINGERPRINT))) as work:
            assert work.call_native(native.runner, dictionary=dictionary) is native.output
            work.owner_counts(native.output.fill_count, native.output.command_count)
    record = capture.legacy_snapshot().records[0]
    method = "execute" if dictionary else "execute_typed"
    assert native.calls == [(method, native.runner, native.capsules[0])]
    assert record.request.request_signatures == (PY_FINGERPRINT,)
    assert record.native_work.rows[0].request_fingerprint == FINGERPRINT
    assert record.native_work.rows[0].route == ROUTE
    assert record.execution_crossings == 1 and record.closed
    assert record.native_work_status == "COMPLETE" and record.native_work.capture_complete


@pytest.mark.parametrize("allow", [False, True])
def test_missing_runner_marker_requires_explicit_unavailable_policy(native, allow):
    del native.module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION
    if allow:
        assert prepare_native_work(native.runner, allow_unavailable_route=True) is None
    else:
        with pytest.raises(TypeError, match="extended route handshake"):
            prepare_native_work(native.runner)
    assert native.capsules == native.calls == []


def test_old_runner_dictionary_capture_is_explicitly_unavailable(native):
    del native.module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION
    with capture_actual_work(run_id="old-runner", producer_revision=REVISION, legacy=True, lineage=True) as capture:
        with legacy_invocation(lambda: direct_identity(NS(signature=PY_FINGERPRINT))) as work:
            assert work.call_native(native.runner, dictionary=True) is native.output
    record = capture.legacy_snapshot().records[0]
    assert native.capsules == [] and native.calls == [("execute", native.runner, None)]
    assert record.native_work is None and record.native_work_status == "UNAVAILABLE"
    assert record.native_work_unavailable_reason == "NATIVE_CAPABILITY_UNAVAILABLE"
    assert record.execution_crossings == 1 and record.closed


@pytest.mark.parametrize("allow", [False, True])
@pytest.mark.parametrize("marker", [True, False, 0, -1, 2, "1", 1.0, None, type("Version", (int,), {})(1)])
def test_malformed_advertised_runner_marker_rejects_before_capsule(native, allow, marker):
    native.module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION = marker
    with pytest.raises(ValueError, match="execution runner actual-work schema version"):
        prepare_native_work(native.runner, allow_unavailable_route=allow)
    assert native.capsules == native.calls == []


@pytest.mark.parametrize("allow", [False, True])
@pytest.mark.parametrize("units", [
    _MISSING, None, True, (), [(ROUTE, UNIT)], (("INTRABAR", ROUTE_UNITS["INTRABAR"]),),
    ((ROUTE, ROUTE_UNITS["DIRECT_TARGET"]),), ((ROUTE, UNIT),) * 2,
    ((ROUTE, UNIT), ("UNKNOWN", UNIT)), ((ROUTE, UNIT), ("INTRABAR", UNIT)),
    ((ROUTE,),), ((ROUTE, UNIT, "extra"),), ([ROUTE, UNIT],), (ROUTE,),
    ((False, UNIT),), ((ROUTE, False),),
    type("Units", (tuple,), {})(((ROUTE, UNIT),)),
    (type("UnitRow", (tuple,), {})((ROUTE, UNIT)),),
    ((type("RouteName", (str,), {})(ROUTE), UNIT),),
    ((ROUTE, type("UnitName", (str,), {})(UNIT)),),
])
def test_runner_marker_requires_strict_complete_compatible_route_units(native, allow, units):
    if units is _MISSING:
        del native.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1
    else:
        native.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = units
    with pytest.raises(ValueError, match="route/unit handshake"):
        prepare_native_work(native.runner, allow_unavailable_route=allow)
    assert native.capsules == native.calls == []


@pytest.mark.parametrize("allow", [False, True])
@pytest.mark.parametrize("kind", ["subclass", "same-name", "namespace", "class-spoof"])
def test_runner_requires_exact_exported_owner_not_subclass_or_spoof(native, allow, kind):
    runner_type = native.module.NativeExecutionRunnerCore
    if kind == "subclass":
        receiver = type("DerivedRunner", (runner_type,), {})()
    elif kind == "same-name":
        receiver = type("NativeExecutionRunnerCore", (), {"fingerprint": FINGERPRINT})()
    elif kind == "namespace":
        receiver = NS(fingerprint=FINGERPRINT)
    else:
        receiver = type("Spoof", (), {"fingerprint": FINGERPRINT,
            "__class__": property(lambda self: runner_type)})()
        assert receiver.__class__ is runner_type
    with pytest.raises(TypeError, match="request owner type mismatch"):
        prepare_native_work(receiver, allow_unavailable_route=allow)
    assert native.capsules == native.calls == []


@pytest.mark.parametrize("fingerprint", [None, True, 1, b"c" * 64, "", "c" * 63, "C" * 64, "g" * 64,
    type("Fingerprint", (str,), {})(FINGERPRINT)])
def test_runner_fingerprint_must_be_exact_canonical_sha256_before_capsule(native, fingerprint):
    receiver = native.module.NativeExecutionRunnerCore(fingerprint)
    with pytest.raises(ValueError, match="request_fingerprint"):
        prepare_native_work(receiver)
    assert native.capsules == native.calls == []


def test_runner_missing_fingerprint_fails_before_capsule(native, monkeypatch):
    monkeypatch.delattr(native.module.NativeExecutionRunnerCore, "fingerprint")
    with pytest.raises(AttributeError, match="fingerprint"):
        prepare_native_work(native.runner)
    assert native.capsules == native.calls == []


@pytest.mark.parametrize("marker", [_MISSING, True, 2, "1"])
@pytest.mark.parametrize("name,route", _OWNERS)
def test_existing_request_owners_do_not_depend_on_runner_capability(native, marker, name, route):
    if marker is _MISSING:
        del native.module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION
        del native.module.NativeExecutionRunnerCore
    else:
        native.module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION = marker
    receiver = getattr(native.module, name)()
    plan = prepare_native_work(receiver)
    assert plan.expected == (ExpectedWorkRow(0, FINGERPRINT, route),)
    assert plan.capsule is native.capsules[0] and native.calls == []


@pytest.mark.parametrize("name,route", _OWNERS)
def test_existing_route_missing_units_policy_is_unchanged(native, name, route):
    del native.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1
    receiver = getattr(native.module, name)()
    if route in ("DIRECT_TARGET", "SHARED_PORTFOLIO_TARGET"):
        assert prepare_native_work(receiver).expected == (ExpectedWorkRow(0, FINGERPRINT, route),)
    else:
        assert prepare_native_work(receiver, allow_unavailable_route=True) is None
        with pytest.raises(TypeError, match="extended route handshake"):
            prepare_native_work(receiver)
        assert native.capsules == []
    assert native.calls == []


def test_existing_prepared_and_scenario_owners_ignore_runner_marker(native):
    native.module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION = True
    binding = native.module.NativePreparedEvaluationBindingCore()
    entry = NS(native_binding=binding, request=NS(core=native.request),
        candidate_id=1, fold_id=2, scenario_id=3)
    prepared = prepare_native_work(native.module.NativePreparedEvaluationRuntimeCore(), entries=(entry,))
    assert prepared.expected == (ExpectedWorkRow(0, FINGERPRINT, ROUTE, 13, 7, 1, 2, 3),)
    native.module.PACKAGE_SCENARIO_ACTUAL_WORK_SCHEMA_VERSION = 1
    scenario = prepare_native_work(native.module.NativePackageScenarioBatchCore())
    assert scenario.expected == (ExpectedWorkRow(0, FINGERPRINT, ROUTE, scenario_id=0),)
    assert prepared.capsule is not scenario.capsule and native.calls == []


def test_direct_request_and_runner_share_fingerprint_not_capsule_or_owner_identity(native):
    direct = prepare_native_work(native.request)
    runner = prepare_native_work(native.runner)
    repeated = prepare_native_work(native.runner)
    assert direct.expected == runner.expected == repeated.expected
    assert len({id(plan.capsule) for plan in (direct, runner, repeated)}) == 3
    assert native.request is not native.runner and type(native.request) is not type(native.runner)
    native.request.execute_typed(work_capture=direct.capsule)
    native.runner.execute_typed(work_capture=runner.capsule)
    assert native.calls == [("execute_typed", native.request, direct.capsule),
        ("execute_typed", native.runner, runner.capsule)]
    assert direct.read().rows[0].request_fingerprint == runner.read().rows[0].request_fingerprint == FINGERPRINT


@pytest.mark.parametrize("kind", ["subclass", "spoof"])
def test_runner_snapshot_requires_exact_exported_batch_owner(native, kind):
    plan = prepare_native_work(native.runner)
    batch_type = native.module.NativeActualWorkBatchCore
    if kind == "subclass":
        wrong = type("DerivedBatch", (batch_type,), {})(packet(FINGERPRINT))
    else:
        wrong = NS(as_dict=lambda: packet(FINGERPRINT))
    plan.capsule.snapshot = lambda: wrong
    with pytest.raises(TypeError, match="terminal owner type mismatch"):
        plan.read()
    assert native.calls == []


def test_runner_snapshot_rejects_another_canonical_request_fingerprint(native):
    plan = prepare_native_work(native.runner)
    plan.capsule.value = packet("d" * 64)
    with pytest.raises(ValueError, match="identity"):
        plan.read()
    assert native.calls == []
