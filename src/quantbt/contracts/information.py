"""Bounded, immutable signal vintages; not a feed, scheduler or financial owner."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal

from ._shared import canonical_json, content_digest, require_identifier, timestamp_ns
from .data import MAX_DATA_LAYERS, MAX_MINI_BYTES, MAX_MINI_ROWS, _Spec, _check, _decimal, _integer, _items


INFORMATION_KINDS = (
    "funding_rate", "fx", "greek", "borrow_rate", "borrow_capacity", "haircut", "ratio", "trigger_price",
    "bar_close",
)
INFORMATION_ACTORS = ("client", "exchange_native")


def _time(value, name):
    _check(type(value) is int, "INVALID_TIMESTAMP", name, "expected explicit integer UTC-ns")
    return timestamp_ns(value, name)


@dataclass(frozen=True, slots=True)
class InformationKeyV1(_Spec):
    instrument_id: str
    kind: str
    component: str
    role: str
    unit: str
    source_id: str
    basis_ref: str
    max_staleness_ns: int
    actors: tuple[str, ...] = INFORMATION_ACTORS
    clock_role: str = "strategy_information"
    allow_negative_borrow_rate: bool = False

    def __post_init__(self):
        for name in ("instrument_id", "kind", "component", "role", "unit", "source_id", "basis_ref", "clock_role"):
            require_identifier(getattr(self, name), name)
        _check(self.kind in INFORMATION_KINDS, "UNSUPPORTED_INFORMATION_KIND", "kind", "unknown information kind")
        _check(self.clock_role in ("strategy_information", "financial_assessment"),
               "INVALID_CLOCK_ROLE", "clock_role", "explicit strategy or assessment access required")
        _check(self.kind != "funding_rate" or self.role in ("estimate", "final"),
               "INVALID_INFORMATION_ROLE", "role", "funding estimate and final are separate streams")
        if self.kind == "trigger_price":
            _check(self.role in ("last", "mark", "index") and self.unit == "price_ticks",
                   "INVALID_INFORMATION_ROLE", "role", "trigger price requires last, mark or index in price ticks")
        if self.kind == "bar_close":
            _check(self.component == "close", "INVALID_INFORMATION_ROLE", "component",
                   "bar close requires the close component")
            _check(self.role == "parent_signal", "INVALID_INFORMATION_ROLE", "role",
                   "bar close requires a parent signal")
            _check(self.unit == "quote_per_base", "INVALID_INFORMATION_UNIT", "unit",
                   "bar close requires quote currency per base unit on the declared basis")
            _check(self.clock_role == "strategy_information", "INVALID_CLOCK_ROLE", "clock_role",
                   "bar close is strategy information")
        _integer(self.max_staleness_ns, "max_staleness_ns")
        actors = _items(self.actors, "actors", 2)
        _check(bool(actors) and len(set(actors)) == len(actors) and all(a in INFORMATION_ACTORS for a in actors),
               "INVALID_INFORMATION_ACTOR", "actors", "declare distinct supported audiences")
        _check(self.kind != "bar_close" or actors == ("client",),
               "INVALID_INFORMATION_ACTOR", "actors", "bar close requires the client audience")
        object.__setattr__(self, "actors", tuple(sorted(actors)))
        _check(type(self.allow_negative_borrow_rate) is bool and
               (not self.allow_negative_borrow_rate or self.kind == "borrow_rate"),
               "INVALID_RATE_POLICY", "allow_negative_borrow_rate", "signed borrow consent is kind-specific")


@dataclass(frozen=True, slots=True)
class InformationRevisionV1(_Spec):
    key: InformationKeyV1
    observation_id: str
    revision_id: str
    revision: int
    value: Decimal
    economic_ns: int
    effective_from_ns: int
    effective_to_ns: int
    known_ns: int
    available_ns: int
    received_ns: int | None
    supersedes: str | None = None
    fit_cutoff_ns: int | None = None
    fit_ready_ns: int | None = None
    activation_ns: int | None = None
    observation: str = "modeled"

    def __post_init__(self):
        _check(type(self.key) is InformationKeyV1, "INVALID_SCHEMA", "key", "expected exact InformationKeyV1")
        for name in ("observation_id", "revision_id"):
            require_identifier(getattr(self, name), name)
        if self.supersedes is not None:
            require_identifier(self.supersedes, "supersedes")
        _integer(self.revision, "revision", maximum=MAX_MINI_ROWS - 1)
        value = _decimal(self.value, "value")
        _check(self.key.kind != "fx" or value > 0, "INVALID_NUMBER", "value", "FX must be positive")
        if self.key.kind == "trigger_price":
            _check(0 < value <= (1 << 63) - 1 and value == value.to_integral_value(),
                   "INVALID_NUMBER", "value", "trigger price requires positive int64 price ticks")
        _check(self.key.kind != "bar_close" or value > 0,
               "INVALID_NUMBER", "value", "bar close requires a positive exact quote price")
        _check(self.key.kind != "borrow_capacity" or value >= 0, "INVALID_NUMBER", "value", "capacity cannot be negative")
        _check(self.key.kind != "haircut" or 0 <= value <= 1, "INVALID_NUMBER", "value", "haircut must be in [0,1]")
        _check(self.key.kind != "borrow_rate" or value >= 0 or self.key.allow_negative_borrow_rate,
               "NEGATIVE_BORROW_RATE", "value", "negative borrow rate requires explicit consent")
        object.__setattr__(self, "value", value)
        for name in ("economic_ns", "effective_from_ns", "effective_to_ns", "known_ns", "available_ns"):
            _time(getattr(self, name), name)
        for name in ("received_ns", "fit_cutoff_ns", "fit_ready_ns", "activation_ns"):
            if getattr(self, name) is not None:
                _time(getattr(self, name), name)
        _check(self.effective_from_ns < self.effective_to_ns and self.economic_ns <= self.known_ns <= self.available_ns,
               "INVALID_INFORMATION_CLOCK", "revision", "require effective interval and economic <= known <= available")
        _check(self.key.kind != "bar_close" or self.economic_ns <= self.effective_from_ns,
               "INVALID_INFORMATION_CLOCK", "effective_from_ns", "bar close cannot be effective before the close")
        _check(self.received_ns is None or self.available_ns <= self.received_ns,
               "INVALID_INFORMATION_CLOCK", "received_ns", "receipt cannot precede availability")
        _check((self.fit_cutoff_ns is None) == (self.fit_ready_ns is None) and
               (self.fit_ready_ns is None or self.fit_cutoff_ns <= self.fit_ready_ns),
               "INVALID_INFORMATION_CLOCK", "fit_ready_ns", "fit cutoff and readiness must be paired and ordered")
        _check(self.observation in ("observed", "modeled", "synthetic"),
               "INVALID_OBSERVATION", "observation", "declare source fidelity, not authentication")

    def known_at(self, actor, knowledge_at_ns):
        ready = max(self.known_ns, self.available_ns,
                    self.known_ns if self.fit_ready_ns is None else self.fit_ready_ns)
        if actor == "client":
            if self.received_ns is None:
                return False
            ready = max(ready, self.received_ns)
        return ready <= knowledge_at_ns

    def visible_at(self, actor, effective_at_ns, knowledge_at_ns):
        return (self.effective_from_ns <= effective_at_ns < self.effective_to_ns
                and (self.activation_ns is None or self.activation_ns <= effective_at_ns)
                and self.known_at(actor, knowledge_at_ns))


@dataclass(frozen=True, slots=True)
class InformationSelectionV1(_Spec):
    key: InformationKeyV1
    actor: str
    effective_at_ns: int
    knowledge_at_ns: int
    status: str
    reason: str
    selected: InformationRevisionV1 | None = None
    frontier_authority: str = "CALLER_DECLARED_CONTRACT"
    decision_id: int | None = None
    event_id: int | None = None

    def __post_init__(self):
        _check(type(self.key) is InformationKeyV1 and self.actor in INFORMATION_ACTORS,
               "INVALID_SCHEMA", "selection", "expected exact key and declared actor")
        _time(self.effective_at_ns, "effective_at_ns"); _time(self.knowledge_at_ns, "knowledge_at_ns")
        _check(self.effective_at_ns <= self.knowledge_at_ns, "FUTURE_EFFECTIVE_QUERY", "effective_at_ns", "no future-effective eligibility")
        _check(self.status in ("VALID", "MISSING", "STALE", "NOT_AUTHORIZED"), "INVALID_STATUS", "status", "unknown information status")
        require_identifier(self.reason, "reason")
        _check(self.frontier_authority in ("CALLER_DECLARED_CONTRACT", "BOUND_CLIENT_CLOCK"),
               "INVALID_SCOPE", "frontier_authority", "not a native authority token")
        for name in ("decision_id", "event_id"):
            if getattr(self, name) is not None:
                _integer(getattr(self, name), name, maximum=2**64 - 1)
        if self.status in ("VALID", "STALE"):
            row = self.selected
            _check(type(row) is InformationRevisionV1 and row.key == self.key and self.actor in self.key.actors
                   and self.key.clock_role == "strategy_information"
                   and row.visible_at(self.actor, self.effective_at_ns, self.knowledge_at_ns),
                   "INVALID_INFORMATION_SELECTION", "selected", "selected revision is not eligible for this query")
            stale = self.effective_at_ns - row.economic_ns > self.key.max_staleness_ns
            _check((self.status == "STALE") == stale, "INVALID_INFORMATION_SELECTION", "status", "staleness must match selected observation age")
        else:
            _check(self.selected is None, "INVALID_INFORMATION_SELECTION", "selected", "unavailable result cannot expose hidden revisions")

    @property
    def value(self):
        return self.selected.value if self.status == "VALID" else None


@dataclass(frozen=True, slots=True)
class InformationViewV1(_Spec):
    keys: tuple[InformationKeyV1, ...]
    revisions: tuple[InformationRevisionV1, ...]
    source_binding: str
    _histories: tuple[tuple[InformationRevisionV1, ...], ...] = field(init=False, repr=False)

    def __post_init__(self):
        require_identifier(self.source_binding, "source_binding")
        keys = _items(self.keys, "keys", MAX_DATA_LAYERS)
        rows = _items(self.revisions, "revisions", MAX_MINI_ROWS)
        _check(bool(keys) and all(type(k) is InformationKeyV1 for k in keys) and len(set(keys)) == len(keys),
               "INVALID_INFORMATION_KEYS", "keys", "declare distinct exact information keys")
        _check(all(type(r) is InformationRevisionV1 and r.key in keys for r in rows),
               "INVALID_INFORMATION_REVISION", "revisions", "rows must match declared exact keys")
        _check(len({r.revision_id for r in rows}) == len(rows), "DUPLICATE_IDENTITY", "revision_id", "revision IDs must be unique")
        histories = []
        for key in keys:
            history = sorted((r for r in rows if r.key == key), key=lambda r: (r.economic_ns, r.observation_id, r.revision))
            observations = {}
            for row in history:
                chain = observations.setdefault(row.observation_id, [])
                prior = chain[-1] if chain else None
                _check(row.revision == len(chain) and row.supersedes == (None if prior is None else prior.revision_id),
                       "INVALID_REVISION_CHAIN", "supersedes", "require contiguous explicit revision lineage")
                if prior is not None:
                    _check((row.economic_ns, row.effective_from_ns, row.effective_to_ns) ==
                           (prior.economic_ns, prior.effective_from_ns, prior.effective_to_ns) and prior.known_ns <= row.known_ns,
                           "INVALID_REVISION_CHAIN", "revision", "correction preserves observation interval and knowledge order")
                chain.append(row)
            _check(len({chain[0].economic_ns for chain in observations.values()}) == len(observations),
                   "AMBIGUOUS_OBSERVATION", "economic_ns", "same-time observations require a different explicit key")
            histories.append(tuple(history))
        object.__setattr__(self, "keys", keys); object.__setattr__(self, "revisions", rows)
        object.__setattr__(self, "_histories", tuple(histories))
        _check(len(canonical_json(self.to_dict()).encode("utf-8")) <= MAX_MINI_BYTES,
               "BYTE_LIMIT", "information", "canonical information snapshot exceeds mini-consumer bound")

    def to_dict(self):
        return dict(schema="quantbt.information_view.v1", source_binding=self.source_binding,
                    keys=[k.to_dict() for k in self.keys], revisions=[r.to_dict() for r in self.revisions])

    @property
    def fingerprint(self):
        """Whole-source provenance, deliberately not part of a past selection ID."""
        return content_digest(self.to_dict())

    def as_of(self, key, *, actor, effective_at_ns, knowledge_at_ns):
        _check(type(key) is InformationKeyV1 and actor in INFORMATION_ACTORS,
               "INVALID_SCHEMA", "query", "expected exact key and declared actor")
        _time(effective_at_ns, "effective_at_ns"); _time(knowledge_at_ns, "knowledge_at_ns")
        _check(effective_at_ns <= knowledge_at_ns, "FUTURE_EFFECTIVE_QUERY", "effective_at_ns", "no future-effective eligibility")
        selected, status, reason = None, "MISSING", "NO_ELIGIBLE_OBSERVATION"
        if key not in self.keys or actor not in key.actors or key.clock_role != "strategy_information":
            status, reason = "NOT_AUTHORIZED", "KEY_OR_ACTOR_NOT_AUTHORIZED"
        else:
            eligible = [r for r in self._histories[self.keys.index(key)]
                        if r.known_at(actor, knowledge_at_ns) and r.effective_from_ns <= effective_at_ns
                        and (r.activation_ns is None or r.activation_ns <= effective_at_ns)]
            if eligible:
                selected = max(eligible, key=lambda r: (r.economic_ns, r.revision))
                if effective_at_ns >= selected.effective_to_ns:
                    selected = None
                else:
                    stale = effective_at_ns - selected.economic_ns > key.max_staleness_ns
                    status, reason = ("STALE", "OBSERVATION_TOO_OLD") if stale else ("VALID", "VISIBLE_REVISION")
        return InformationSelectionV1(key, actor, effective_at_ns, knowledge_at_ns, status, reason, selected)

    def bind_client(self, *, received_at_ns, decision_id, event_id):
        """Bind a fixed clock, not evidence that a native wake actually occurred."""
        selections = tuple(replace(self.as_of(key, actor="client", effective_at_ns=received_at_ns,
            knowledge_at_ns=received_at_ns), frontier_authority="BOUND_CLIENT_CLOCK",
            decision_id=decision_id, event_id=event_id) for key in self.keys)
        return BoundInformationViewV1(selections, received_at_ns, decision_id, event_id)


@dataclass(frozen=True, slots=True)
class BoundInformationViewV1:
    _selections: tuple[InformationSelectionV1, ...] = field(repr=False)
    received_at_ns: int
    decision_id: int
    event_id: int

    def parent_bar_close(self, instrument_id):
        """Return the visible, qualified parent close at this client clock."""
        require_identifier(instrument_id, "instrument_id")
        visible = tuple(s for s in self._selections if s.key.kind == "bar_close"
                        and s.key.instrument_id == instrument_id and s.status == "VALID")
        _check(len(visible) <= 1, "AMBIGUOUS_OBSERVATION", "instrument_id",
               "multiple parent close bases are visible; select an explicit key")
        return visible[0] if visible else None

    def __post_init__(self):
        _time(self.received_at_ns, "received_at_ns")
        for name in ("decision_id", "event_id"):
            _integer(getattr(self, name), name, maximum=2**64 - 1)
        selections = _items(self._selections, "selections", MAX_DATA_LAYERS)
        _check(all(type(s) is InformationSelectionV1 and s.actor == "client"
                   and s.effective_at_ns == s.knowledge_at_ns == self.received_at_ns
                   and s.decision_id == self.decision_id and s.event_id == self.event_id
                   and s.frontier_authority == "BOUND_CLIENT_CLOCK" for s in selections),
               "INVALID_INFORMATION_SELECTION", "selections", "bound view retains only this received prefix")
        _check(len({s.key for s in selections}) == len(selections), "DUPLICATE_IDENTITY", "selections", "duplicate bound key")
        object.__setattr__(self, "_selections", selections)

    def information(self, key):
        _check(type(key) is InformationKeyV1, "INVALID_SCHEMA", "key", "expected exact information key")
        for selection in self._selections:
            if selection.key == key:
                return selection
        return InformationSelectionV1(key, "client", self.received_at_ns, self.received_at_ns,
            "NOT_AUTHORIZED", "KEY_OR_ACTOR_NOT_AUTHORIZED", frontier_authority="BOUND_CLIENT_CLOCK",
            decision_id=self.decision_id, event_id=self.event_id)
