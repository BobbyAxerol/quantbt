"""Validation of the bounded retained producer profile for regime mechanisms."""

from math import isfinite

from .apf.errors import ResourceLimit
from .regime_catalog import _is_sha256


SCHEMA = "quantbt.ri.mechanism_evidence.v1"
PROFILE = "SYNTHETIC_COMPLETED_ACCOUNT_V1"
NATIVE_CLOSE_PROFILE = "NATIVE_MODELED_CLOSE_INGRESS_V1"
EXECUTION_PROFILES = {"synthetic": PROFILE, "native_modeled_close_ingress": NATIVE_CLOSE_PROFILE}
TABLES = {
    "opportunities": ("observed_ns", "expires_ns"),
    "attempts": ("opportunity_id", "time_ns", "disposition"),
    "fills": ("attempt_id", "time_ns"),
    "exposure": ("start_ns", "end_ns", "active"),
    "costs": ("time_ns", "kind", "amount"),
    "gross": ("start_ns", "end_ns", "amount"),
}


def _keys(row, fields):
    if type(row) is not dict or row.keys() != set(fields):
        raise ValueError("unexpected mechanism evidence fields")


def _text(value):
    if type(value) is not str or not value.strip():
        raise ValueError("nonempty mechanism producer identity required")


def _clock(value):
    if type(value) is not int:
        raise ValueError("integer mechanism clock required")
    return value


def _money(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("finite signed mechanism amount required")


def _validate_row(name, row, start, end, ready):
    available = _clock(row["available_ns"])
    if name == "opportunities":
        time = _clock(row["observed_ns"])
        clock_ok = start <= time < end and time < _clock(row["expires_ns"])
    elif name in ("exposure", "gross"):
        time = _clock(row["end_ns"])
        clock_ok = start <= _clock(row["start_ns"]) < time <= end
    else:
        time = _clock(row["time_ns"])
        clock_ok = start < time <= end if name == "costs" else start <= time <= end
    if not clock_ok or not time <= available <= ready:
        raise ValueError(f"{name} fact outside its economic or publication clock")
    if name == "exposure" and type(row["active"]) is not bool:
        raise ValueError("realized exposure interval must explicitly declare activity")
    if name in ("costs", "gross"):
        _money(row["amount"])
    if name == "costs" and row["kind"] not in ("FEE", "CARRY"):
        raise ValueError("unsupported economic recognition component")
    if name == "attempts" and row["disposition"] not in ("ADMITTED", "REJECTED"):
        raise ValueError("unsupported opportunity attempt disposition")


def validate_mechanism_evidence(evidence, *, binding, witness, budget, limits, profile=PROFILE):
    fields = ("schema", "profile", "binding", "producer", "roster", "tables")
    _keys(evidence, fields + ("native",) if profile == NATIVE_CLOSE_PROFILE else fields)
    if (evidence["schema"], evidence["profile"]) != (SCHEMA, profile):
        raise ValueError("unsupported mechanism producer profile")
    if evidence["binding"] != binding:
        raise ValueError("mechanism evidence does not bind the exact account and regime axis")
    if profile == NATIVE_CLOSE_PROFILE:
        native = evidence["native"]
        fields = ("trace_id", "registration_id", "clock_contract")
        _keys(native, fields + ("transition_fills",) if "transition_fills" in native else fields)
        if (not _is_sha256(native["trace_id"]) or not _is_sha256(native["registration_id"])
                or native["clock_contract"] != "event_lifecycle_v5_close_chronological"):
            raise ValueError("original native trace, clock and registration required")
    if (witness.role, witness.start_ns, witness.end_ns) != ("development", *limits):
        raise PermissionError("mechanism evidence must cover the exact development account interval")
    producer = evidence["producer"]
    _keys(producer, ("id", "definition_revision", "denominator", "exposure_measure"))
    _text(producer["id"])
    _text(producer["definition_revision"])
    if producer["denominator"] not in ("ENVIRONMENT_ELIGIBLE", "POLICY_ELIGIBLE"):
        raise ValueError("declared eligible opportunity denominator required")
    if producer["exposure_measure"] != "ACTUAL_OPEN_POSITION":
        raise ValueError("unsupported realized exposure measure")
    roster, tables = evidence["roster"], evidence["tables"]
    _keys(roster, TABLES)
    _keys(tables, TABLES)
    size = 0
    for name, fields in TABLES.items():
        rows, expected = tables[name], roster[name]
        if rows is None and expected is None:
            continue
        if type(rows) is not list or type(expected) is not list:
            raise ValueError("mechanism coverage must distinguish missing from a complete roster")
        size += len(rows) + len(expected)
        if size > budget.max_rows:
            raise ResourceLimit("mechanism evidence row budget exceeded")
        ids = []
        for row in rows:
            _keys(row, ("id", "available_ns", *fields))
            _text(row["id"])
            ids.append(row["id"])
            _validate_row(name, row, *limits, witness.ready_ns)
        if ids != expected or len(set(ids)) != len(ids):
            raise ValueError(f"{name} rows differ from the exact producer roster")
    return tables
