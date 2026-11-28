"""Versioned caller-supplied state observations for descriptive RI Quick."""

from dataclasses import asdict, dataclass

from quantbt.mode5.diagnostics.access import AccessWitness
from quantbt.mode5.diagnostics.identity import digest

from .apf.contracts import integer, text


@dataclass(frozen=True, slots=True)
class QuickSourceAccessV1:
    """Bind a registered access witness to one account-source revision."""

    source_id: str
    revision: str
    witness: AccessWitness

    def __post_init__(self):
        text(self.source_id, "source ID")
        text(self.revision, "source revision")
        if type(self.witness) is not AccessWitness:
            raise TypeError("registered source AccessWitness required")

    @classmethod
    def bind(cls, account_manifest_id, source_id, revision, *, role, start_ns, end_ns, ready_ns):
        ref = digest(dict(schema="quantbt.ri.account_source.v1", account=account_manifest_id,
                          source_id=source_id, revision=revision, role=role, start_ns=start_ns,
                          end_ns=end_ns, ready_ns=ready_ns))
        return cls(source_id, revision, AccessWitness(ref, role, start_ns, end_ns, ready_ns))

    def matches(self, account_manifest_id):
        witness = self.witness
        return self == self.bind(account_manifest_id, self.source_id, self.revision, role=witness.role,
                                 start_ns=witness.start_ns, end_ns=witness.end_ns, ready_ns=witness.ready_ns)


@dataclass(frozen=True, slots=True)
class QuickStateV1:
    """A completed observation with explicit delivery and exclusive expiry."""

    start_ns: int
    end_ns: int
    known_ns: int
    available_ns: int
    sequence: int
    expires_ns: int
    revision: str
    label: str
    role: str
    dependencies: tuple[AccessWitness, ...]

    def __post_init__(self):
        for name in ("start_ns", "end_ns", "known_ns", "available_ns", "expires_ns"):
            integer(getattr(self, name), name)
        integer(self.sequence, "delivery sequence", minimum=0)
        text(self.revision, "state revision")
        text(self.label, "state label")
        if not self.start_ns < self.end_ns <= self.known_ns <= self.available_ns:
            raise ValueError("state delivery requires a completed observation and known revision")
        if not self.end_ns < self.expires_ns:
            raise ValueError("state expiry must follow observation end")
        if type(self.dependencies) is not tuple or not self.dependencies or any(
            type(ref) is not AccessWitness or ref.ready_ns > self.available_ns for ref in self.dependencies
        ):
            raise ValueError("complete registered state dependency witnesses must be ready at delivery")
        if len({ref.manifest_id for ref in self.dependencies}) != len(self.dependencies):
            raise ValueError("distinct state dependency manifests required")
        # Validate the access role under the existing diagnostics contract.
        AccessWitness(self.revision, self.role, self.start_ns, self.end_ns, self.available_ns)

    @property
    def delivery_key(self):
        return self.available_ns, self.sequence


@dataclass(frozen=True, slots=True)
class QuickContextV1:
    """One exclusive state axis and the scope of its registered publications."""

    axis_id: str
    scope_id: str
    observations: tuple[QuickStateV1, ...]

    def __post_init__(self):
        text(self.axis_id, "state axis")
        text(self.scope_id, "state scope")
        if type(self.observations) is not tuple or any(type(row) is not QuickStateV1 for row in self.observations):
            raise TypeError("immutable tuple of QuickStateV1 observations required")
        deliveries, revisions, intervals = set(), set(), {}
        for row in self.observations:
            revision = row.end_ns, row.revision
            if row.delivery_key in deliveries or revision in revisions:
                raise ValueError("ambiguous state delivery or revision")
            interval = row.start_ns, row.expires_ns
            if intervals.setdefault(row.end_ns, interval) != interval:
                raise ValueError("state corrections must preserve the observation interval and expiry")
            deliveries.add(row.delivery_key)
            revisions.add(revision)

    def witness(self, row: QuickStateV1) -> AccessWitness:
        ref = digest(dict(schema="quantbt.ri.quick_state.v1", axis=self.axis_id,
                          scope=self.scope_id, observation=asdict(row)))
        return AccessWitness(ref, row.role, row.start_ns, row.end_ns, row.available_ns)


def align_start_asof(points, context, access):
    """Bind labels to actual period openings in the producer's microstep order."""
    return align_openings_asof(zip(points, points[1:]), context, access)


def align_openings_asof(intervals, context, access):
    """Bind labels to ordered pairs of original opening and closing marks."""
    waiting = iter(sorted(context.observations, key=lambda row: row.delivery_key))
    next_row = next(waiting, None)
    latest, latest_ref = None, None
    periods, used_witnesses = [], {}
    for opening, closing in intervals:
        start, sequence = opening["time_ns"], opening["sequence"]
        while next_row is not None and next_row.delivery_key < (start, sequence):
            if latest is None or next_row.end_ns >= latest.end_ns:
                latest, latest_ref = next_row, None
            next_row = next(waiting, None)

        label, reason = "UNKNOWN", "STATE_NOT_AVAILABLE_AT_OPEN"
        if latest is not None:
            if latest_ref is None:
                publication = context.witness(latest)
                for witness in (publication, *latest.dependencies):
                    access.require(witness)
                    used_witnesses[witness.identity] = witness
                latest_ref = publication.manifest_id
            if latest.expires_ns <= start:
                reason = "STATE_EXPIRED_AT_OPEN"
            else:
                label = latest.label
                reason = "SOURCE_STATE_UNKNOWN" if label == "UNKNOWN" else None
        periods.append(dict(start_ns=start, start_sequence=sequence, end_ns=closing["time_ns"],
                            label=label, state_ref=latest_ref, reason=reason))
    return periods, tuple(used_witnesses.values())
