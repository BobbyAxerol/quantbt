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


class _PriorScores:
    """Index valid scores by effective time and skip undelivered ranges."""

    def __init__(self, pinned):
        self.rows = [entry for entry in pinned if entry[0].value is not None]
        self.ends = [row.end_ns for row, _ in self.rows]
        self.width = 1 << (max(1, len(self.rows)) - 1).bit_length()
        self.delivery_bounds = [None] * (2 * self.width)
        for index, (row, _) in enumerate(self.rows, self.width):
            self.delivery_bounds[index] = (row.delivery_key, row.delivery_key)
        for index in range(self.width - 1, 0, -1):
            left, right = self.delivery_bounds[2 * index:2 * index + 2]
            self.delivery_bounds[index] = left if right is None else (
                min(left[0], right[0]), max(left[1], right[1]),
            )

    def delivered_before(self, row, lookback_ns):
        first = bisect_left(self.ends, row.end_ns - lookback_ns)
        stop = bisect_left(self.ends, row.end_ns, first)
        if first < stop:
            yield from self._range(1, 0, self.width, first, stop, row.delivery_key)

    def _range(self, node, start, end, first, stop, delivery):
        bounds = self.delivery_bounds[node]
        if start >= stop or end <= first or bounds is None or bounds[0] >= delivery:
            return
        if bounds[1] < delivery:
            for index in range(max(start, first), min(end, stop)):
                yield self.rows[index]
            return
        middle = (start + end) // 2
        yield from self._range(2 * node, start, middle, first, stop, delivery)
        yield from self._range(2 * node + 1, middle, end, first, stop, delivery)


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
    # Each emitted row retains the source, state and revision SHA-256 digests.
    emitted_rows = sum(row.available_ns >= rule_witness.ready_ns for row in eligible)
    remaining_bytes = budget.max_total_bytes - 3 * 64 * emitted_rows
    if remaining_bytes < 0:
        raise ResourceLimit("percentile tape and audit exceed the evidence byte budget")

    witnesses = {rule_witness.manifest_id: rule_witness}
    for row in eligible:
        if witnesses.setdefault(row.source.manifest_id, row.source) != row.source:
            raise PermissionError("score sources carry contradictory access witnesses")
        access.require(row.source)
    pinned = [(row, digest(asdict(row))) for row in eligible]
    prior_scores = _PriorScores(pinned)
    lookback_ns = rule.window_periods * rule.frequency_ns
    emissions = []
    for row, input_id in pinned:
        if row.available_ns < rule_witness.ready_ns:
            continue
        history = []
        for entry in prior_scores.delivered_before(row, lookback_ns):
            remaining_bytes -= 64
            if remaining_bytes < 0:
                raise ResourceLimit("percentile window references exceed the evidence byte budget")
            history.append(entry)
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
    sealed_tape = tape.seal()
    audit = Record.of(dict(schema=_SCHEMA, scope_id=scope_id, rule=asdict(rule), rule_id=rule.identity,
                           tape_id=sealed_tape.identity, cutoff_ns=access.cutoff_ns, observations=audit_rows))
    if len(audit.payload.encode()) + len(sealed_tape.payload.encode()) > budget.max_total_bytes:
        raise ResourceLimit("percentile tape and audit exceed the evidence byte budget")
    return tape, audit
