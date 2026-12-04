"""Bind retained target-WFO work IDs to the canonical RI parameter geometry."""

from dataclasses import dataclass
from math import isfinite

import numpy as np

from quantbt.backends.native_strategy_ir import NativeIRFold
from quantbt.backends.native_wfo import NativeWfoMetricMatrixV2
from quantbt.backends.target_wfo_work import TargetWfoWorkCapture
from quantbt.mode5.dossier.records import Record, require_text
from quantbt.optimization.target_wfo_work import TargetWfoWorkSnapshot

from .geometry import EffectiveGeometry
from .regime_catalog import _is_sha256


_SCHEMA = "quantbt.ri.target_capture_crosswalk.v1"
_REGISTRATION = "quantbt.ri.target_capture_registration.v1"
_METRICS = {"final_equity": "account_currency", "fold_return": "fraction", "fold_sharpe": "ratio"}


@dataclass(frozen=True, slots=True)
class TargetCaptureTrial:
    """Producer-assigned coordinates and parameter input before native dispatch."""

    candidate_id: int
    fold_id: int
    trial_id: str
    branch_id: str
    parameters: Record

    def __post_init__(self):
        if (type(self.candidate_id) is not int or not 0 <= self.candidate_id < 2**64
                or type(self.fold_id) is not int or not 0 <= self.fold_id < 2**32):
            raise ValueError("exact native uint64 candidate and uint32 fold required")
        require_text(self.trial_id)
        require_text(self.branch_id)
        if not isinstance(self.parameters, Record):
            raise TypeError("immutable producer parameter input required")


@dataclass(frozen=True, slots=True)
class TargetCaptureRegistration:
    geometry: EffectiveGeometry
    plan_fingerprint: str
    intent_fingerprint: str
    metric: str
    trials: tuple[TargetCaptureTrial, ...]
    folds: tuple[NativeIRFold, ...]

    def __post_init__(self):
        if not isinstance(self.geometry, EffectiveGeometry):
            raise TypeError("canonical effective parameter geometry required")
        if not _is_sha256(self.plan_fingerprint) or not _is_sha256(self.intent_fingerprint):
            raise ValueError("exact original plan and prepared intent fingerprints required")
        if self.metric not in _METRICS:
            raise ValueError("one supported original scalar objective required")
        if (type(self.trials) is not tuple or not 1 <= len(self.trials) <= 4096
                or any(type(trial) is not TargetCaptureTrial for trial in self.trials)):
            raise ValueError("bounded producer input roster required")
        if len({(row.candidate_id, row.fold_id) for row in self.trials}) != len(self.trials):
            raise ValueError("ambiguous duplicate native coordinate")
        if len({(row.fold_id, row.trial_id, row.branch_id) for row in self.trials}) != len(self.trials):
            raise ValueError("ambiguous duplicate trial/branch coordinate")
        if (type(self.folds) is not tuple or any(type(fold) is not NativeIRFold for fold in self.folds)
                or tuple(fold.fold_id for fold in self.folds)
                != tuple(dict.fromkeys(row.fold_id for row in self.trials))):
            raise ValueError("ordered original native fold windows required")
        for row in self.trials:
            self.geometry.resolve(row.parameters.data)

    @property
    def record(self):
        clocks = {fold.fold_id: fold for fold in self.folds}
        rows = []
        for row in self.trials:
            point = self.geometry.resolve(row.parameters.data)
            fold = clocks[row.fold_id]
            rows.append(dict(native_candidate_id=str(row.candidate_id), fold_id=row.fold_id,
                trial_id=row.trial_id, branch_id=row.branch_id, parameters=row.parameters.data,
                effective_candidate_id=point.identity, active_axes=list(point.active_names),
                train_bars=[fold.train_start, fold.train_end], scored_bars=[fold.test_start, fold.test_end]))
        return Record.of(dict(schema=_REGISTRATION, geometry_id=self.geometry.identity, metric=self.metric,
                              plan_fingerprint=self.plan_fingerprint, intent_fingerprint=self.intent_fingerprint,
                              rows=rows))


def qualify_target_capture(registration, capture, *, include_path_score=False):
    """Cold join of a registered native roster, detached capture and returned metrics."""
    if type(registration) is not TargetCaptureRegistration:
        raise TypeError("typed frozen target-capture registration required")
    if type(capture) is not TargetWfoWorkCapture:
        raise TypeError("original native target work owner required")
    frozen = registration.record
    snapshot = capture.snapshot()
    if snapshot is None:
        return Record.of(dict(schema=_SCHEMA, registration_id=frozen.identity, status="CAPTURE_UNAVAILABLE",
                              rows=[row | {"outcome": None, "objective": None} for row in frozen.data["rows"]]))
    if type(snapshot) is not TargetWfoWorkSnapshot or snapshot.route != "DIRECT_TARGET":
        raise ValueError("original direct-target native capture required")
    if ((snapshot.plan_fingerprint, snapshot.intent_fingerprint, snapshot.retention) !=
            (registration.plan_fingerprint, registration.intent_fingerprint, "score")):
        raise ValueError("capture plan, intent or retention differs from registration")
    requested = tuple((row.candidate_id, row.fold_id) for row in registration.trials)
    if requested != tuple((row.candidate_id, row.fold_id) for row in snapshot.rows):
        raise ValueError("capture input roster differs from the producer registration")
    matrix = None
    if snapshot.call_status == "COMPLETE" and capture.output_owner is not None:
        if capture.output_owner.actual_work_v1().call_id != snapshot.call_id:
            raise ValueError("original output and detached capture are from different invocations")
        matrix = NativeWfoMetricMatrixV2._from_core(capture.output_owner)
    if matrix is not None:
        if (not isinstance(matrix, NativeWfoMetricMatrixV2) or matrix.audit
                or (matrix.plan_fingerprint, matrix.intent_fingerprint) !=
                    (registration.plan_fingerprint, registration.intent_fingerprint)
                or matrix.candidate_id.dtype != np.dtype("uint64")
                or not (len(matrix.candidate_id) == len(matrix.request_fingerprint) == len(matrix.terminal_fingerprint))):
            raise ValueError("original native score matrix bound to the registered batch required")
        if {row.output_ordinal for row in snapshot.rows if row.output_ordinal is not None} != set(range(len(matrix.candidate_id))):
            raise ValueError("capture must account for every original output ordinal")
    if type(include_path_score) is not bool:
        raise TypeError("explicit boolean path score option required")
    rows = []
    for planned, captured in zip(frozen.data["rows"], snapshot.rows, strict=True):
        value = terminal = matrix_status = path_score = None
        ordinal = captured.output_ordinal
        if matrix is not None and ordinal is not None:
            actual = (int(matrix.candidate_id[ordinal]), int(matrix.fold_id[ordinal]), int(matrix.scenario_id[ordinal]))
            if actual != (captured.candidate_id, captured.fold_id, captured.scenario_id):
                raise ValueError("output coordinate differs from the native capture")
            if captured.request_fingerprint is not None and matrix.request_fingerprint[ordinal] != captured.request_fingerprint:
                raise ValueError("native output mixes request fingerprints")
            matrix_status = int(matrix.status[ordinal])
            if include_path_score:
                fields = dict(final_equity=matrix.final_equity, total_fee=matrix.total_fee,
                              total_funding=matrix.total_funding, total_turnover=matrix.turnover)
                numbers = {name: float(values[ordinal]) for name, values in fields.items()}
                result_id = matrix.terminal_fingerprint[ordinal]
                slot = int(matrix.error_slot[ordinal])
                path_score = dict(
                    result_id=result_id if _is_sha256(result_id) else None,
                    liquidated=bool(matrix.liquidated[ordinal]),
                    error=matrix.errors[slot] if 0 <= slot < len(matrix.errors) else None,
                    **{name: number if isfinite(number) else None for name, number in numbers.items()},
                )
            if captured.outcome == "NATIVE_SUCCESS" and matrix_status == 0:
                terminal = matrix.terminal_fingerprint[ordinal]
                if not _is_sha256(terminal):
                    raise ValueError("successful output lacks its terminal result identity")
                observed = float(getattr(matrix, registration.metric)[ordinal])
                value = observed if isfinite(observed) and not matrix.liquidated[ordinal] else None
        rows.append(planned | dict(input_ordinal=captured.input_ordinal, output_ordinal=ordinal,
            received=captured.received, outcome=captured.outcome, request_fingerprint=captured.request_fingerprint,
            result_fingerprint=terminal, output_status=matrix_status, objective=value)
            | ({"path_score": path_score} if include_path_score else {}))
    return Record.of(dict(schema=_SCHEMA, registration_id=frozen.identity,
        plan_fingerprint=snapshot.plan_fingerprint, intent_fingerprint=snapshot.intent_fingerprint,
        runtime_id=str(snapshot.runtime_id), runtime_generation=str(snapshot.runtime_generation), call_id=str(snapshot.call_id),
        status="COMPLETE" if snapshot.capture_complete and matrix is not None else "PARTIAL",
        capture_status=snapshot.capture_status, call_status=snapshot.call_status, metric=registration.metric,
        unit=_METRICS[registration.metric], rows=rows))
