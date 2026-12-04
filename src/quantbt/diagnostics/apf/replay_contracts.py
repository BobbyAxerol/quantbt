"""Read-only joint-account comparison identities, not an execution permission."""
from dataclasses import asdict, dataclass

from quantbt.mode5.diagnostics.identity import digest

from .contracts import RunKey, integer, number, sha, text
from .errors import EvidenceError


@dataclass(frozen=True)
class APFJointReplayPlan:
    comparison_id: str
    cases: tuple[str, ...]
    contrasts: tuple[tuple[str, str, str], ...]
    aliases: tuple[tuple[str, str], ...]
    initial_capital: float
    capital_currency: str
    risk_numeraire: str
    registered_at_ns: int
    evidence_role: str = "retrospective"
    drawdown_basis: str = "period_endpoints_v1"
    capital_policy: str = "fixed_opening_no_external_flows_v1"

    def __post_init__(self):
        text(self.comparison_id)
        text(self.capital_currency)
        text(self.risk_numeraire)
        integer(self.registered_at_ns)
        if number(self.initial_capital) <= 0:
            raise EvidenceError("positive common opening capital required")
        if self.evidence_role not in {"retrospective", "strict_OOS", "holdout"}:
            raise EvidenceError("explicit comparison role required")
        if self.drawdown_basis != "period_endpoints_v1":
            raise EvidenceError("joint inference requires the explicit period-endpoint DD estimand")
        if self.capital_policy != "fixed_opening_no_external_flows_v1":
            raise EvidenceError("this common-capital contract does not admit external funding changes")
        if (type(self.cases) is not tuple or not 2 <= len(self.cases) <= 16
                or any(type(v) is not str or not v.strip() for v in self.cases)
                or len(set(self.cases)) != len(self.cases)):
            raise EvidenceError("bounded distinct immutable replay cases required")
        for rows, width in ((self.aliases, 2), (self.contrasts, 3)):
            if (type(rows) is not tuple or len(rows) > 16
                    or any(type(r) is not tuple or len(r) != width
                           or any(type(v) is not str or not v.strip() for v in r) for r in rows)):
                raise EvidenceError("bounded immutable named aliases/contrasts required")
        aliases = dict(self.aliases)
        if (len(aliases) != len(self.aliases) or set(aliases) & set(self.cases)
                or any(target not in self.cases for target in aliases.values())):
            raise EvidenceError("aliases must resolve directly to one unique replay, not a chain")
        names = set(self.cases) | set(aliases)
        if (not self.contrasts or len({r[0] for r in self.contrasts}) != len(self.contrasts)
                or any(a not in names or b not in names or self.resolve(a) == self.resolve(b)
                       for _, a, b in self.contrasts)):
            raise EvidenceError("distinct named nonidentity paired contrasts required")

    def resolve(self, name):
        return dict(self.aliases).get(name, name)

    @property
    def identity(self):
        return digest(asdict(self))


@dataclass(frozen=True)
class APFJointReplayCase:
    """Caller provenance binds a path; it is not independent matching proof.

    A manifest digest includes its table digest. The remaining identities must
    come from the preserved request/coordinator/receipt, not an inferred curve.
    """

    name: str
    run: RunKey
    manifest_digest: str
    request_digest: str
    opening_state_digest: str
    market_snapshot_digest: str
    coordinator_digest: str
    artifact_ref: str

    def __post_init__(self):
        text(self.name)
        text(self.artifact_ref)
        if not isinstance(self.run, RunKey):
            raise EvidenceError("exact replay RunKey required")
        for name in ("manifest_digest", "request_digest", "opening_state_digest",
                     "market_snapshot_digest", "coordinator_digest"):
            sha(getattr(self, name))


__all__ = ["APFJointReplayPlan", "APFJointReplayCase"]
