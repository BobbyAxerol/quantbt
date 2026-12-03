"""Opt-in qualified point prices for the existing static native risk owner."""

from dataclasses import dataclass

from .bundle import QualifiedMiniBundle, _instant
from .data import DataIntervalV1, DataRequirementV1, _check, _integer


MINUTE_NS = 60_000_000_000
# Native carry reserves the upper event ID space for internally generated work.
MAX_EXTERNAL_EVENT_ID = (1 << 58) - 1
_ROLES = {"mark": ("mark_price", "quote_per_base"), "fx": ("conversion", "report_per_quote")}


@dataclass(frozen=True, slots=True, kw_only=True)
class PointRiskSourceBindingV1:
    """Map a qualified mark to a native instrument or FX to a settlement currency."""

    requirement: DataRequirementV1
    native_id: int
    source_id: int
    first_event_id: int
    first_revision: int

    def __post_init__(self):
        requirement = self.requirement
        _check(type(requirement) is DataRequirementV1, "POINT_RISK_ROLE", "requirement",
               "expected an exact qualified point data requirement")
        _check(_ROLES.get(requirement.kind) == (requirement.role, requirement.unit)
               and requirement.clock_role == "financial_assessment" and requirement.representation == "point"
               and requirement.allowed_observations == ("synthetic",),
               "POINT_RISK_ROLE", "requirement", "expected a synthetic point mark or FX for financial assessment")
        _integer(self.native_id, "native_id", maximum=(1 << (32 if requirement.kind == "mark" else 16)) - 1)
        _integer(self.source_id, "source_id", minimum=1, maximum=MAX_EXTERNAL_EVENT_ID)
        _integer(self.first_event_id, "first_event_id", minimum=1, maximum=MAX_EXTERNAL_EVENT_ID)
        _integer(self.first_revision, "first_revision", maximum=(1 << 32) - 1)


@dataclass(frozen=True, slots=True, kw_only=True)
class PointRiskMarketInputsV1:
    """Use one mark per declared minute and optional independently timed FX points.

    The UTC interval defines marking times, independent of order and report
    schedules. The qualification interval of the source may differ. Event IDs
    and revisions are assigned over the complete declared interval before a
    native availability cutoff is applied. Opening state belongs to the
    audited financial request.
    """

    source: QualifiedMiniBundle
    clock_origin_ns: int
    risk_interval: DataIntervalV1
    bindings: tuple[PointRiskSourceBindingV1, ...]

    def __post_init__(self):
        _check(type(self.source) is QualifiedMiniBundle, "POINT_RISK_SOURCE", "source",
               "expected exact byte-owned qualified data")
        _instant(self.clock_origin_ns, "clock_origin_ns")
        _check(type(self.risk_interval) is DataIntervalV1, "POINT_RISK_GRID", "risk_interval",
               "expected an exact UTC half-open interval")
        span = self.risk_interval.end_ns - self.risk_interval.start_ns
        _check(self.clock_origin_ns <= self.risk_interval.start_ns and span % MINUTE_NS == 0,
               "POINT_RISK_GRID", "risk_interval", "require whole minutes beginning at or after the clock origin")
        _check(type(self.bindings) is tuple and 1 <= len(self.bindings) <= 2
               and all(type(binding) is PointRiskSourceBindingV1 for binding in self.bindings),
               "POINT_RISK_ROLE", "bindings", "expected one mark and optionally one FX point source")
        for binding in self.bindings:
            binding.__post_init__()
        kinds = {binding.requirement.kind for binding in self.bindings}
        sources = {binding.source_id for binding in self.bindings}
        _check("mark" in kinds and len(kinds) == len(sources) == len(self.bindings),
               "POINT_RISK_ROLE", "bindings", "mark and FX must use distinct source identities")


__all__ = ["PointRiskMarketInputsV1", "PointRiskSourceBindingV1"]
