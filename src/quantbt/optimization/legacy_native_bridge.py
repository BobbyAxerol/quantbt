"""Versioned consumption of the existing native execution-work capsule."""
from __future__ import annotations

from dataclasses import dataclass
import sys

from .legacy_native_work import ExpectedWorkRow, NativeWorkBatch, ROUTE_UNITS

_MISSING = object()
_ROUTES = {"NativeTargetExecutionRequestCore": "DIRECT_TARGET",
           "NativeSharedPortfolioTargetRequestCore": "SHARED_PORTFOLIO_TARGET"}
_EXTENDED_ROUTES = {"NativeExecutionRequestCore": "GENERIC_EXECUTION",
                    "NativeIntrabarRequestCore": "INTRABAR"}


def _uint(value, name, *, maximum=(1 << 64) - 1):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"native {name}: exact bounded integer required")
    return value


def _class(module, name):
    value = getattr(module, name, None)
    if not isinstance(value, type):
        raise TypeError(f"native actual-work capability missing class {name}")
    return value


def _route(module, core):
    for name, route in _ROUTES.items():
        if type(core) is _class(module, name):
            return route
    for name, route in _EXTENDED_ROUTES.items():
        if type(core) is _class(module, name):
            marker = getattr(module, "EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1", None)
            if marker is None:
                return None
            if (type(marker) is not tuple or any(type(row) is not tuple or len(row) != 2
                    or type(row[0]) is not str or type(row[1]) is not str
                    or ROUTE_UNITS.get(row[0]) != row[1] for row in marker)
                    or len(dict(marker)) != len(marker) or route not in dict(marker)):
                raise ValueError("unsupported native actual-work route/unit handshake")
            return route
    if type(core) is getattr(module, "NativeExecutionRunnerCore", None):
        marker = getattr(module, "EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION", _MISSING)
        if marker is _MISSING:
            return None
        if type(marker) is not int or marker != 1:
            raise ValueError("unsupported native execution runner actual-work schema version")
        units = getattr(module, "EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1", None)
        if (type(units) is not tuple or any(type(row) is not tuple or len(row) != 2
                or type(row[0]) is not str or type(row[1]) is not str
                or ROUTE_UNITS.get(row[0]) != row[1] for row in units)
                or len(dict(units)) != len(units) or "GENERIC_EXECUTION" not in dict(units)):
            raise ValueError("unsupported native actual-work route/unit handshake")
        return "GENERIC_EXECUTION"
    raise TypeError("native actual-work request owner type mismatch")


@dataclass(frozen=True, slots=True)
class NativeWorkPlan:
    capsule: object
    batch_type: type
    expected: tuple[ExpectedWorkRow, ...]

    def read(self):
        batch = self.capsule.snapshot()
        if type(batch) is not self.batch_type:
            raise TypeError("native actual-work terminal owner type mismatch")
        return NativeWorkBatch.parse(batch.as_dict(), self.expected)


def prepare_native_work(receiver, *, entries=None, allow_unavailable_route=False):
    """Inspect only the module already loaded by the qualified execution route."""
    if type(allow_unavailable_route) is not bool:
        raise TypeError("explicit unavailable-route policy required")
    module = sys.modules.get("_quantbt_native")
    marker = _MISSING if module is None else getattr(module, "EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION", _MISSING)
    if marker is _MISSING:
        return None
    if type(marker) is not int or marker != 1:
        raise ValueError("unsupported native actual-work capture schema version")
    capsule_type = _class(module, "NativeActualWorkCaptureCore")
    batch_type = _class(module, "NativeActualWorkBatchCore")
    if not callable(getattr(capsule_type, "snapshot", None)) or not callable(getattr(batch_type, "as_dict", None)):
        raise TypeError("native actual-work capability lacks terminal snapshot/dictionary methods")
    scenario_type = getattr(module, "NativePackageScenarioBatchCore", None)
    if entries is None and isinstance(scenario_type, type) and type(receiver) is scenario_type:
        fingerprints = scenario_request_fingerprints(receiver)
        if fingerprints is None:
            return None
        expected = tuple(ExpectedWorkRow(i, fingerprint, "GENERIC_EXECUTION", scenario_id=i)
                         for i, fingerprint in enumerate(fingerprints))
    elif entries is None:
        route = _route(module, receiver)
        if route is None:
            if allow_unavailable_route:
                return None
            raise TypeError("direct actual-work bridge requires a qualified target owner or extended route handshake")
        expected = (ExpectedWorkRow(0, receiver.fingerprint, route),)
    else:
        if type(receiver) is not _class(module, "NativePreparedEvaluationRuntimeCore"):
            raise TypeError("native actual-work prepared runtime owner type mismatch")
        if type(entries) is not tuple or not 1 <= len(entries) <= 65_536:
            raise ValueError("bounded immutable prepared actual-work roster required")
        runtime_id = _uint(receiver.runtime_id, "runtime ID")
        generation = _uint(receiver.generation, "runtime generation")
        binding_type = _class(module, "NativePreparedEvaluationBindingCore")
        rows = []
        for ordinal, entry in enumerate(entries):
            binding, core = entry.native_binding, entry.request.core
            if type(binding) is not binding_type:
                raise TypeError("native actual-work prepared binding owner type mismatch")
            route = _route(module, core)
            values = (runtime_id, generation,
                _uint(entry.candidate_id, "candidate ID"),
                _uint(entry.fold_id, "fold ID", maximum=(1 << 32) - 1),
                _uint(entry.scenario_id, "scenario ID", maximum=(1 << 32) - 1))
            names = ("runtime_id", "runtime_generation", "candidate_id", "fold_id", "scenario_id")
            if any(type(getattr(binding, name)) is not int or getattr(binding, name) != value
                   for name, value in zip(names, values, strict=True)):
                raise ValueError("native actual-work binding/runtime identity mismatch")
            fingerprint = core.fingerprint
            if type(binding.request_fingerprint) is not str or binding.request_fingerprint != fingerprint:
                raise ValueError("native actual-work binding/request fingerprint mismatch")
            rows.append(ExpectedWorkRow(ordinal, fingerprint, route, *values))
        expected = tuple(rows)
    capsule = capsule_type(max_rows=len(expected))
    if (type(capsule) is not capsule_type or type(capsule.max_rows) is not int or capsule.max_rows != len(expected)
            or not callable(getattr(capsule, "snapshot", None))):
        raise TypeError("native actual-work fresh capsule capacity mismatch")
    return NativeWorkPlan(capsule, batch_type, expected)


def scenario_request_fingerprints(receiver):
    """Read an explicitly supported immutable native scenario roster, not score rows."""
    module = sys.modules.get("_quantbt_native")
    marker = _MISSING if module is None else getattr(module, "PACKAGE_SCENARIO_ACTUAL_WORK_SCHEMA_VERSION", _MISSING)
    if marker is _MISSING:
        return None
    if type(marker) is not int or marker != 1:
        raise ValueError("unsupported native package scenario actual-work schema version")
    capture_marker = getattr(module, "EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION", None)
    units = getattr(module, "EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1", None)
    if (type(capture_marker) is not int or capture_marker != 1 or type(units) is not tuple
            or any(type(row) is not tuple or len(row) != 2 or type(row[0]) is not str
                   or type(row[1]) is not str or ROUTE_UNITS.get(row[0]) != row[1] for row in units)
            or len(dict(units)) != len(units) or "GENERIC_EXECUTION" not in dict(units)):
        raise ValueError("native package scenario requires the shared route/unit capture contract")
    if type(receiver) is not _class(module, "NativePackageScenarioBatchCore"):
        raise TypeError("native package scenario owner type mismatch")
    count, raw = receiver.scenario_count, receiver.request_fingerprints
    if type(count) is not int or not 1 <= count <= 65_536 or type(raw) not in (tuple, list) or len(raw) != count:
        raise ValueError("bounded complete native package scenario fingerprint roster required")
    fingerprints = tuple(raw)
    for i, fingerprint in enumerate(fingerprints):
        ExpectedWorkRow(i, fingerprint, "GENERIC_EXECUTION", scenario_id=i)
    return fingerprints


def check_output_rows(batch, rows):
    """Cross-check actual returned row order, never use it to infer work counts."""
    if batch.call_status != "COMPLETE":
        raise ValueError("returned score rows require a completed native call")
    mapped = {row.output_ordinal: (row.candidate_id, row.fold_id, row.scenario_id)
              for row in batch.rows if row.output_ordinal is not None}
    if len(mapped) != len(rows) or any(mapped.get(i) != row[:3] for i, row in enumerate(rows)):
        raise ValueError("returned score rows disagree with native output mapping")
