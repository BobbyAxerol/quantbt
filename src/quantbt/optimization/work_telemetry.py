"""Opt-in, immutable actual-work evidence; not a runtime counter producer.

Definitions and authority names match the Q121 source-preparation contract.
Invocation request digests must bind the complete account, clocks, lifecycle
and output-retention contract. Callers, not this reducer, establish that binding
and attest disjoint physical leaves. Sampler attempts are a separate population.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from types import MappingProxyType


SCHEMA = "quantbt.actual_work.ledger.v1"
ROLES = frozenset({"candidate_is", "counterfactual_forward", "history_label",
                   "observer_forward", "deployment", "selected_replay"})
DEFINITIONS = MappingProxyType({
    "strategy_evaluations": "strategy_evaluation_dispatches_v1",
    "callbacks": "user_event_callback_dispatches_v1",
    "fills": "committed_nonzero_execution_fill_events_v1",
    "commands": "submitted_execution_commands_including_rejected_v1",
    "native_boundary_calls": "execution_ffi_invocations_v1",
    "scored_bars": "actually_executed_scoring_bars_v1",
})
SOURCES = MappingProxyType({
    "strategy_evaluations": "evaluation_dispatch.invocation_count",
    "callbacks": "strategy_dispatch.callback_count",
    "fills": "execution_owner.original_fill_count",
    "commands": "command_dispatch.submitted_count",
    "native_boundary_calls": "execution_bridge.invocation_count",
    "scored_bars": "execution_owner.scored_bars",
})


def _text(value: object, name: str) -> None:
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError(f"{name}: nonempty canonical text required")


def _sha(value: object, name: str) -> None:
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError(f"{name}: exact SHA256 required")


@dataclass(frozen=True, slots=True)
class CounterEvidence:
    """One owner's observation, never an inferred count from retained rows.

    A measured zero requires the same producer observation as any other count.
    Revisions identify exact producer source, not just a backend/package version.
    """

    name: str
    status: str
    value: int | None
    source: str
    producer_revision: str
    reason: str = ""

    def __post_init__(self) -> None:
        _text(self.name, "name")
        if self.name not in DEFINITIONS:
            raise ValueError("unknown counter definition")
        _text(self.status, "status")
        _text(self.source, "source")
        if type(self.reason) is not str:
            raise ValueError("reason must be canonical text")
        _sha(self.producer_revision, "producer_revision")
        if self.status == "MEASURED":
            if type(self.value) is not int or self.value < 0:
                raise ValueError("measured count must be a nonnegative integer, never bool")
            if self.source != SOURCES[self.name] or self.reason != "":
                raise ValueError("measured count needs its declared execution authority")
        elif self.status in ("UNAVAILABLE", "NOT_APPLICABLE"):
            if self.value is not None:
                raise ValueError("unavailable/not-applicable is null, never a guessed zero")
            _text(self.reason, "reason")
            authority = ("missing_producer" if self.status == "UNAVAILABLE"
                         else "execution_contract.not_applicable")
            if self.source != authority:
                raise ValueError("missing or not-applicable authority mismatch")
        else:
            raise ValueError("unknown counter evidence status")


@dataclass(frozen=True, slots=True)
class InvocationIdentity:
    """Expected physical invocation, not an optimizer slot or cached metric row."""

    invocation_id: str
    role: str
    request_contract: str

    def __post_init__(self) -> None:
        _text(self.invocation_id, "invocation_id")
        _text(self.role, "role")
        if self.role not in ROLES:
            raise ValueError("explicit WFO leaf role required; parent totals are forbidden")
        _sha(self.request_contract, "request_contract")


@dataclass(frozen=True, slots=True)
class InvocationWork:
    """Retained leaf, including failed, canceled and incomplete attempted work.

    Failed/canceled financial execution can have complete telemetry. PARTIAL
    records preserve known prefixes but never certify complete counter totals.
    Capture before reset/release; continuous sessions need same-session deltas.
    """

    invocation_id: str
    role: str
    request_contract: str
    terminal: bool
    counters: tuple[CounterEvidence, ...]
    outcome: str = "COMPLETE"
    capture_complete: bool = True
    reason: str = ""

    @property
    def identity(self) -> InvocationIdentity:
        return InvocationIdentity(self.invocation_id, self.role, self.request_contract)

    def __post_init__(self) -> None:
        InvocationIdentity(self.invocation_id, self.role, self.request_contract)
        if type(self.terminal) is not bool or type(self.capture_complete) is not bool:
            raise ValueError("terminal and capture_complete must be explicit booleans")
        _text(self.outcome, "outcome")
        if type(self.reason) is not str:
            raise ValueError("reason must be canonical text")
        if self.outcome not in ("COMPLETE", "FAILED", "CANCELLED", "PARTIAL"):
            raise ValueError("unknown invocation outcome")
        if not self.terminal and self.outcome != "PARTIAL":
            raise ValueError("a nonterminal leaf must retain a PARTIAL outcome")
        if self.outcome == "PARTIAL" and self.capture_complete:
            raise ValueError("PARTIAL work cannot certify complete capture")
        if self.outcome != "COMPLETE" or not self.capture_complete:
            _text(self.reason, "reason")
        elif self.reason != "":
            raise ValueError("complete captured work has no failure reason")
        if (type(self.counters) is not tuple
                or any(type(c) is not CounterEvidence for c in self.counters)
                or len(self.counters) != len(DEFINITIONS)
                or {c.name for c in self.counters} != DEFINITIONS.keys()):
            raise ValueError("one immutable evidence record per required counter")


def _leaves(records: object) -> None:
    if type(records) is not tuple or any(type(r) is not InvocationWork for r in records):
        raise ValueError("immutable invocation leaf tuple required")


def deduplicate_work(records: tuple[InvocationWork, ...]) -> tuple[InvocationWork, ...]:
    """Explicit lossless merge of identical delivery copies, in first-seen order.

    Reusing an ID for a retry, another role/request, a later partial snapshot,
    or different producer evidence is a conflict, not permission to drop work.
    Aggregation itself rejects duplicate IDs, matching the original contract.
    """

    _leaves(records)
    unique: dict[str, InvocationWork] = {}
    for record in records:
        previous = unique.get(record.invocation_id)
        if previous is not None and previous != record:
            raise ValueError(f"conflicting duplicate invocation: {record.invocation_id}")
        unique.setdefault(record.invocation_id, record)
    return tuple(unique.values())


@dataclass(frozen=True, slots=True)
class WorkLedger:
    """Opt-in evidence joined to an independently supplied expected leaf roster.

    The WFO owner must supply the full attempted-invocation lineage, including
    all roles and failures, not reconstruct expectations from successful rows.
    Matching this roster does not prove that an external producer is qualified.
    """

    enabled: bool = False
    expected: tuple[InvocationIdentity, ...] = ()
    leaves: tuple[InvocationWork, ...] = ()

    def __post_init__(self) -> None:
        if type(self.enabled) is not bool:
            raise ValueError("enabled must be an explicit boolean")
        if (type(self.expected) is not tuple
                or any(type(r) is not InvocationIdentity for r in self.expected)):
            raise ValueError("immutable expected invocation identity tuple required")
        _leaves(self.leaves)
        if not self.enabled and (self.expected or self.leaves):
            raise ValueError("telemetry capture requires explicit opt-in")
        if self.enabled and not self.expected:
            raise ValueError("enabled telemetry requires an independent expected leaf roster")
        expected = {r.invocation_id: r for r in self.expected}
        if len(expected) != len(self.expected):
            raise ValueError("duplicate expected invocation ID")
        if len({r.invocation_id for r in self.leaves}) != len(self.leaves):
            raise ValueError("duplicate invocation would double count execution")
        for leaf in self.leaves:
            if leaf.invocation_id not in expected:
                raise ValueError(f"unexpected invocation: {leaf.invocation_id}")
            if leaf.identity != expected[leaf.invocation_id]:
                raise ValueError(f"invocation role/request identity mismatch: {leaf.invocation_id}")

    def metadata(self) -> dict[str, object]:
        """Return detached, JSON-compatible evidence without activating producers."""

        return {**aggregate_work(self),
                "expected_leaves": [asdict(r) for r in self.expected],
                "leaves": [{**asdict(r.identity), "terminal": r.terminal,
                            "outcome": r.outcome, "capture_complete": r.capture_complete,
                            "reason": r.reason, "counters": [asdict(c) for c in r.counters]}
                           for r in self.leaves]}


def _reduce_counter_evidence(
    *, enabled: bool, expected_ids: tuple[str, ...],
    records: dict[str, tuple[CounterEvidence, ...]], incomplete_ids: frozenset[str],
) -> dict[str, dict]:
    """Reduce explicit disjoint evidence without producing or mutating observations."""

    if type(enabled) is not bool:
        raise ValueError("enabled must be an explicit boolean")
    if type(expected_ids) is not tuple:
        raise ValueError("immutable expected ID tuple required")
    for invocation_id in expected_ids:
        _text(invocation_id, "expected ID")
    expected = frozenset(expected_ids)
    if len(expected) != len(expected_ids):
        raise ValueError("duplicate expected ID")
    if type(records) is not dict:
        raise ValueError("explicit counter evidence dictionary required")
    for invocation_id, counters in records.items():
        _text(invocation_id, "record ID")
        if invocation_id not in expected:
            raise ValueError(f"unexpected counter evidence ID: {invocation_id}")
        if (type(counters) is not tuple
                or any(type(c) is not CounterEvidence for c in counters)
                or len(counters) != len(DEFINITIONS)
                or {c.name for c in counters} != DEFINITIONS.keys()):
            raise ValueError("one immutable evidence record per required counter")
    if type(incomplete_ids) is not frozenset:
        raise ValueError("immutable incomplete ID frozenset required")
    for invocation_id in incomplete_ids:
        _text(invocation_id, "incomplete ID")
    if not incomplete_ids.issubset(records):
        raise ValueError("incomplete IDs must have counter evidence records")

    counters = {}
    for name, definition in DEFINITIONS.items():
        evidence = {invocation_id: next(c for c in values if c.name == name)
                    for invocation_id, values in records.items()}
        unavailable = [invocation_id for invocation_id in expected_ids
                       if (invocation_id not in records or invocation_id in incomplete_ids
                           or evidence[invocation_id].status == "UNAVAILABLE")]
        measured = [c.value for c in evidence.values() if c.status == "MEASURED"]
        status = ("UNAVAILABLE" if not enabled or unavailable
                  else "MEASURED" if measured else "NOT_APPLICABLE")
        counters[name] = dict(definition=definition, status=status,
                              value=sum(measured) if status == "MEASURED" else None,
                              missing_invocations=unavailable)
    return counters


def aggregate_work(ledger: WorkLedger) -> dict[str, object]:
    """Sum unique, completely captured terminal leaves, never parent totals.

    Missing/partial leaves make each total unavailable; a missing producer
    makes its own counter unavailable. Known prefixes stay in the ledger, not
    in a smaller observed-only total. NOT_APPLICABLE is never converted to zero.
    """

    if type(ledger) is not WorkLedger:
        raise ValueError("explicit WorkLedger required")
    leaves = {r.invocation_id: r for r in ledger.leaves}
    missing = [r.invocation_id for r in ledger.expected if r.invocation_id not in leaves]
    incomplete = [r.invocation_id for r in ledger.leaves
                  if not r.terminal or not r.capture_complete]
    incomplete_ids = frozenset(incomplete)
    counters = _reduce_counter_evidence(
        enabled=ledger.enabled, expected_ids=tuple(r.invocation_id for r in ledger.expected),
        records={r.invocation_id: r.counters for r in ledger.leaves},
        incomplete_ids=incomplete_ids,
    )
    return dict(schema=SCHEMA, enabled=ledger.enabled, scope="DISJOINT_LEAVES_ONLY",
                coverage_complete=ledger.enabled and not missing and not incomplete,
                counters_available=ledger.enabled and all(
                    c["status"] != "UNAVAILABLE" for c in counters.values()),
                expected_invocations=len(ledger.expected), invocations=len(ledger.leaves),
                missing_invocations=missing, incomplete_invocations=incomplete,
                outcomes={outcome: sum(r.outcome == outcome for r in ledger.leaves)
                          for outcome in ("COMPLETE", "FAILED", "CANCELLED", "PARTIAL")},
                roles=sorted({r.role for r in ledger.leaves}), counters=counters,
                historical_timing_gates_changed=False)
