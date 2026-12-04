"""Development-fitted, two-bin descriptive comparisons on a matched period grid."""

from bisect import bisect_left
from dataclasses import dataclass
from math import fsum
from statistics import median

from .apf.contracts import integer, number, text
from .apf.errors import EvidenceError, ResourceLimit
from .regime_percentile import RegimeScoreV1


@dataclass(frozen=True, slots=True)
class RegimeFeatureBinsV1:
    basis_id: str
    training: tuple[RegimeScoreV1, ...]
    fit_cutoff_ns: int
    maximum_age_ns: int
    minimum_per_bin: int

    def __post_init__(self):
        text(self.basis_id, "feature basis")
        integer(self.fit_cutoff_ns, "feature fit cutoff")
        integer(self.maximum_age_ns, "maximum feature age", minimum=1)
        integer(self.minimum_per_bin, "minimum paired count per feature bin", minimum=1)
        if type(self.training) is not tuple or any(type(row) is not RegimeScoreV1 for row in self.training):
            raise TypeError("immutable development feature observations required")
        if any(row.basis_id != self.basis_id or row.available_ns > self.fit_cutoff_ns
               or row.source.role not in ("development", "diagnostic_development") for row in self.training):
            raise EvidenceError("feature fit must use eligible, same-basis development observations")
        if len({row.end_ns for row in self.training}) != len(self.training):
            raise EvidenceError("distinct retained feature fit observations required")

    def describe(self, evaluation, paired, access, budget, *, publication_ns):
        if type(evaluation) is not list:
            raise EvidenceError("explicit retained evaluation features required")
        if len(self.training) + len(evaluation) > budget.max_rows:
            raise ResourceLimit("feature bin sample budget exceeded")
        if self.fit_cutoff_ns >= paired[0]["start_ns"] or self.fit_cutoff_ns > access.cutoff_ns:
            raise PermissionError("development bin fit must precede the paired evaluation window")
        for row in self.training:
            access.require(row.source)
        values = [row.value for row in self.training if row.value is not None]
        eligible_count = len(values)
        if len(values) < 3:
            return dict(status="UNAVAILABLE", reason="INSUFFICIENT_DEVELOPMENT_FEATURE_SUPPORT")
        low, split, high = min(values), median(values), max(values)
        if not low < split < high:
            return dict(status="UNAVAILABLE", reason="DEGENERATE_DEVELOPMENT_FEATURE_BINS")
        observed, times, ids = [], [], set()
        for row in evaluation:
            if type(row) is not dict or set(row) != {"id", "basis_id", "effective_ns", "available_ns", "value"}:
                raise EvidenceError("invalid retained evaluation feature")
            identifier = text(row["id"], "feature revision ID")
            effective = integer(row["effective_ns"], "feature effective time")
            available = integer(row["available_ns"], "feature available time")
            number(row["value"], "evaluation feature", nullable=True)
            if (row["basis_id"] != self.basis_id or identifier in ids or not effective <= available <= publication_ns
                    or (times and available <= times[-1]) or (observed and effective <= observed[-1]["effective_ns"])):
                raise EvidenceError("ordered distinct evaluation features on their original basis required")
            observed.append(row)
            times.append(available)
            ids.add(identifier)
        groups = {key: [] for key in ("LOW", "HIGH", "OUT_OF_RANGE", "STALE", "MISSING")}
        records = []
        for period in paired:
            opening = period["start_ns"]
            index = bisect_left(times, opening)-1
            row = observed[index] if index >= 0 else None
            value = row["value"] if row is not None else None
            if value is None:
                label = "MISSING"
            elif opening-row["effective_ns"] >= self.maximum_age_ns:
                label = "STALE"
            elif not low <= value <= high:
                label = "OUT_OF_RANGE"
            else:
                label = "LOW" if value < split else "HIGH"
            delta = period["difference"]
            if delta is not None:
                groups[label].append(delta)
            records.append(dict(start_ns=opening, feature_id=row["id"] if row else None,
                                feature_value=value, bin=label, paired_return_difference=delta))
        summary = {}
        for key, values in groups.items():
            supported = key in ("LOW", "HIGH") and len(values) >= self.minimum_per_bin
            summary[key] = dict(count=len(values), mean_difference=fsum(values)/len(values) if supported else None,
                                status="OBSERVED" if supported else
                                "INSUFFICIENT_PAIRED_SUPPORT" if key in ("LOW", "HIGH") else key)
        return dict(status="DESCRIPTIVE_BINS", basis_id=self.basis_id, fit_cutoff_ns=self.fit_cutoff_ns,
                    fit_rule="DEVELOPMENT_MEDIAN", fit_observations=len(self.training), fit_eligible=eligible_count,
                    boundaries=[low, split, high], groups=summary, periods=records)
