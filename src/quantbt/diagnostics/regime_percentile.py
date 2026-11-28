"""Past-only relative-state emissions over one registered score basis."""

from bisect import bisect_left
from dataclasses import asdict, dataclass

from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import EvidenceBudget, integer, number, text
from .apf.errors import ResourceLimit
from .quick_context import QuickContextV1, QuickStateV1
from .regime_axis import RegimeAxisTapeV1


_SCHEMA = "quantbt.ri.prior_percentile.v1"


@dataclass(frozen=True, slots=True)
class RegimePercentileRuleV1:
    axis_id: str
    basis_id: str
    frequency_ns: int
    window_periods: int
    min_valid: int
    lower: float
    upper: float
    max_age_ns: int

    def __post_init__(self):
        text(self.axis_id, "axis")
        text(self.basis_id, "score basis")
        for field in ("frequency_ns", "window_periods", "min_valid", "max_age_ns"):
            integer(getattr(self, field), field, minimum=1)
        if self.min_valid > self.window_periods:
            raise ValueError("minimum support must fit the declared lookback")
        if not 0 <= number(self.lower, "lower quantile") < number(self.upper, "upper quantile") <= 1:
            raise ValueError("ordered percentile bounds in [0, 1] required")

    @property
    def identity(self):
        return digest(dict(schema=_SCHEMA, **asdict(self)))


@dataclass(frozen=True, slots=True)
class RegimeScoreV1:
    basis_id: str
    start_ns: int
    end_ns: int
    known_ns: int
    available_ns: int
    sequence: int
    value: float | None
    source: AccessWitness

    def __post_init__(self):
        text(self.basis_id, "score basis")
        for field in ("start_ns", "end_ns", "known_ns", "available_ns"):
            integer(getattr(self, field), field)
        integer(self.sequence, "delivery sequence", minimum=0)
        number(self.value, "raw score", nullable=True)
        if not self.start_ns < self.end_ns <= self.known_ns <= self.available_ns:
            raise ValueError("completed score with ordered effective and publication clocks required")
        if type(self.source) is not AccessWitness or not (
                self.source.start_ns <= self.start_ns < self.end_ns <= self.source.end_ns
                and self.source.ready_ns <= self.available_ns):
            raise ValueError("score requires its registered source ready at delivery")

    @property
    def delivery_key(self):
        return self.available_ns, self.sequence


def _state(row, history, rule, expiry):
    if row.available_ns >= expiry:
        return "UNKNOWN", "SCORE_STALE_AT_DELIVERY", None
    if row.value is None:
        return "UNKNOWN", "SCORE_MISSING", None
    if len(history) < rule.min_valid:
        return "UNKNOWN", "INSUFFICIENT_PRIOR_SUPPORT", None
    lower = sum(previous.value < row.value for previous, _ in history)
    equal = sum(previous.value == row.value for previous, _ in history)
    rank = (lower + .5 * equal) / len(history)
    label = "LOW" if rank <= rule.lower else "HIGH" if rank >= rule.upper else "MID"
    return label, None, rank


def build_regime_percentile_tape(*, scope_id, scores, rule, rule_witness, access, budget=None):
    """Return the immutable axis tape and its separately sealed numeric audit."""
    if (type(rule) is not RegimePercentileRuleV1 or type(rule_witness) is not AccessWitness
            or type(access) is not AccessPolicy):
        raise TypeError("typed score rule, witness and access required")
    if type(scores) is not tuple or any(type(item) is not RegimeScoreV1 for item in scores):
        raise TypeError("immutable score observations required")
    if access.purpose != "diagnostic" or rule_witness.manifest_id != rule.identity:
        raise PermissionError("registered diagnostic percentile rule required")
    access.require(rule_witness)
    text(scope_id, "axis scope")
    budget = EvidenceBudget() if budget is None else budget
    if type(budget) is not EvidenceBudget:
        raise TypeError("typed evidence budget required")
    if len(scores) > budget.max_rows:
        raise ResourceLimit("score observations exceed the evidence row budget")

    eligible = sorted((row for row in scores if row.available_ns <= access.cutoff_ns),
                      key=lambda row: row.end_ns)
    ends = [row.end_ns for row in eligible]
    if len(set(ends)) != len(ends) or len({row.delivery_key for row in eligible}) != len(eligible):
        raise ValueError("one unambiguous score revision per effective window and delivery")
    if eligible and any(row.end_ns - row.start_ns != rule.frequency_ns or row.basis_id != rule.basis_id
                        or (row.end_ns - ends[0]) % rule.frequency_ns for row in eligible):
        raise ValueError("score interval, grid or basis differs from the registered rule")
    possible_refs = sum(min(index, rule.window_periods) for index in range(len(eligible)))
    if 64 * possible_refs > budget.max_total_bytes:
        raise ResourceLimit("percentile window references exceed the evidence byte budget")

    witnesses = {rule_witness.manifest_id: rule_witness}
    for row in eligible:
        if witnesses.setdefault(row.source.manifest_id, row.source) != row.source:
            raise PermissionError("score sources carry contradictory access witnesses")
        access.require(row.source)
    pinned = [(row, digest(asdict(row))) for row in eligible]
    emissions = []
    for index, (row, input_id) in enumerate(pinned):
        if row.available_ns < rule_witness.ready_ns:
            continue
        first = bisect_left(ends, row.end_ns - rule.window_periods * rule.frequency_ns, 0, index)
        history = [(old, ref) for old, ref in pinned[first:index]
                   if old.delivery_key < row.delivery_key and old.value is not None]
        expiry = row.end_ns + rule.max_age_ns
        label, reason, rank = _state(row, history, rule, expiry)
        refs = [ref for _, ref in history]
        audit = dict(source_score_id=input_id, value=row.value, prior_score_ids=refs,
                     prior_valid=len(refs), rank=rank, reason=reason, effective_end_ns=row.end_ns,
                     delivery_key=row.delivery_key)
        dependencies = tuple(dict.fromkeys((rule_witness, row.source, *(old.source for old, _ in history))))
        revision = digest(dict(rule=rule.identity, audit=audit))
        state = QuickStateV1(row.start_ns, row.end_ns, row.known_ns, row.available_ns,
                             row.sequence, expiry, revision, label, rule_witness.role, dependencies)
        emissions.append((state, audit))

    emissions.sort(key=lambda item: item[0].delivery_key)
    context = QuickContextV1(rule.axis_id, scope_id, tuple(state for state, _ in emissions))
    audit_rows = [audit | {"state_ref": context.witness(state).manifest_id} for state, audit in emissions]
    tape = RegimeAxisTapeV1(context, rule.identity, "ASOF_ELIGIBLE",
                           reasons=tuple(row["reason"] for row in audit_rows))
    audit = Record.of(dict(schema=_SCHEMA, scope_id=scope_id, rule=asdict(rule), rule_id=rule.identity,
                           tape_id=tape.identity, cutoff_ns=access.cutoff_ns, observations=audit_rows))
    if len(audit.payload.encode()) + len(tape.seal().payload.encode()) > budget.max_total_bytes:
        raise ResourceLimit("percentile tape and audit exceed the evidence byte budget")
    return tape, audit
