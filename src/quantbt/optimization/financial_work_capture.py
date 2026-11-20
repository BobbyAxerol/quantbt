"""Compact opt-in financial bridge evidence, not a full WFO work ledger.

Source/wheel qualification binds the supplied provenance. Runtime checks bind
the actual module origin, binary and explicit capability, never its version.
No native account, strategy, exception or callback row is retained here.
"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import hashlib
import importlib.machinery
from pathlib import Path
import sys

from .work_capture import _exception_type, _safe_note, _sha, _text, current_capture

CALLS = ("batch", "construct", "advance", "submit", "fail_callback", "result", "getter", "close")
EXECUTION_CALLS = frozenset(CALLS[:6])
SCHEMA = "quantbt.actual_work.financial_bridge.v1"


@dataclass(frozen=True, slots=True)
class NativeWorkBinding:
    extension_path: str
    extension_sha256: str
    native_source_sha256: str
    qualification_sha256: str

    def __post_init__(self):
        _text(self.extension_path, "extension_path")
        path = Path(self.extension_path)
        if not path.is_absolute() or str(path) != str(path.resolve()):
            raise ValueError("exact absolute resolved extension path required")
        for name in ("extension_sha256", "native_source_sha256", "qualification_sha256"):
            _sha(getattr(self, name), name)

    def verify_file(self):
        path = Path(self.extension_path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular exact native extension required")
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != self.extension_sha256:
            raise ValueError("native work binary identity mismatch")


@dataclass(frozen=True, slots=True)
class FinancialBridgeRecord:
    invocation: int
    source_span_id: int | None
    request_contract: str
    route: str
    calls: tuple[tuple[str, int], ...]
    user_callbacks: int
    native_work: object | None
    outcome: str
    exception_type: str | None
    capture_error_type: str | None
    cleanup_error_type: str | None

    def __post_init__(self):
        from .native_work_snapshot import NativeWorkSnapshotV1
        if (type(self.invocation) is not int or self.invocation < 1
                or self.source_span_id is not None and (type(self.source_span_id) is not int or self.source_span_id < 1)
                or type(self.user_callbacks) is not int or self.user_callbacks < 0):
            raise ValueError("exact positive invocation/parent IDs and nonnegative callback count required")
        _sha(self.request_contract, "request_contract")
        if (type(self.route) is not str or self.route not in ("static", "feedback")
                or type(self.outcome) is not str or self.outcome not in ("PARTIAL", "COMPLETE", "FAILED", "CANCELLED")):
            raise ValueError("explicit bridge route/outcome required")
        if (type(self.calls) is not tuple or tuple(pair[0] for pair in self.calls if type(pair) is tuple and len(pair) == 2) != CALLS
                or any(type(pair) is not tuple or len(pair) != 2 or type(pair[0]) is not str
                       or type(pair[1]) is not int or pair[1] < 0 for pair in self.calls)):
            raise ValueError("immutable exact crossing populations required")
        if self.native_work is not None and type(self.native_work) is not NativeWorkSnapshotV1:
            raise TypeError("detached native work snapshot required")
        if (self.exception_type is None) != (self.outcome in ("COMPLETE", "PARTIAL")):
            raise ValueError("failed/cancelled bridge must retain exception type")
        for name in ("exception_type", "capture_error_type", "cleanup_error_type"):
            value = getattr(self, name)
            if value is not None:
                _text(value, name)
                if "." not in value or any(not(part.isidentifier() or part == "<locals>") for part in value.split(".")):
                    raise ValueError("qualified exception type required")

    @property
    def execution_crossings(self):
        return sum(count for name, count in self.calls if name in EXECUTION_CALLS)

    @property
    def capture_complete(self):
        return (self.outcome != "PARTIAL" and self.native_work is not None
                and self.native_work.capture_complete and self.capture_error_type is None
                and self.cleanup_error_type is None)


@dataclass(frozen=True, slots=True)
class FinancialCaptureSnapshot:
    run_id: str
    producer_revision: str
    binding: NativeWorkBinding
    records: tuple[FinancialBridgeRecord, ...]
    identity_status: str
    identity_error_type: str | None
    schema: str = SCHEMA

    def __post_init__(self):
        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        if (type(self.binding) is not NativeWorkBinding or type(self.records) is not tuple
                or any(type(row) is not FinancialBridgeRecord or row.invocation != i
                       for i, row in enumerate(self.records, 1)) or type(self.schema) is not str or self.schema != SCHEMA
                or type(self.identity_status) is not str or self.identity_status not in ("OPEN", "VERIFIED_CLOSED", "INVALID")):
            raise ValueError("exact immutable bridge snapshot required")
        if (self.identity_error_type is None) != (self.identity_status != "INVALID"):
            raise ValueError("invalid binary identity needs explicit error type")

    def metadata(self):
        value = asdict(self)
        for record, row in zip(self.records, value["records"], strict=True):
            row.update(execution_crossings=record.execution_crossings,
                       capture_complete=record.capture_complete)
        return value


class FinancialWorkCollector:
    def __init__(self, capture, binding, *, controller_work=False):
        if type(binding) is not NativeWorkBinding:
            raise TypeError("native_work_binding requires NativeWorkBinding")
        self.capture, self.binding = capture, binding
        self.records = []
        self._module = None
        self._file_state = None
        self.identity_status, self.identity_error_type = "OPEN", None
        binding.verify_file()
        if type(controller_work) is not bool:
            raise TypeError("controller_work requires an explicit boolean")
        self._controller = None
        if controller_work:
            from .financial_controller_capture import ControllerWorkCollector

            self._controller = ControllerWorkCollector(self)

    def verify_module(self, module):
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        # Maturin exposes a Python package re-exporting one extension. Bind the
        # actual implementation, not the small package __init__.py.
        implementation = sys.modules.get("_quantbt_native._quantbt_native", module)
        origin = getattr(getattr(implementation, "__spec__", None), "origin", None)
        if (getattr(implementation, "__file__", None) != self.binding.extension_path
                or origin != self.binding.extension_path
                or not any(origin.endswith(suffix) for suffix in importlib.machinery.EXTENSION_SUFFIXES)
                or any(getattr(module, name, None) is not getattr(implementation, name, None)
                       for name in ("FinancialActualWorkCore", "run_financial_account_v1",
                                    "q121_boundary_descriptor", "NativeFeedbackSessionCore"))):
            raise ValueError("native work module file/spec origin mismatch")
        if self._controller is not None:
            self._controller.verify_module(module, implementation)
        state = Path(self.binding.extension_path).stat()
        signature = (state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns, state.st_ctime_ns)
        if self._module is not None:
            if module is not self._module or signature != self._file_state:
                raise ValueError("native work module changed during capture")
            return
        self.binding.verify_file()
        require_native_boundary(BoundaryHandshakeV1(required_capabilities=("financial_actual_work_v1",)), module)
        if (type(getattr(module, "FINANCIAL_ACTUAL_WORK_SCHEMA_VERSION", None)) is not int
                or module.FINANCIAL_ACTUAL_WORK_SCHEMA_VERSION != 1
                or not isinstance(getattr(module, "FinancialActualWorkCore", None), type)):
            raise ValueError("native financial work schema1/class required")
        self._module, self._file_state = module, signature

    def begin(self, request, module, route):
        from ..metrics.financial_wfo import financial_wfo_request_identity
        from ..core.financial_transport import financial_component
        from .work_capture import CaptureCapacityError, _PARENT
        self.capture._check()
        if not self.capture._open:
            raise RuntimeError("financial work capture is closed")
        if len(self.records) >= self.capture._maximum_records:
            raise CaptureCapacityError("financial work owner capacity exceeded before native dispatch")
        self.verify_module(module)
        if route not in ("static", "feedback"):
            raise ValueError("unknown financial bridge route")
        identity = financial_wfo_request_identity(financial_component(request))
        _sha(identity, "financial request identity")
        owner = _FinancialInvocation(self, len(self.records) + 1, _PARENT.get(), identity, route)
        if self._controller is not None:
            self._controller.begin(owner)
        self.records.append(owner)
        return owner

    def snapshot(self):
        self.capture._check()
        return FinancialCaptureSnapshot(self.capture._run_id, self.capture._revision,
            self.binding, tuple(row.snapshot() for row in self.records),
            self.identity_status, self.identity_error_type)

    def close(self):
        try:
            self.binding.verify_file()
            self.identity_status = "VERIFIED_CLOSED"
        except BaseException as error:
            self.identity_status, self.identity_error_type = "INVALID", _exception_type(error)
            raise
        finally:
            self._module = None


class _FinancialInvocation:
    def __init__(self, collector, invocation, parent, request, route):
        self.collector, self.invocation = collector, invocation
        self.parent, self.request, self.route = parent, request, route
        self.calls = dict.fromkeys(CALLS, 0)
        self.user_callbacks = 0
        self.native_work = None
        self.outcome, self.exception = "PARTIAL", None
        self.capture_error = self.cleanup_error = None

    def _check(self):
        self.collector.capture._check()
        if not self.collector.capture._open or self.outcome != "PARTIAL":
            raise RuntimeError("financial invocation is closed")

    def call(self, name, delegate, *args):
        self._check()
        if name not in CALLS:
            raise ValueError("unknown financial bridge crossing")
        self.calls[name] += 1
        return delegate(*args)

    def callback(self):
        self._check()
        self.user_callbacks += 1

    def _observe(self, snapshot):
        from .native_work_snapshot import read_native_work
        self._check()
        if not isinstance(snapshot, self.collector._module.FinancialActualWorkCore):
            raise TypeError("snapshot must originate from the qualified native work class")
        parsed = read_native_work(snapshot)
        if self.native_work is not None and self.native_work != parsed:
            raise ValueError("terminal native work snapshot changed")
        self.native_work = parsed
        if self.collector._controller is not None:
            self.collector._controller.observe(self.invocation, snapshot, parsed)

    def result(self, native):
        try:
            self._observe(self.call("getter", lambda: native.actual_work))
        except BaseException as error:
            self.capture_error = _exception_type(error)
            try:
                error.quantbt_financial_partial = native
            except BaseException:
                pass
            raise

    def recover(self, owner, original):
        try:
            self._observe(self.call("getter", owner.financial_actual_work_snapshot))
        except BaseException as error:
            self.capture_error = _exception_type(error)
            _safe_note(original, "financial work capture failed: " + self.capture_error)

    def partial(self, original):
        try:
            partial = getattr(original, "quantbt_financial_partial", None)
            if partial is not None:
                self.result(partial)
        except BaseException as error:
            self.capture_error = _exception_type(error)
            _safe_note(original, "financial partial work capture failed: " + self.capture_error)

    def cleanup_failed(self, error):
        self.cleanup_error = _exception_type(error)

    def finish(self, error):
        self._check()
        self.outcome = "COMPLETE" if error is None else "FAILED" if isinstance(error, Exception) else "CANCELLED"
        self.exception = None if error is None else _exception_type(error)

    def snapshot(self):
        return FinancialBridgeRecord(self.invocation, self.parent, self.request, self.route,
            tuple(self.calls.items()), self.user_callbacks, self.native_work, self.outcome,
            self.exception, self.capture_error, self.cleanup_error)


@contextmanager
def financial_execution_work(request, module, route):
    capture = current_capture()
    collector = None if capture is None else capture._financial_work
    if collector is None:
        yield None
        return
    from .work_capture import _finalize
    work = collector.begin(request, module, route)
    original = None
    try:
        yield work
    except BaseException as error:
        original = error
        raise
    finally:
        _finalize(lambda: work.finish(original), original)
