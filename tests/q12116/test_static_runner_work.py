"""Cold static-runner protocol and exact method source; no native execution."""
import ast
import builtins
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import FrozenInstanceError, dataclass, replace
from pathlib import Path
import sys
from threading import RLock
from types import MethodType, ModuleType, SimpleNamespace as NS

import pytest

from quantbt.optimization.legacy_native_work import ROUTE_UNITS
from quantbt.optimization.work_capture import capture_actual_work

ROOT = Path(__file__).resolve().parents[2]
REVISION, FINGERPRINT = "a" * 64, "b" * 64
_MISSING = object()


@dataclass(frozen=True)
class Output:
    fills: int = 2
    commands: int = 5
    columns: tuple = (1000.0, 998.4375)
    fill_error: object = None
    command_error: object = None

    @property
    def fill_count(self):
        if self.fill_error is not None: raise self.fill_error
        return self.fills

    @property
    def command_count(self):
        if self.command_error is not None: raise self.command_error
        return self.commands


def packet(call_id, *, failed=False):
    return dict(schema="quantbt.execution.actual_work_capture.v1",
        probe_schema="quantbt.execution.actual_work.v1", call_id=call_id,
        call_status="FAILED" if failed else "COMPLETE", capture_status="COMPLETE",
        capture_complete=True, invalid_reason=None, expected_rows=1, received_rows=1,
        rows=[dict(input_ordinal=0, output_ordinal=None if failed else 0,
            request_fingerprint=FINGERPRINT, route="GENERIC_EXECUTION", runtime_id=None,
            runtime_generation=None, candidate_id=None, fold_id=None, scenario_id=None,
            received=True, outcome="NATIVE_ERROR" if failed else "NATIVE_SUCCESS",
            native_status="FAILED" if failed else "COMPLETE", native_capture_complete=True,
            progress_valid=True, scoring_unit=ROUTE_UNITS["GENERIC_EXECUTION"],
            capture_status="COMPLETE", capture_complete=True, unavailable_reason=None,
            account_starts=1, entered_scoring_bars=3, scored_bars=2 if failed else 3,
            opening_baseline_observations=1, commands=5, fills=2,
            last_entered_bar=2, last_completed_bar=1 if failed else 2)])


@pytest.fixture
def bridge(monkeypatch):
    original = builtins.__import__

    def cold_import(name, *args, **kwargs):
        if (name == "_quantbt_native" or name.startswith("numba")
                or name.endswith("_native_event_rust")):
            raise AssertionError("static protocol tests cannot import execution owners")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", cold_import)
    name = "quantbt.backends.native_static_work"
    module = ModuleType(name)
    module.__package__ = "quantbt.backends"
    path = ROOT / "src/quantbt/backends/native_static_work.py"
    exec(compile(path.read_bytes(), str(path), "exec"), module.__dict__)
    monkeypatch.setitem(sys.modules, name, module)
    return module


@pytest.fixture
def native(monkeypatch, bridge):
    module = ModuleType("_quantbt_native")
    module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = 1
    module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION = 1
    module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = tuple(ROUTE_UNITS.items())
    state = NS(calls=[], capsules=[], events=[], output=Output(), failure=None,
        snapshot_error=None, dictionary_error=None, diagnostics_error=None,
        diagnostics_payload={"run_count": 1}, request_reads=0, runner_reads=0,
        request_error=None, runner_error=None)

    class Batch:
        def __init__(self, value): self.value = value
        def as_dict(self):
            if state.dictionary_error is not None: raise state.dictionary_error
            return deepcopy(self.value)

    class Capsule:
        def __init__(self, *, max_rows):
            self.max_rows, self.value = max_rows, None
            state.capsules.append(self)
        def snapshot(self):
            state.events.append("snapshot")
            if state.snapshot_error is not None: raise state.snapshot_error
            return Batch(self.value)

    class Request:
        @property
        def fingerprint(self):
            state.request_reads += 1
            if state.request_error is not None: raise state.request_error
            return FINGERPRINT

    class Runner:
        @property
        def fingerprint(self):
            state.runner_reads += 1
            if state.runner_error is not None: raise state.runner_error
            return FINGERPRINT
        def execute_typed(self, **kwargs):
            state.calls.append((self, dict(kwargs)))
            state.events.append("execute_typed")
            if kwargs:
                assert tuple(kwargs) == ("work_capture",)
                kwargs["work_capture"].value = packet(17 + len(state.calls), failed=state.failure is not None)
            if state.failure is not None: raise state.failure
            return state.output
        def execute(self, **kwargs):
            raise AssertionError("static wrapper must retain typed execution")
        def diagnostics(self):
            state.events.append("diagnostics")
            if state.diagnostics_error is not None: raise state.diagnostics_error
            return state.diagnostics_payload

    for name in ("NativeTargetExecutionRequestCore", "NativeSharedPortfolioTargetRequestCore",
                 "NativeExecutionRequestCore", "NativeIntrabarRequestCore"):
        setattr(module, name, type(name, (), {}))
    module.NativeExecutionRunnerCore = Runner
    module.NativeActualWorkCaptureCore, module.NativeActualWorkBatchCore = Capsule, Batch
    monkeypatch.setitem(sys.modules, "_quantbt_native", module)
    state.module, state.request, state.runner = module, Request(), Runner()
    return state


def capture_scope(enabled=True):
    return capture_actual_work(run_id="static-protocol", producer_revision=REVISION,
                               legacy=enabled, lineage=True)


def exact_method(request, runner):
    path = ROOT / "src/quantbt/backends/_native_event_rust.py"
    tree = ast.parse(path.read_bytes())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "RustFullRunner")
    names = ("run_tape_typed", "_capture_ambiguity")
    methods = {node.name: node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in names}
    namespace = dict(__name__="_q12116_exact_static_method", __package__="quantbt.backends",
                     NativeEventRustBackendError=RuntimeError)
    exec(compile(ast.Module(body=[methods[name] for name in names], type_ignores=[]), str(path), "exec",
        flags=__import__("__future__").annotations.compiler_flag), namespace)
    preparations = []

    def prepared(commands, profile):
        preparations.append((commands, profile))
        return request, runner

    owner = NS(native_static_abi="0.5", _typed_request=prepared,
        native_order_ambiguity_capture_limit=None, _run_lock=RLock(),
        _last_typed_diagnostics={}, _typed_diagnostics={}, preparations=preparations)
    for name in names:
        setattr(owner, name, MethodType(namespace[name], owner))
    return owner, methods["run_tape_typed"]


@pytest.mark.parametrize("ambient", [False, True])
def test_disabled_capture_reads_no_identity_or_count_getters_and_passes_no_keywords(bridge, native, ambient):
    error = AssertionError("disabled identity/count getter")
    native.request_error = native.runner_error = error
    native.output = replace(native.output, fill_error=error, command_error=error)
    with capture_scope(False) if ambient else nullcontext() as capture:
        with bridge.static_runner_invocation(native.request, native.runner) as output:
            assert output is native.output
    assert native.calls == [(native.runner, {})] and native.capsules == []
    assert native.request_reads == native.runner_reads == 0
    if ambient: assert capture.legacy_snapshot() is None


def test_enabled_once_binds_one_request_and_observes_typed_counts(bridge, native):
    with capture_scope() as capture:
        with bridge.static_runner_invocation(native.request, native.runner) as output:
            assert output is native.output
            live = capture.legacy_snapshot().records[0]
            assert not live.closed and live.execution_outcome == "COMPLETE"
            assert (live.raw_owner_fills, live.raw_owner_commands) == (2, 5)
    row = capture.legacy_snapshot().records[0]
    assert row.closed and row.execution_crossings == 1 and row.post_execution_exception_type is None
    assert row.request.route == "rust_direct_target"
    assert row.request.request_signatures == (FINGERPRINT,) and row.request.binding_rows == ()
    assert row.native_work_status == "COMPLETE" and row.native_work.capture_complete
    observed = row.native_work.rows[0]
    assert observed.route == "GENERIC_EXECUTION" and observed.request_fingerprint == FINGERPRINT
    assert observed.scoring_unit == ROUTE_UNITS["GENERIC_EXECUTION"]
    assert (observed.account_starts, observed.commands, observed.fills) == (1, 5, 2)
    assert native.calls == [(native.runner, {"work_capture": native.capsules[0]})]
    assert native.request_reads == 1 and native.runner_reads == 2


@pytest.mark.parametrize("missing", ["module", "capture_marker"])
def test_old_global_capability_is_unavailable_not_zero(bridge, native, monkeypatch, missing):
    if missing == "module": monkeypatch.delitem(sys.modules, "_quantbt_native")
    else: del native.module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION
    with capture_scope() as capture:
        with bridge.static_runner_invocation(native.request, native.runner) as output:
            assert output is native.output
    row = capture.legacy_snapshot().records[0]
    assert native.calls == [(native.runner, {})] and native.capsules == []
    assert row.closed and row.execution_crossings == 1 and row.native_work is None
    assert row.native_work_status == "UNAVAILABLE"
    assert row.native_work_unavailable_reason == "NATIVE_CAPABILITY_UNAVAILABLE"
    assert capture.legacy_snapshot().metadata()["records"][0]["native_account_starts"] is None
    assert (row.raw_owner_fills, row.raw_owner_commands) == (2, 5)


def test_missing_runner_marker_keeps_existing_typed_protocol_failure(bridge, native):
    del native.module.EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION
    with capture_scope() as capture:
        with pytest.raises(TypeError, match="extended route handshake"):
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("unqualified runner cannot yield")
    row = capture.legacy_snapshot().records[0]
    assert native.calls == native.capsules == []
    assert row.closed and row.execution_crossings == 0 and row.execution_outcome == "NOT_DISPATCHED"
    assert row.native_work_status == "ERROR" and row.pre_execution_exception_type == "builtins.TypeError"


@pytest.mark.parametrize("name", ["EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION",
                                  "EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION"])
@pytest.mark.parametrize("marker", [None, True, False, 0, -1, 2, "1", 1.0,
                                    type("Version", (int,), {})(1)])
def test_malformed_advertised_marker_fails_before_finance(bridge, native, name, marker):
    setattr(native.module, name, marker)
    with capture_scope() as capture:
        with pytest.raises(ValueError, match="schema version"):
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("malformed capability cannot yield")
    row = capture.legacy_snapshot().records[0]
    assert native.calls == native.capsules == []
    assert row.closed and row.execution_crossings == 0 and row.native_work_status == "ERROR"


@pytest.mark.parametrize("units", [_MISSING, None, (), [("GENERIC_EXECUTION", "bad")],
                                    (("GENERIC_EXECUTION", "bad"),)])
def test_bad_route_units_do_not_silently_downgrade(bridge, native, units):
    if units is _MISSING: del native.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1
    else: native.module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = units
    with capture_scope():
        with pytest.raises(ValueError, match="route/unit handshake"):
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("malformed units cannot yield")
    assert native.calls == native.capsules == []


def test_request_runner_mismatch_rejects_before_capsule_or_finance(bridge, native):
    with capture_scope() as capture:
        with pytest.raises(ValueError, match="request/runner fingerprint mismatch"):
            with bridge.static_runner_invocation(NS(fingerprint="c" * 64), native.runner):
                pytest.fail("mismatched request cannot yield")
    assert native.calls == native.capsules == [] and capture.legacy_snapshot().records == ()


@pytest.mark.parametrize("fingerprint", [None, True, 1, "", "b" * 63, "B" * 64, "g" * 64])
def test_malformed_request_fingerprint_rejects_before_finance(bridge, native, fingerprint):
    with capture_scope():
        with pytest.raises(ValueError, match="request signature"):
            with bridge.static_runner_invocation(NS(fingerprint=fingerprint), native.runner):
                pytest.fail("invalid request cannot yield")
    assert native.calls == native.capsules == []


@pytest.mark.parametrize("owner", ["request", "runner"])
def test_original_identity_getter_error_is_not_replaced(bridge, native, owner):
    error = LookupError("original identity getter")
    setattr(native, owner + "_error", error)
    with capture_scope():
        with pytest.raises(LookupError) as caught:
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("identity getter failed")
    assert caught.value is error and native.calls == native.capsules == []


@pytest.mark.parametrize("read_error", [False, True])
def test_original_native_error_and_capsule_survive_failed_snapshot(bridge, native, read_error):
    error = LookupError("original native execution")
    native.failure = error
    if read_error: native.snapshot_error = ArithmeticError("secondary snapshot")
    with capture_scope() as capture:
        with pytest.raises(LookupError) as caught:
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("failed native call cannot yield")
    row = capture.legacy_snapshot().records[0]
    assert caught.value is error and len(native.calls) == 1
    assert error.quantbt_native_work_capture is native.capsules[0]
    assert not hasattr(error, "quantbt_native_output_owner")
    assert row.closed and row.execution_outcome == "FAILED" and row.execution_crossings == 1
    assert row.execution_exception_type == "builtins.LookupError" and row.post_execution_exception_type is None
    if read_error:
        assert row.native_work_status == "ERROR" and row.native_work_error_type == "builtins.ArithmeticError"
    else:
        assert row.native_work.call_status == "FAILED" and row.native_work.rows[0].scored_bars == 2


@pytest.mark.parametrize("getter", ["snapshot_error", "dictionary_error"])
def test_completed_native_output_survives_original_capsule_getter_error(bridge, native, getter):
    error = ArithmeticError("original work getter")
    setattr(native, getter, error)
    with capture_scope() as capture:
        with pytest.raises(ArithmeticError) as caught:
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("capture getter failed")
    row = capture.legacy_snapshot().records[0]
    assert caught.value is error and len(native.calls) == 1
    assert error.quantbt_native_output_owner is native.output
    assert error.quantbt_native_work_capture is native.capsules[0]
    assert row.closed and row.execution_outcome == "COMPLETE"
    assert row.post_execution_exception_type == row.native_work_error_type == "builtins.ArithmeticError"


@pytest.mark.parametrize("field", ["fill_error", "command_error"])
def test_original_typed_count_getter_error_keeps_completed_owners(bridge, native, field):
    error = ArithmeticError("original typed count getter")
    native.output = replace(native.output, **{field: error})
    with capture_scope() as capture:
        with pytest.raises(ArithmeticError) as caught:
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("typed getter failed")
    row = capture.legacy_snapshot().records[0]
    assert caught.value is error and len(native.calls) == 1
    assert error.quantbt_native_output_owner is native.output
    assert error.quantbt_native_work_capture is native.capsules[0]
    assert row.closed and row.execution_outcome == "COMPLETE" and row.native_work.capture_complete
    assert row.post_execution_exception_type == "builtins.ArithmeticError"
    assert row.raw_owner_fills is row.raw_owner_commands is None


@pytest.mark.parametrize("field", ["fills", "commands"])
@pytest.mark.parametrize("value", [True, -1, 1.0, 1 << 64])
def test_invalid_typed_owner_count_is_not_coerced(bridge, native, field, value):
    native.output = replace(native.output, **{field: value})
    with capture_scope() as capture:
        with pytest.raises(ValueError, match="bounded exact integer") as caught:
            with bridge.static_runner_invocation(native.request, native.runner):
                pytest.fail("invalid owner count cannot yield")
    row = capture.legacy_snapshot().records[0]
    assert caught.value.quantbt_native_output_owner is native.output and len(native.calls) == 1
    assert row.post_execution_exception_type == row.capture_error_type == "builtins.ValueError"


@pytest.mark.parametrize("enabled", [False, True])
def test_exact_method_preserves_request_profile_output_and_diagnostics(bridge, native, enabled):
    owner, node = exact_method(native.request, native.runner)
    expected_args = ast.parse("def run_tape_typed(self, compiled_commands: CompiledOrderCommandArrays, *, profile: str): pass").body[0].args
    assert ast.dump(node.args) == ast.dump(expected_args) and node.returns is None
    commands = object()
    with capture_scope(enabled) as capture:
        assert owner.run_tape_typed(commands, profile=" AuDiT ") is native.output
    assert owner.preparations == [(commands, " AuDiT ")]
    assert owner._last_typed_diagnostics == {"run_count": 1}
    assert owner._typed_diagnostics[(FINGERPRINT, "audit")] is owner._last_typed_diagnostics
    assert owner._last_typed_diagnostics is not native.diagnostics_payload
    assert len(native.calls) == 1
    if enabled:
        row = capture.legacy_snapshot().records[0]
        assert row.closed and row.execution_crossings == 1
        assert native.events == ["execute_typed", "snapshot", "diagnostics"]
    else:
        assert native.calls == [(native.runner, {})] and native.capsules == []
        assert native.runner_reads == 0 and native.request_reads == 1


@pytest.mark.parametrize("enabled", [False, True])
def test_exact_method_rejecting_diagnostics_cache_retains_original_error(bridge, native, enabled):
    owner, _ = exact_method(native.request, native.runner)
    error = RuntimeError("test-owned diagnostics assignment")

    class RejectingDiagnostics(dict):
        def __setitem__(self, key, value): raise error

    owner._typed_diagnostics = RejectingDiagnostics()
    with capture_scope(enabled) as capture:
        with pytest.raises(RuntimeError) as caught:
            owner.run_tape_typed(object(), profile="audit")
    assert caught.value is error and len(native.calls) == 1
    assert owner._last_typed_diagnostics == {"run_count": 1} and owner._typed_diagnostics == {}
    if enabled:
        row = capture.legacy_snapshot().records[0]
        assert row.closed and row.execution_outcome == "COMPLETE" and row.execution_crossings == 1
        assert row.post_execution_exception_type == "builtins.RuntimeError"
        assert row.native_work.capture_complete and (row.raw_owner_fills, row.raw_owner_commands) == (2, 5)
        assert error.quantbt_native_output_owner is native.output
        assert error.quantbt_native_work_capture is native.capsules[0]
    else:
        assert capture.legacy_snapshot() is None and native.calls == [(native.runner, {})]
        assert not hasattr(error, "quantbt_native_output_owner")


@pytest.mark.parametrize("stage", ["getter", "dictionary", "property", "request_key"])
def test_exact_method_original_diagnostics_errors_stay_inside_capture(bridge, native, monkeypatch, stage):
    error = ArithmeticError("original diagnostics adaptation")
    if stage == "getter": native.diagnostics_error = error
    elif stage == "dictionary":
        class BrokenMapping:
            def keys(self): raise error
        native.diagnostics_payload = BrokenMapping()
    elif stage == "property":
        def broken(self): raise error
        monkeypatch.setattr(type(native.runner), "diagnostics", property(broken))
    else:
        original = type(native.request).fingerprint.fget
        def fingerprint(self):
            if native.calls: raise error
            return original(self)
        monkeypatch.setattr(type(native.request), "fingerprint", property(fingerprint))
    owner, _ = exact_method(native.request, native.runner)
    with capture_scope() as capture:
        with pytest.raises(ArithmeticError) as caught:
            owner.run_tape_typed(object(), profile="audit")
    row = capture.legacy_snapshot().records[0]
    assert caught.value is error and len(native.calls) == 1
    assert error.quantbt_native_output_owner is native.output
    assert error.quantbt_native_work_capture is native.capsules[0]
    assert row.closed and row.execution_outcome == "COMPLETE" and row.native_work.capture_complete
    assert row.post_execution_exception_type == "builtins.ArithmeticError"


def test_exact_method_without_diagnostics_leaves_disabled_identity_unread(bridge, native, monkeypatch):
    monkeypatch.delattr(type(native.runner), "diagnostics")
    native.request_error = native.runner_error = AssertionError("disabled identity")
    owner, _ = exact_method(native.request, native.runner)
    assert owner.run_tape_typed(object(), profile="audit") is native.output
    assert native.calls == [(native.runner, {})] and native.capsules == []
    assert native.request_reads == native.runner_reads == 0
    assert owner._last_typed_diagnostics == owner._typed_diagnostics == {}


@pytest.mark.parametrize("enabled", [False, True])
def test_exact_method_abi_guard_precedes_preparation_and_capture(bridge, native, enabled):
    owner, _ = exact_method(native.request, native.runner)
    owner.native_static_abi = "0.4_compat"
    with capture_scope(enabled) as capture:
        with pytest.raises(RuntimeError, match="compatibility-only"):
            owner.run_tape_typed(object(), profile="audit")
    assert native.calls == native.capsules == owner.preparations == []
    if enabled: assert capture.legacy_snapshot().records == ()


def test_exact_method_preserves_original_preparation_error_without_dispatch(bridge, native):
    owner, _ = exact_method(native.request, native.runner)
    error = LookupError("original preparation")
    def broken(*args): raise error
    owner._typed_request = broken
    with capture_scope() as capture:
        with pytest.raises(LookupError) as caught:
            owner.run_tape_typed(object(), profile="audit")
    assert caught.value is error and native.calls == native.capsules == []
    assert capture.legacy_snapshot().records == ()


def test_escaped_output_and_capture_are_owned_and_frozen_across_reuse(bridge, native):
    with capture_scope() as capture:
        with bridge.static_runner_invocation(native.request, native.runner) as output:
            escaped = output
    snapshot = capture.legacy_snapshot()
    saved = deepcopy(snapshot.metadata())
    native.capsules[0].value["rows"][0]["fills"] = 999
    native.output = replace(native.output, columns=(1000.0, 997.0))
    with bridge.static_runner_invocation(native.request, native.runner) as later:
        assert later is native.output and later is not escaped
    assert snapshot.metadata() == saved and escaped.columns == (1000.0, 998.4375)
    assert snapshot.records[0].native_work.rows[0].fills == 2
    with pytest.raises(FrozenInstanceError): escaped.fills = 999
    with pytest.raises(FrozenInstanceError): snapshot.records[0].closed = False
    with pytest.raises(FrozenInstanceError): snapshot.records[0].native_work.rows[0].fills = 999
    assert native.calls[1] == (native.runner, {}) and len(native.capsules) == 1
