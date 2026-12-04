"""Descriptive calendar tapes and reviewed comparisons of provider revisions."""

from dataclasses import asdict, dataclass

from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import EvidenceBudget, integer, text
from .apf.errors import EvidenceError, ResourceLimit
from .quick_context import QuickContextV1, QuickStateV1
from .regime_axis import RegimeAxisTapeV1
from .regime_catalog import bind_regime_evidence_source


@dataclass(frozen=True, slots=True)
class RegimeCalendarPresetV1:
    """Explicit reviewed intervals, versioned separately from market state."""

    axis_id: str
    scope_id: str
    revision: str
    intervals: tuple[tuple[int, int, str], ...]

    def __post_init__(self):
        for field in ("axis_id", "scope_id", "revision"):
            text(getattr(self, field), field)
        if type(self.intervals) is not tuple or not self.intervals:
            raise ValueError("explicit immutable calendar intervals required")
        previous_end = None
        for item in self.intervals:
            if type(item) is not tuple or len(item) != 3:
                raise TypeError("calendar intervals require start, end and label")
            start, end, label = item
            integer(start, "calendar start")
            integer(end, "calendar end")
            text(label, "calendar label")
            if start >= end or (previous_end is not None and start < previous_end):
                raise ValueError("calendar intervals must be chronological, positive and exclusive")
            previous_end = end

    @property
    def identity(self):
        return digest(dict(schema="quantbt.ri.calendar_preset.v1", **asdict(self)))

    def tape(self, *, witness, access, budget=None):
        if (type(witness) is not AccessWitness or witness.manifest_id != self.identity
                or (witness.start_ns, witness.end_ns) != (self.intervals[0][0], self.intervals[-1][1])
                or witness.role != "diagnostic_development"
                or type(access) is not AccessPolicy or access.purpose != "diagnostic"):
            raise PermissionError("registered descriptive calendar and its exact replay interval required")
        access.require(witness)
        budget = EvidenceBudget() if budget is None else budget
        if type(budget) is not EvidenceBudget:
            raise TypeError("typed evidence budget required")
        if len(self.intervals) > budget.max_rows:
            raise ResourceLimit("calendar intervals exceed the evidence row budget")
        rows = tuple(QuickStateV1(start, end, witness.ready_ns, witness.ready_ns, sequence,
                                 end + 1, self.identity, label, witness.role, (witness,))
                     for sequence, (start, end, label) in enumerate(self.intervals))
        tape = RegimeAxisTapeV1(QuickContextV1(self.axis_id, self.scope_id, rows),
                               self.identity, "DESCRIPTIVE_ONLY")
        if len(tape.seal().payload.encode()) > budget.max_total_bytes:
            raise ResourceLimit("calendar tape exceeds the evidence byte budget")
        return tape


@dataclass(frozen=True, slots=True)
class RegimeNamespaceV1:
    """A reviewed, unambiguous mapping into a named semantic taxonomy."""

    namespace_id: str
    model_revision: str
    semantic_namespace: str
    mapping_revision: str
    label_mapping: tuple[tuple[str, str], ...]

    def __post_init__(self):
        for field in ("namespace_id", "model_revision", "semantic_namespace", "mapping_revision"):
            text(getattr(self, field), field)
        if type(self.label_mapping) is not tuple or not self.label_mapping:
            raise ValueError("immutable provider-label mapping required")
        raw, semantic = set(), set()
        for item in self.label_mapping:
            if type(item) is not tuple or len(item) != 2:
                raise TypeError("mapping rows require provider and semantic labels")
            label, target = item
            text(label, "provider state")
            text(target, "semantic state")
            if label == "UNKNOWN" or target == "UNKNOWN" or label in raw or target in semantic:
                raise ValueError("mapping must be unambiguous and preserve UNKNOWN")
            raw.add(label)
            semantic.add(target)

    @property
    def identity(self):
        return digest(dict(schema="quantbt.ri.namespace_mapping.v1", **asdict(self)))

    def witness(self, tape, *, role, ready_ns):
        witness, _, _ = self._review_binding(tape, role=role, ready_ns=ready_ns)
        return witness

    def _review_binding(self, tape, *, role, ready_ns):
        if type(tape) is not RegimeAxisTapeV1 or tape.vintage != "AS_KNOWN" or not tape.context.observations:
            raise EvidenceError("exact retained as-known tape required for namespace mapping")
        start = min(row.start_ns for row in tape.context.observations)
        end = max(row.end_ns for row in tape.context.observations)
        if ready_ns < max(row.available_ns for row in tape.context.observations):
            raise EvidenceError("namespace review precedes its retained observations")
        mapping_id, tape_id = self.identity, tape.identity
        witness = bind_regime_evidence_source(digest(dict(mapping=mapping_id, tape=tape_id)),
                                             role=role, start_ns=start, end_ns=end, ready_ns=ready_ns)
        return witness, tape_id, mapping_id


def _boundary(previous, current):
    if previous is None:
        return "FIRST_OBSERVATION"
    if any(previous[field] != current[field] for field in ("namespace", "model_revision", "provider_recipe_id")):
        return "MODEL_REVISION"
    if previous["mapping_id"] != current["mapping_id"]:
        return "MAPPING_REVISION"
    if (previous["end_ns"] != current["start_ns"] or previous["expires_ns"] <= current["available_ns"]
            or "UNKNOWN" in (previous["semantic_label"], current["semantic_label"])):
        return "INELIGIBLE_TRANSITION"
    return "MARKET_TRANSITION" if previous["semantic_label"] != current["semantic_label"] else "CONTINUATION"


def review_regime_namespaces(*, recordings, access, budget=None):
    """Read retained revisions under current reviewer grants without relabeling their tapes."""
    if type(access) is not AccessPolicy or access.purpose != "diagnostic":
        raise PermissionError("namespace comparison requires diagnostic access")
    if type(recordings) is not tuple or not recordings or any(
            type(item) is not tuple or len(item) != 3 or type(item[0]) is not RegimeAxisTapeV1
            or type(item[1]) is not RegimeNamespaceV1 or type(item[2]) is not AccessWitness
            for item in recordings):
        raise TypeError("immutable tape, namespace and witness triples required")
    budget = EvidenceBudget() if budget is None else budget
    if type(budget) is not EvidenceBudget:
        raise TypeError("typed evidence budget required")
    if sum(len(tape.context.observations) for tape, _, _ in recordings) > budget.max_rows:
        raise ResourceLimit("namespace observations exceed the evidence row budget")
    axis = recordings[0][0].context.axis_id
    scope = recordings[0][0].context.scope_id
    semantic_namespace = recordings[0][1].semantic_namespace
    rows, dependencies = [], set()
    previous = None
    for tape, namespace, witness in recordings:
        if (tape.context.axis_id, tape.context.scope_id, namespace.semantic_namespace) != (axis, scope, semantic_namespace):
            raise EvidenceError("provider revisions must share axis, scope and reviewed semantic namespace")
        expected_witness, tape_id, mapping_id = namespace._review_binding(
            tape, role=witness.role, ready_ns=witness.ready_ns,
        )
        if witness != expected_witness:
            raise PermissionError("namespace grant must bind the exact retained tape and reviewed mapping")
        access.require(witness)
        dependencies.add(witness.identity)
        lookup = dict(namespace.label_mapping)
        for row in tape.context.observations:
            if previous is not None and (row.start_ns < previous["end_ns"]
                    or row.delivery_key <= (previous["available_ns"], previous["sequence"])):
                raise EvidenceError("namespace recordings require ordered non-overlapping publications")
            publication = tape.context.witness(row)
            for ref in (publication, *row.dependencies):
                access.require(ref)
                dependencies.add(ref.identity)
            unexpired = row.available_ns < row.expires_ns
            mapped = lookup.get(row.label, "UNKNOWN") if unexpired else "UNKNOWN"
            current = dict(start_ns=row.start_ns, end_ns=row.end_ns, available_ns=row.available_ns,
                           sequence=row.sequence, expires_ns=row.expires_ns, native_label=row.label,
                           semantic_label=mapped, namespace=namespace.namespace_id, model_revision=namespace.model_revision,
                           mapping_revision=namespace.mapping_revision, mapping_id=mapping_id, state_ref=publication.manifest_id,
                           provider_recipe_id=tape.recipe_id, tape_id=tape_id,
                           label_status="STALE" if not unexpired else "VALID" if mapped != "UNKNOWN"
                           else "SOURCE_UNKNOWN" if row.label == "UNKNOWN" else "UNMAPPED")
            current["boundary"] = _boundary(previous, current)
            rows.append(current)
            previous = current
    result = Record.of(dict(schema="quantbt.ri.namespace_comparison.v1", scope_id=scope, axis_id=axis,
                            semantic_namespace=semantic_namespace, usage="DESCRIPTIVE_ONLY",
                            access_id=access.identity, cutoff_ns=access.cutoff_ns, dependencies=sorted(dependencies), rows=rows))
    if len(result.payload.encode()) > budget.max_total_bytes:
        raise ResourceLimit("namespace review exceeds the evidence byte budget")
    return result
