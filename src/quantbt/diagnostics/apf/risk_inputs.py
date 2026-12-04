"""Strict detached risk rows and bounded observation/availability lookup."""
from bisect import bisect_right
from math import isfinite

from .contracts import integer, sha, text
from .errors import EvidenceConflict, EvidenceError, ResourceLimit
from .risk_contracts import validate_policy

_COMMON = {"schema", "time_ns", "available_at_ns", "scope_id", "currency", "source_id", "revision"}
_FIELDS = {"capital": _COMMON | {"capital"},
           "exposure": _COMMON | {"gross_notional", "measure_id", "sizing_policy_digest"}}
_SCHEMAS = {"capital": "quantbt.apf.capital_risk_observation.v1",
            "exposure": "quantbt.apf.gross_exposure_observation.v1"}


def _finite(value, name):
    try:
        valid = type(value) in (int, float) and isfinite(value)
    except OverflowError:
        valid = False
    if not valid:
        raise EvidenceError("finite nonboolean risk " + name + " required")


def _rows(bundle, name):
    manifest = bundle.manifest.record.data
    rows = bundle.record.data["tables"].get(name, [])
    revisions = {r["source_id"]: r for r in manifest["source_revisions"]}
    clocks = set()
    for row in rows:
        if set(row) != _FIELDS[name] or row["schema"] != _SCHEMAS[name]:
            raise EvidenceError("exact versioned risk " + name + " row required")
        integer(row["time_ns"], "risk observation time")
        integer(row["available_at_ns"], "risk availability time")
        if row["available_at_ns"] < row["time_ns"]:
            raise EvidenceError("risk availability precedes observation")
        clock = (row["time_ns"], row["available_at_ns"])
        if clock in clocks:
            raise EvidenceConflict("duplicate risk observation/availability clock")
        clocks.add(clock)
        for field in ("scope_id", "currency", "source_id", "revision"):
            text(row[field], "risk " + field)
        if row["scope_id"] != manifest["scope"]["scope_id"]:
            raise EvidenceError("risk scope must match exact manifest scope")
        source = revisions.get(row["source_id"])
        if source is None or source["kind"] != "capital" or source["revision"] != row["revision"]:
            raise EvidenceError("risk row requires declared capital-source revision")
        amount = "capital" if name == "capital" else "gross_notional"
        _finite(row[amount], amount)
        if name == "exposure":
            if row[amount] < 0:
                raise EvidenceError("gross notional must be nonnegative")
            text(row["measure_id"], "risk measure id")
            sha(row["sizing_policy_digest"])
    return rows


def validate_risk_inputs(bundles, policy):
    """Run before normalization/cache mutation, including rows beyond cutoff."""
    validate_policy(policy)
    tables = [b.record.data["tables"] for b in bundles]
    inputs = sum(len(t.get(name, ())) for t in tables for name in ("capital", "exposure"))
    intervals = [max(0, len(t["economic_path"]) - 1) for t in tables]
    # Conservative row cardinalities include each run and every possible pair.
    upper = (inputs + len(bundles) + len(bundles)*(len(bundles)-1)//2 + sum(intervals)
             + sum(min(a, b) for i, a in enumerate(intervals) for b in intervals[i+1:]))
    if upper > policy.maximum_rows:
        raise ResourceLimit("risk input/observation/pair row budget exceeded; no truncation")
    return [dict(capital=_rows(b, "capital"), exposure=_rows(b, "exposure")) for b in bundles]


class ObservationIndex:
    """Two-clock prefix maximum; no scan of future observations per interval."""
    def __init__(self, rows):
        ordered = sorted(rows, key=lambda row: row["available_at_ns"])
        self.available = [row["available_at_ns"] for row in ordered]
        self.prefix = []
        best = None
        for row in ordered:
            if best is None or (row["time_ns"], row["available_at_ns"]) > (best["time_ns"], best["available_at_ns"]):
                best = row
            self.prefix.append(best)

    def at(self, start, asof):
        index = bisect_right(self.available, min(start, asof)) - 1
        return self.prefix[index] if index >= 0 else None
