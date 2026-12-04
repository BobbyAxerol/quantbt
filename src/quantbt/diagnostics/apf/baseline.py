"""Read-only baseline identity guards, not an allocator or contribution model."""
from dataclasses import dataclass

from quantbt.mode5.dossier.records import Record

from .contracts import EvidenceBundle, RunKey, integer, number, sha, text
from .errors import EvidenceError


@dataclass(frozen=True)
class PortfolioBaseline:
    record: Record

    def __post_init__(self):
        if not isinstance(self.record, Record):
            raise EvidenceError("immutable baseline Record required")
        d = self.record.data
        if set(d) != {"schema", "baseline_id", "revision", "available_at_ns", "scope_id", "capital_source_digest", "constituents"} or d["schema"] != "quantbt.apf_baseline.v1":
            raise EvidenceError("exact read-only baseline snapshot required")
        for field in ("baseline_id", "revision", "scope_id"):
            text(d[field])
        integer(d["available_at_ns"])
        sha(d["capital_source_digest"])
        if type(d["constituents"]) is not list:
            raise EvidenceError("explicit constituent inventory required")
        seen = set()
        for row in d["constituents"]:
            if set(row) != {"run_key", "alpha_family_id", "allocated_capital"}:
                raise EvidenceError("explicit constituent identity and economic capital required")
            key = RunKey(**row["run_key"])
            text(row["alpha_family_id"])
            if key in seen or number(row["allocated_capital"]) < 0:
                raise EvidenceError("distinct constituents and nonnegative capital required")
            seen.add(key)

    @classmethod
    def from_dict(cls, data):
        return cls(Record.of(data))


def baseline_guard(baseline, candidate, bundles, plan, action):
    if baseline is None:
        if candidate is not None or action is not None:
            raise EvidenceError("candidate/action requires an explicit baseline snapshot")
        return dict(status="NOT_REQUESTED", contribution="NOT_RUN_Q12114")
    if not isinstance(baseline, PortfolioBaseline) or not isinstance(candidate, RunKey):
        raise EvidenceError("typed baseline and exact candidate RunKey required")
    data = baseline.record.data
    if data["available_at_ns"] > plan.asof_ns:
        raise EvidenceError("baseline snapshot is not available at cutoff")
    matches = [b for b in bundles if isinstance(b, EvidenceBundle) and b.manifest.key == candidate]
    if len(matches) != 1:
        raise EvidenceError("candidate must be in the exact qualified run set")
    family = matches[0].manifest.record.data["alpha"]["family_id"]
    present = any(row["run_key"] == matches[0].manifest.record.data["key"] or row["alpha_family_id"] == family
                  for row in data["constituents"])
    allowed = {"replace_current_version", "incremental_weight_change"}
    if action is not None and action not in allowed | {"new_candidate"}:
        raise EvidenceError("explicit supported candidate insertion/update action required")
    return dict(status="ACTION_REQUIRED" if present and action not in allowed else "IDENTITY_QUALIFIED_ONLY",
        baseline=baseline.record.data, baseline_id=baseline.record.identity,
        candidate=matches[0].manifest.record.data["key"], already_constituent=present, action=action,
        reason="EXPLICIT_REPLACE_OR_UPDATE_REQUIRED" if present and action not in allowed else None,
        contribution="NOT_RUN_Q12114_NO_ALLOCATION_MUTATION")
