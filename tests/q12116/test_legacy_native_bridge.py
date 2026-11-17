"""Cold literal native protocol owners, never an extension or account engine."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import pytest

from quantbt.optimization.legacy_native_bridge import prepare_native_work
from quantbt.optimization.legacy_native_work import ROUTE_UNITS
from quantbt.optimization.legacy_work_capture import (
    LegacyBridgeRecord, batch_identity, direct_identity, legacy_invocation, prepared_score_invocation,
)
from quantbt.optimization.work_capture import capture_actual_work

PY_SHA, NATIVE_SHA, BINDING = "a" * 64, "b" * 64, "c" * 64
UNIT = "target_metric_calendar_steps_including_opening_v1"


def packet(identities, *, failed=False, reverse=False):
    rows = []
    for i, identity in enumerate(identities):
        rows.append(dict(input_ordinal=i, output_ordinal=None if failed else len(identities) - 1 - i if reverse else i,
            **identity, received=True, outcome="NATIVE_ERROR" if failed else "NATIVE_SUCCESS" if len(identities) == 1 else "ROW_COMPLETE",
            native_status="FAILED" if failed else "COMPLETE", native_capture_complete=True, progress_valid=True,
            scoring_unit=UNIT, capture_status="COMPLETE", capture_complete=True, unavailable_reason=None,
            account_starts=1, entered_scoring_bars=3, scored_bars=2 if failed else 3,
            opening_baseline_observations=1, commands=5, fills=3,
            last_entered_bar=2, last_completed_bar=1 if failed else 2))
        if identity["route"] is None:
            rows[-1].update(native_status=None, native_capture_complete=None, progress_valid=None, scoring_unit=None,
                capture_status="UNAVAILABLE", capture_complete=False, unavailable_reason="UNQUALIFIED_OWNER",
                account_starts=None, entered_scoring_bars=None, scored_bars=None, opening_baseline_observations=None,
                commands=None, fills=None, last_entered_bar=None, last_completed_bar=None)
    complete = all(row["capture_complete"] for row in rows)
    return dict(schema="quantbt.execution.actual_work_capture.v1", probe_schema="quantbt.execution.actual_work.v1",
        call_id=21, call_status="FAILED" if failed else "COMPLETE", capture_status="COMPLETE" if complete else "INCOMPLETE",
        capture_complete=complete, invalid_reason=None, expected_rows=len(rows), received_rows=len(rows), rows=rows)


def identity(core, binding=None, *, route="DIRECT_TARGET"):
    return dict(request_fingerprint=core.fingerprint, route=route,
        **{name: None if binding is None else getattr(binding, name)
           for name in ("runtime_id", "runtime_generation", "candidate_id", "fold_id", "scenario_id")})


def fake_native(monkeypatch, *, failure=None, read_failure=None, getter_failure=None, malformed=None, reverse=False):
    events = []
    module = ModuleType("_quantbt_native")
    module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = 1

    class Batch:
        def __init__(self, value): self.value = value
        def as_dict(self):
            events.append("snapshot-dict")
            value = deepcopy(self.value)
            if malformed is not None: malformed(value)
            return value

    class Capsule:
        def __init__(self, max_rows=1):
            events.append(("capsule", max_rows))
            self.max_rows, self.value = max_rows, None
        def snapshot(self):
            events.append("snapshot")
            if read_failure is not None: raise read_failure
            return Batch(self.value)

    class Target:
        fingerprint = NATIVE_SHA
        def execute_typed(self, **kwargs):
            events.append(("execute", tuple(kwargs)))
            if kwargs: kwargs["work_capture"].value = packet((identity(self),), failed=failure is not None)
            if failure is not None: raise failure
            return output

    class Shared: pass
    class Execution: pass
    class Intrabar: pass
    class Binding:
        runtime_id, runtime_generation = 13, 7
        request_fingerprint = NATIVE_SHA
        def __init__(self, candidate, fold=2, scenario=0):
            self.candidate_id, self.fold_id, self.scenario_id = candidate, fold, scenario

    class Matrix:
        def as_dict(self):
            events.append("matrix-dict")
            if getter_failure is not None: raise getter_failure
            order = tuple(reversed(bindings)) if reverse else bindings
            return {name: [getattr(b, name) for b in order] for name in ("candidate_id", "fold_id", "scenario_id")} | {
                "status": [0] * len(bindings), "error_slot": [-1] * len(bindings)}
        def score_columns(self):
            value = self.as_dict()
            return tuple(value[k] for k in ("candidate_id", "fold_id", "scenario_id", "status")) + (
                [1.] * len(bindings),) * 5 + (value["error_slot"],)

    class Runtime:
        runtime_id, generation = 13, 7
        def execute_score(self, values, **kwargs):
            events.append(("execute", tuple(kwargs)))
            assert tuple(values) == bindings
            if kwargs:
                kwargs["work_capture"].value = packet(tuple(identity(e.request.core, b,
                    route="DIRECT_TARGET" if type(e.request.core) is Target else None)
                    for e, b in zip(entries, bindings, strict=True)),
                    failed=failure is not None, reverse=reverse)
            if failure is not None: raise failure
            return matrix

    for name, cls in (("NativeActualWorkCaptureCore", Capsule), ("NativeActualWorkBatchCore", Batch),
            ("NativeTargetExecutionRequestCore", Target), ("NativeSharedPortfolioTargetRequestCore", Shared),
            ("NativeExecutionRequestCore", Execution), ("NativeIntrabarRequestCore", Intrabar),
            ("NativePreparedEvaluationBindingCore", Binding), ("NativePreparedEvaluationRuntimeCore", Runtime)):
        setattr(module, name, cls)
    monkeypatch.setitem(sys.modules, "_quantbt_native", module)
    core, output, matrix = Target(), NS(fill_count=3, command_count=5), Matrix()
    bindings = tuple(Binding(i) for i in range(2))
    entries = tuple(NS(request=NS(signature=PY_SHA, core=core), native_binding=b,
        binding_fingerprint=BINDING, candidate_id=b.candidate_id, fold_id=b.fold_id, scenario_id=b.scenario_id)
        for b in bindings)
    return NS(module=module, core=core, output=output, matrix=matrix, runtime=Runtime(), entries=entries, events=events)


@contextmanager
def captured():
    with capture_actual_work(run_id="cold-native-bridge", producer_revision=PY_SHA, lineage=True, legacy=True) as capture:
        yield capture


def direct_call(fake):
    with legacy_invocation(lambda: direct_identity(NS(signature=PY_SHA))) as work:
        result = work.call_native(fake.core)
        work.owner_counts(result.fill_count, result.command_count)
        return result


@pytest.mark.parametrize("name,route", [
    ("NativeExecutionRequestCore", "GENERIC_EXECUTION"),
    ("NativeIntrabarRequestCore", "INTRABAR"),
])
def test_extended_direct_owner_requires_explicit_route_unit_handshake(monkeypatch, name, route):
    fake = fake_native(monkeypatch)
    core = getattr(fake.module, name)()
    core.fingerprint = NATIVE_SHA
    with pytest.raises(TypeError, match="extended route handshake"):
        prepare_native_work(core)
    fake.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = tuple(ROUTE_UNITS.items())
    plan = prepare_native_work(core)
    assert plan.expected[0].route == route
    fake.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = ((route, UNIT),)
    with pytest.raises(ValueError, match="route/unit handshake"):
        prepare_native_work(core)
    fake.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = ((route, ROUTE_UNITS[route]),) * 2
    with pytest.raises(ValueError, match="route/unit handshake"):
        prepare_native_work(core)


@pytest.mark.parametrize("copy_method", [lambda value: value, deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_direct_reads_owner_before_getters_and_keeps_different_fingerprints(monkeypatch, copy_method):
    fake = fake_native(monkeypatch)
    with captured() as capture:
        assert direct_call(fake) is fake.output
    row = copy_method(capture.legacy_snapshot()).records[0]
    assert fake.events == [("capsule", 1), ("execute", ("work_capture",)), "snapshot", "snapshot-dict"]
    assert row.request.request_signatures == (PY_SHA,) and row.native_work.rows[0].request_fingerprint == NATIVE_SHA
    assert row.native_work_status == "COMPLETE" and row.native_work.capture_complete and row.closed
    metadata = capture.legacy_snapshot().metadata()
    assert metadata["full_study_qualified"] is metadata["raw_owner_observations_qualified"] is False
    assert metadata["records"][0]["scored_bars"] == 3
    assert metadata["records"][0]["native_account_starts"] == 1
    metadata["records"][0]["native_work"]["rows"][0]["fills"] = 999
    assert row.native_work.rows[0].fills == 3
    with pytest.raises(FrozenInstanceError): row.native_work.rows[0].fills = 100


@pytest.mark.parametrize("columns", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_prepared_binds_physical_roster_and_actual_output_permutation(monkeypatch, columns, reverse):
    fake = fake_native(monkeypatch, reverse=reverse)
    with captured() as capture:
        with prepared_score_invocation(fake.runtime, fake.entries, columns=columns) as (matrix, _):
            assert matrix is fake.matrix
    row = capture.legacy_snapshot().records[0]
    assert [native.input_ordinal for native in row.native_work.rows] == [0, 1]
    assert [native.output_ordinal for native in row.native_work.rows] == ([1, 0] if reverse else [0, 1])
    assert [native.candidate_id for native in row.native_work.rows] == [0, 1]
    assert row.raw_rows[0][0] == (1 if reverse else 0)
    assert fake.events.index("snapshot-dict") < fake.events.index("matrix-dict")
    assert len([event for event in fake.events if isinstance(event, tuple) and event[0] == "execute"]) == 1
    assert capture.legacy_snapshot().metadata()["records"][0]["native_account_starts"] == 2


@pytest.mark.parametrize("marker", [True, 0, 2, "1", None])
def test_advertised_malformed_capability_denies_before_crossing(monkeypatch, marker):
    fake = fake_native(monkeypatch)
    fake.module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = marker
    with captured() as capture:
        with pytest.raises(ValueError, match="schema version"): direct_call(fake)
    row = capture.legacy_snapshot().records[0]
    assert row.execution_crossings == 0 and row.native_work_status == "ERROR" and row.closed
    assert fake.events == []


def test_failed_native_setup_requires_new_invocation_not_in_place_retry(monkeypatch):
    fake = fake_native(monkeypatch)
    fake.module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = 2
    with captured() as capture:
        with legacy_invocation(lambda: direct_identity(NS(signature=PY_SHA))) as work:
            with pytest.raises(ValueError): work.call_native(fake.core)
            fake.module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = 1
            with pytest.raises(RuntimeError, match="cannot retry"): work.call_native(fake.core)
    assert fake.events == [] and capture.legacy_snapshot().records[0].execution_crossings == 0


@pytest.mark.parametrize("missing", ["module", "marker"])
def test_old_wheel_unavailable_calls_without_keyword_once(monkeypatch, missing):
    fake = fake_native(monkeypatch)
    if missing == "module": monkeypatch.delitem(sys.modules, "_quantbt_native")
    else: del fake.module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION
    with captured() as capture: assert direct_call(fake) is fake.output
    row = capture.legacy_snapshot().records[0]
    assert row.native_work is None and row.native_work_status == "UNAVAILABLE"
    assert row.native_work_unavailable_reason == "NATIVE_CAPABILITY_UNAVAILABLE"
    assert fake.events == [("execute", ())]


def test_unqualified_prepared_owner_preserves_unknown_counters_not_zero(monkeypatch):
    fake = fake_native(monkeypatch)
    unqualified = fake.module.NativeExecutionRequestCore()
    unqualified.fingerprint = NATIVE_SHA
    fake.entries[0].request.core = unqualified
    with captured() as capture:
        with prepared_score_invocation(fake.runtime, fake.entries): pass
    row = capture.legacy_snapshot().records[0]
    assert row.native_work_status == "INCOMPLETE"
    assert row.native_work.rows[0].account_starts is row.native_work.rows[0].scored_bars is None
    assert row.native_work.rows[1].account_starts == 1
    assert capture.legacy_snapshot().metadata()["records"][0]["native_account_starts"] is None


@pytest.mark.parametrize("change", ["runtime", "generation", "candidate", "bool", "fingerprint", "binding-type", "core-type"])
def test_prepared_identity_mismatch_rejects_before_capsule_or_execution(monkeypatch, change):
    fake = fake_native(monkeypatch)
    b = fake.entries[0].native_binding
    if change == "runtime": b.runtime_id = 99
    elif change == "generation": b.runtime_generation = 99
    elif change == "candidate": b.candidate_id = 99
    elif change == "bool": b.candidate_id = False
    elif change == "fingerprint": b.request_fingerprint = "d" * 64
    elif change == "binding-type": fake.entries[0].native_binding = NS(**vars(b))
    else: fake.entries[0].request.core = NS(fingerprint=NATIVE_SHA)
    with captured() as capture:
        with pytest.raises((TypeError, ValueError)):
            with prepared_score_invocation(fake.runtime, fake.entries): pytest.fail("bad native identity admitted")
    assert fake.events == [] and capture.legacy_snapshot().records[0].execution_crossings == 0


@pytest.mark.parametrize("kind", ["empty", "list", "over-cap", "wrong-runtime", "runtime-subclass", "missing-export"])
def test_native_preparation_rejects_invalid_surface_or_capacity_before_constructor(monkeypatch, kind):
    fake = fake_native(monkeypatch)
    receiver, entries = fake.runtime, fake.entries
    if kind == "empty": entries = ()
    elif kind == "list": entries = list(entries)
    elif kind == "over-cap": entries = (entries[0],) * 65_537
    elif kind == "wrong-runtime": receiver = NS(runtime_id=13, generation=7)
    elif kind == "runtime-subclass": receiver = type("DerivedRuntime", (type(receiver),), {})()
    else: del fake.module.NativeActualWorkBatchCore
    with pytest.raises((TypeError, ValueError)): prepare_native_work(receiver, entries=entries)
    assert fake.events == []


@pytest.mark.parametrize("owner,method", [("NativeActualWorkCaptureCore", "snapshot"),
    ("NativeActualWorkBatchCore", "as_dict")])
@pytest.mark.parametrize("value", [None, 42])
def test_missing_terminal_surface_rejects_before_native_crossing(monkeypatch, owner, method, value):
    fake = fake_native(monkeypatch)
    setattr(getattr(fake.module, owner), method, value)
    with captured() as capture:
        with pytest.raises(TypeError, match="terminal snapshot/dictionary"): direct_call(fake)
    row = capture.legacy_snapshot().records[0]
    assert row.execution_crossings == 0 and row.native_work_status == "ERROR" and fake.events == []


@pytest.mark.parametrize("kind", ["direct", "prepared"])
@pytest.mark.parametrize("failure", [LookupError("private native"), KeyboardInterrupt("private cancellation")])
def test_native_failure_keeps_known_prefix_and_original_exception(monkeypatch, kind, failure):
    fake = fake_native(monkeypatch, failure=failure)
    with captured() as capture:
        with pytest.raises(type(failure)) as raised:
            if kind == "direct": direct_call(fake)
            else:
                with prepared_score_invocation(fake.runtime, fake.entries): pytest.fail("failure returned")
    assert raised.value is failure
    row = capture.legacy_snapshot().records[0]
    assert row.native_work.capture_complete and row.native_work.call_status == "FAILED"
    assert row.native_work.rows[0].scored_bars == 2 and row.raw_rows is None and row.raw_owner_fills is None
    assert failure.quantbt_native_work_capture.value is not None
    assert not hasattr(failure, "quantbt_native_output_owner")


@pytest.mark.parametrize("stage", ["getter", "adapt", "capture", "mapping"])
def test_post_native_failure_retains_opaque_owner_without_retry(monkeypatch, stage):
    failure = ArithmeticError("private adaptation")
    fake = fake_native(monkeypatch, getter_failure=failure if stage == "getter" else None,
        read_failure=failure if stage == "capture" else None,
        malformed=(lambda value: value["rows"][0].update(output_ordinal=1)) if stage == "mapping" else None)
    with captured() as capture:
        with pytest.raises((ArithmeticError, ValueError)) as raised:
            with prepared_score_invocation(fake.runtime, fake.entries):
                assert stage == "adapt"
                raise failure
    if stage != "mapping": assert raised.value is failure
    assert raised.value.quantbt_native_output_owner is fake.matrix
    assert raised.value.quantbt_native_work_capture.value is not None
    row = capture.legacy_snapshot().records[0]
    assert row.execution_outcome == "COMPLETE" and row.closed
    assert row.native_work_status == ("ERROR" if stage in {"capture", "mapping"} else "COMPLETE")
    assert len([event for event in fake.events if isinstance(event, tuple) and event[0] == "execute"]) == 1


def test_capture_failure_does_not_mask_original_native_exception(monkeypatch):
    original, read_error = LookupError("original"), TypeError("capture")
    fake = fake_native(monkeypatch, failure=original, read_failure=read_error)
    with captured() as capture:
        with pytest.raises(LookupError) as raised: direct_call(fake)
    assert raised.value is original and original.quantbt_native_work_capture.value is not None
    row = capture.legacy_snapshot().records[0]
    assert row.native_work is None and row.native_work_error_type == "builtins.TypeError"
    assert "builtins.TypeError" in " ".join(original.__notes__)


def test_reused_native_call_id_cannot_certify_two_invocations(monkeypatch):
    fake = fake_native(monkeypatch)
    with captured() as capture:
        direct_call(fake)
        with pytest.raises(ValueError, match="call ID reused") as raised: direct_call(fake)
    rows = capture.legacy_snapshot().records
    assert rows[0].native_work.capture_complete and rows[1].native_work_status == "ERROR"
    assert raised.value.quantbt_native_output_owner is fake.output
    assert capture.legacy_snapshot().metadata()["native_owner_complete_bridge_ids"] == [1]


def test_returned_row_identity_cannot_disagree_with_captured_output_map(monkeypatch):
    fake = fake_native(monkeypatch)
    original = fake.matrix.as_dict
    def incorrect_rows():
        payload = original()
        payload["candidate_id"].reverse()
        return payload
    fake.matrix.as_dict = incorrect_rows
    with captured() as capture:
        with pytest.raises(ValueError, match="output mapping"):
            with prepared_score_invocation(fake.runtime, fake.entries): pytest.fail("wrong row mapping admitted")
    row = capture.legacy_snapshot().records[0]
    assert row.native_work.capture_complete and row.native_work.rows[0].candidate_id == 0
    assert row.raw_rows[0][0] == 1 and row.capture_error_type == "builtins.ValueError"


def test_disabled_capture_never_probes_capability(monkeypatch):
    fake = fake_native(monkeypatch)
    class Bomb(ModuleType):
        def __getattribute__(self, name): raise AssertionError("disabled path probed native")
    monkeypatch.setitem(sys.modules, "_quantbt_native", Bomb("_quantbt_native"))
    with legacy_invocation(lambda: pytest.fail("disabled identity read")) as work:
        assert work is None and fake.core.execute_typed() is fake.output
    assert fake.events == [("execute", ())]


def test_retry_denied_before_another_capsule(monkeypatch):
    fake = fake_native(monkeypatch)
    with captured():
        with legacy_invocation(lambda: direct_identity(NS(signature=PY_SHA))) as work:
            work.call_native(fake.core)
            before = list(fake.events)
            with pytest.raises(RuntimeError, match="retry"): work.call_native(fake.core)
            assert fake.events == before
        assert work._output_owner is work._native_capsule is None
        with pytest.raises(RuntimeError, match="closed"): work.call_native(fake.core)


def test_exception_custody_failure_cannot_mask_original(monkeypatch):
    class RefusesAttributes(ValueError):
        def __setattr__(self, name, value):
            if name in {"quantbt_native_output_owner", "quantbt_native_work_capture"}:
                raise RuntimeError("attribute custody denied")
            super().__setattr__(name, value)
    original = RefusesAttributes("original")
    fake = fake_native(monkeypatch)
    with captured() as capture:
        with pytest.raises(RefusesAttributes) as raised:
            with prepared_score_invocation(fake.runtime, fake.entries): raise original
    assert raised.value is original and capture.legacy_snapshot().records[0].native_work.capture_complete
    assert any("RuntimeError" in note for note in original.__notes__)


def test_exact_public_target_body_uses_same_pass_native_capture(monkeypatch):
    from tests.q12116.test_legacy_bridge_wiring import direct
    fake = fake_native(monkeypatch)
    owner, kwargs, _, _ = direct()
    request = NS(signature=PY_SHA, request_bytes=128, core=fake.core)
    owner._rust_target_preparation = NS(diagnostics=dict(literal=True),
        prepare_market=lambda **kw: "market", prepare_template=lambda *args, **kw: "template",
        direct_target_request=lambda *args, **kw: request)
    with captured() as capture:
        result, _, _ = owner.run(**kwargs)
    assert result is fake.output
    assert capture.legacy_snapshot().records[0].native_work.rows[0].account_starts == 1
    assert fake.events == [("capsule", 1), ("execute", ("work_capture",)), "snapshot", "snapshot-dict"]


def test_cache_diagnostics_failure_is_inside_native_owner_custody(monkeypatch):
    from tests.q12116.test_legacy_bridge_wiring import direct
    fake = fake_native(monkeypatch)
    owner, kwargs, _, _ = direct()
    request = NS(signature=PY_SHA, request_bytes=128, core=fake.core)
    failure = ArithmeticError("private diagnostics conversion")
    class Cache:
        def prepare_market(self, **kw): return "market"
        def prepare_template(self, *args, **kw): return "template"
        def direct_target_request(self, *args, **kw): return request
        @property
        def diagnostics(self): raise failure
    owner._rust_target_preparation = Cache()
    with captured() as capture:
        with pytest.raises(ArithmeticError) as raised: owner.run(**kwargs)
    assert raised.value is failure and failure.quantbt_native_output_owner is fake.output
    row = capture.legacy_snapshot().records[0]
    assert row.native_work.capture_complete and row.post_execution_exception_type == "builtins.ArithmeticError"


@pytest.mark.parametrize("method", ["evaluate", "evaluate_score_columns"])
def test_exact_prepared_runtime_bodies_use_shared_native_capture(monkeypatch, method):
    from tests.q12116.test_legacy_bridge_wiring import prepared
    fake = fake_native(monkeypatch)
    owner, _, _ = prepared()
    owner._native_runtime = fake.runtime
    for entry in fake.entries: entry.request.request_bytes = 128
    if method == "evaluate_score_columns": fake.matrix.errors = lambda: ()
    with captured() as capture:
        assert getattr(owner, method)(fake.entries) == "literal adapted result"
    assert owner._active_batches == 0
    assert capture.legacy_snapshot().records[0].native_work.capture_complete


@pytest.mark.parametrize("changes", [dict(native_work_status="COMPLETE"), dict(native_work_status="ERROR"),
    dict(native_work_status="UNAVAILABLE"), dict(native_work_error_type="builtins.TypeError"),
    dict(native_work_unavailable_reason="NATIVE_CAPABILITY_UNAVAILABLE")])
def test_typed_bridge_record_rejects_inconsistent_native_status(changes):
    with pytest.raises(ValueError): LegacyBridgeRecord(1, (), direct_identity(NS(signature=PY_SHA)), **changes)
