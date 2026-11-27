"""Build an immutable Quick trend-efficiency tape from completed close bars."""

from collections import deque
from dataclasses import asdict, dataclass
from math import fsum

from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import EvidenceBudget, integer, number, text
from .apf.errors import ResourceLimit
from .quick_context import QuickContextV1, QuickStateV1


_AXIS = "trend_efficiency"
_PROVIDER = "quantbt.ri.quick_efficiency.v1"


@dataclass(frozen=True, slots=True)
class QuickCloseV1:
    """A delivered close and the registered witness covering its observation."""

    start_ns: int
    end_ns: int
    known_ns: int
    available_ns: int
    sequence: int
    close: float | None
    source: AccessWitness

    def __post_init__(self):
        for field in ("start_ns", "end_ns", "known_ns", "available_ns"):
            integer(getattr(self, field), field)
        integer(self.sequence, "close delivery sequence", minimum=0)
        if not self.start_ns < self.end_ns <= self.known_ns <= self.available_ns:
            raise ValueError("delivery requires a completed close with an explicit knowledge time")
        if self.close is not None and number(self.close, "close") <= 0:
            raise ValueError("trend efficiency requires positive closes or explicit missing values")
        if type(self.source) is not AccessWitness or not (
            self.source.start_ns <= self.start_ns < self.end_ns <= self.source.end_ns
            and self.source.ready_ns <= self.available_ns
        ):
            raise ValueError("close requires a registered witness covering the observation and ready at delivery")

    @property
    def delivery_key(self):
        return self.available_ns, self.sequence


@dataclass(frozen=True, slots=True)
class QuickEfficiencyRuleV1:
    frequency_ns: int
    lookback: int
    chop_at_or_below: float
    efficient_at_or_above: float
    max_age_ns: int

    def __post_init__(self):
        integer(self.frequency_ns, "bar frequency", minimum=1)
        integer(self.lookback, "efficiency lookback", minimum=1)
        integer(self.max_age_ns, "state age limit", minimum=1)
        low = number(self.chop_at_or_below, "chop threshold")
        high = number(self.efficient_at_or_above, "efficient threshold")
        if not 0 <= low < high <= 1:
            raise ValueError("require 0 <= chop threshold < efficient threshold <= 1")

    @property
    def identity(self):
        return digest(dict(provider=_PROVIDER, rule=asdict(self)))


@dataclass(frozen=True, slots=True)
class QuickEfficiencyTapeV1:
    context: QuickContextV1
    audit: Record


def _classify(window, rule):
    if len(window) < rule.lookback + 1:
        return "UNKNOWN", "WARMUP", None

    values = [float(bar.close) for bar, _ in window]
    changes = [abs(right - left) for left, right in zip(values, values[1:])]
    distance = abs(values[-1] - values[0])
    try:
        path = fsum(changes)
    except OverflowError:
        scale = max(changes)
        path = fsum(change / scale for change in changes)
        distance /= scale
    if path == 0:
        return "UNKNOWN", "FLAT_UNDEFINED", None
    score = min(1., distance / path)
    if score <= rule.chop_at_or_below:
        return "CHOP_LIKE", "VALID", score
    if score >= rule.efficient_at_or_above:
        return "EFFICIENT", "VALID", score
    return "MIXED_EFFICIENCY", "VALID", score


def build_quick_efficiency_tape(*, scope_id, bars, rule, rule_access, access, budget=None):
    """Materialize the authorized delivered prefix, without fit or causal backfill."""
    text(scope_id, "state scope")
    if (type(rule) is not QuickEfficiencyRuleV1 or type(rule_access) is not AccessWitness
            or type(access) is not AccessPolicy):
        raise TypeError("Quick requires an exact efficiency rule, rule witness and access policy")
    if type(bars) is not tuple or any(type(bar) is not QuickCloseV1 for bar in bars):
        raise TypeError("immutable tuple of QuickCloseV1 observations required")
    if budget is None:
        budget = EvidenceBudget()
    if type(budget) is not EvidenceBudget:
        raise TypeError("typed EvidenceBudget required")
    if len(bars) > budget.max_rows or rule.lookback >= budget.max_rows:
        raise ResourceLimit("Quick closes or configured lookback exceed the evidence row budget")
    if access.purpose == "selection":
        raise PermissionError("Quick efficiency tape is descriptive")
    if rule_access.manifest_id != rule.identity:
        raise PermissionError("rule witness must bind the exact frozen efficiency configuration")
    access.require(rule_access)

    window = deque(maxlen=rule.lookback + 1)
    previous = None
    publications, audit_rows = [], []
    rule_id = rule.identity
    grants = {rule_access.manifest_id: rule_access}
    for bar in bars:
        if bar.end_ns - bar.start_ns != rule.frequency_ns:
            raise ValueError("close interval differs from the declared frequency")
        gap = previous is not None and previous.end_ns != bar.start_ns
        if previous is not None and (
            bar.start_ns < previous.end_ns or bar.delivery_key <= previous.delivery_key
            or (bar.start_ns - previous.end_ns) % rule.frequency_ns
        ):
            raise ValueError("close grid and delivery order must be unambiguous")
        prior, previous = previous, bar
        if bar.available_ns > access.cutoff_ns:
            continue

        existing = grants.setdefault(bar.source.manifest_id, bar.source)
        if existing != bar.source:
            raise PermissionError("conflicting access witnesses for one registered close source")
        access.require(bar.source)
        close_id = digest(asdict(bar))
        expiry = bar.end_ns + rule.max_age_ns
        expired = expiry <= bar.available_ns
        if gap or bar.close is None or expired:
            window.clear()
        if bar.close is not None and not expired:
            window.append((bar, close_id))
        if bar.available_ns < rule_access.ready_ns:
            continue

        if bar.close is None:
            label, reason, score = "UNKNOWN", "MISSING_CLOSE", None
        elif expired:
            label, reason, score = "UNKNOWN", "EXPIRED_BEFORE_DELIVERY", None
        elif gap:
            label, reason, score = "UNKNOWN", "GAP_RESET", None
        else:
            label, reason, score = _classify(window, rule)
        inputs = tuple(window) or ((bar, close_id),)
        sources = (included.source for included, _ in inputs)
        gap_source = (prior.source,) if reason == "GAP_RESET" else ()
        dependencies = tuple(dict.fromkeys((rule_access, *sources, *gap_source)))
        revision = digest(dict(rule=rule_id, reason=reason, closes=[identity for _, identity in inputs]))
        row = QuickStateV1(bar.start_ns, bar.end_ns, bar.known_ns, bar.available_ns,
                           bar.sequence, expiry, revision, label, rule_access.role, dependencies)
        publications.append(row)
        audit_rows.append(dict(close_id=close_id, close=bar.close, reason=reason,
                               efficiency_ratio=score, window_rows=len(window)))

    context = QuickContextV1(_AXIS, scope_id, tuple(publications))
    for row, audit in zip(context.observations, audit_rows, strict=True):
        audit["state_ref"] = context.witness(row).manifest_id
    audit = Record.of(dict(schema=_PROVIDER, axis_id=_AXIS, scope_id=scope_id,
                           rule=asdict(rule), rule_id=rule_id, cutoff_ns=access.cutoff_ns,
                           capability="IMMUTABLE_TAPE", observations=audit_rows))
    if len(audit.payload.encode("utf-8")) > budget.max_total_bytes:
        raise ResourceLimit("Quick efficiency audit exceeds the evidence byte budget")
    return QuickEfficiencyTapeV1(context, audit)
