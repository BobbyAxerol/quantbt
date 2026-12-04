"""Explicit opt-in policy for declared pre-period gross-risk comparability."""
from dataclasses import asdict, dataclass, field

from quantbt.mode5.diagnostics.identity import digest

from .contracts import integer, text
from .errors import EvidenceError


@dataclass(frozen=True, slots=True, kw_only=True)
class APFRiskComparisonV1:
    maximum_age_ns: int
    measure_id: str = "gross_notional_v1"
    maximum_rows: int = 32768
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        validate_policy(self)

    @property
    def identity(self):
        validate_policy(self)
        return digest(asdict(self))


def validate_policy(policy):
    if type(policy) is not APFRiskComparisonV1:
        raise TypeError("exact APFRiskComparisonV1 required")
    if type(policy.schema_version) is not int or policy.schema_version != 1:
        raise EvidenceError("APFRiskComparisonV1 schema_version must be 1")
    integer(policy.maximum_age_ns, "risk maximum age", minimum=0)
    integer(policy.maximum_rows, "risk maximum rows", minimum=1)
    if policy.maximum_rows > 200000:
        raise EvidenceError("risk maximum rows exceeds 200000")
    text(policy.measure_id, "risk measure id")
    if len(policy.measure_id) > 128:
        raise EvidenceError("risk measure id exceeds 128 characters")
