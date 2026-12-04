"""Optional detached native-controller prefixes, separate from legacy bars."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace

from .financial_controller_work import NativeControllerWorkSnapshotV1, read_native_controller_work
from .work_capture import _exception_type, _sha, _text


SCHEMA = "quantbt.actual_work.financial_controller_capture.v1"
CAPABILITY = "financial_bar_controller_actual_work_v1"


@dataclass(frozen=True, slots=True)
class FinancialControllerObservationV1:
    invocation: int
    source_span_id: int | None
    request_contract: str
    route: str
    getter_observed: bool
    native_work: NativeControllerWorkSnapshotV1 | None
    capture_error_type: str | None

    def __post_init__(self):
        if type(self.invocation) is not int or self.invocation < 1:
            raise ValueError("positive exact controller bridge invocation required")
        if self.source_span_id is not None and (type(self.source_span_id) is not int or self.source_span_id < 1):
            raise ValueError("positive optional source span required")
        _sha(self.request_contract, "request_contract")
        if type(self.route) is not str or self.route not in ("static", "feedback"):
            raise ValueError("explicit controller bridge route required")
        if type(self.getter_observed) is not bool:
            raise ValueError("exact getter-observed boolean required")
        if self.native_work is not None:
            if type(self.native_work) is not NativeControllerWorkSnapshotV1:
                raise TypeError("detached typed controller snapshot required")
            if not self.getter_observed:
                raise ValueError("native controller data requires an observed getter")
        if self.capture_error_type is not None:
            _text(self.capture_error_type, "capture_error_type")
            if "." not in self.capture_error_type or any(
                not (part.isidentifier() or part == "<locals>") for part in self.capture_error_type.split(".")
            ):
                raise ValueError("qualified controller error type required, not an exception message")


@dataclass(frozen=True, slots=True)
class FinancialControllerCaptureV1:
    run_id: str
    producer_revision: str
    binding: object
    records: tuple[FinancialControllerObservationV1, ...]
    capture_closed: bool
    schema: str = SCHEMA

    def __post_init__(self):
        from .financial_work_capture import NativeWorkBinding

        _text(self.run_id, "run_id")
        _sha(self.producer_revision, "producer_revision")
        if type(self.binding) is not NativeWorkBinding:
            raise TypeError("original native-work binding required")
        if type(self.records) is not tuple or any(
            type(row) is not FinancialControllerObservationV1 or row.invocation != index
            for index, row in enumerate(self.records, 1)
        ):
            raise ValueError("complete ordered immutable controller bridge roster required")
        if type(self.capture_closed) is not bool or type(self.schema) is not str or self.schema != SCHEMA:
            raise ValueError("exact closed state and controller capture schema required")

    def metadata(self):
        return asdict(self)


class ControllerWorkCollector:
    """Owned by the existing financial collector; never retains native owners."""

    def __init__(self, parent):
        self.parent = parent
        self.records = []
        self._native_type = None

    def verify_module(self, module, implementation):
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary

        native_type = getattr(module, "FinancialBarControllerWorkCoreV1", None)
        if (not isinstance(native_type, type)
                or native_type is not getattr(implementation, "FinancialBarControllerWorkCoreV1", None)
                or type(getattr(module, "FINANCIAL_BAR_CONTROLLER_WORK_SCHEMA_VERSION", None)) is not int
                or module.FINANCIAL_BAR_CONTROLLER_WORK_SCHEMA_VERSION != 1
                or type(getattr(implementation, "FINANCIAL_BAR_CONTROLLER_WORK_SCHEMA_VERSION", None)) is not int
                or module.FINANCIAL_BAR_CONTROLLER_WORK_SCHEMA_VERSION
                    != getattr(implementation, "FINANCIAL_BAR_CONTROLLER_WORK_SCHEMA_VERSION", None)
                or self._native_type is not None and native_type is not self._native_type):
            raise ValueError("qualified native controller schema/class changed or missing")
        require_native_boundary(BoundaryHandshakeV1(required_capabilities=(CAPABILITY,)), module)
        self._native_type = native_type

    def begin(self, owner):
        self.records.append(FinancialControllerObservationV1(
            owner.invocation, owner.parent, owner.request, owner.route, False, None, None))

    def observe(self, invocation, snapshot, legacy):
        previous = self.records[invocation - 1]
        observed = False
        try:
            raw = snapshot.bar_controller_work
            observed = True
            if raw is None:
                if legacy.bar_controller_contract:
                    raise ValueError("declared native controller sidecar is missing")
                parsed = None
            else:
                if type(raw) is not self._native_type:
                    raise TypeError("controller sidecar must originate from the qualified native class")
                parsed = read_native_controller_work(raw)
                if ((parsed.account_owner, parsed.account_generation)
                        != (legacy.account_owner, legacy.account_generation)
                        or parsed.request_declares_controller is not legacy.bar_controller_contract):
                    raise ValueError("controller/native owner, generation or request contract differs")
            if previous.getter_observed and previous.native_work != parsed:
                raise ValueError("terminal native controller observation changed")
            self.records[invocation - 1] = replace(previous, getter_observed=True, native_work=parsed)
        except BaseException as error:
            self.records[invocation - 1] = replace(previous,
                getter_observed=previous.getter_observed or observed,
                capture_error_type=previous.capture_error_type or _exception_type(error))
            raise

    def snapshot(self):
        capture = self.parent.capture
        capture._check()
        return FinancialControllerCaptureV1(capture._run_id, capture._revision,
            self.parent.binding, tuple(self.records), not capture._open)
