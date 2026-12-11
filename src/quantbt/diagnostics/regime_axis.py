"""Versioned tapes and incremental confirmation over fresh hard-state observations."""

from collections import deque
from dataclasses import asdict, dataclass, replace
from io import StringIO

from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import canonical, digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import EvidenceBudget, integer, text
from .apf.errors import EvidenceError, ResourceLimit
from .quick_context import QuickContextV1, QuickStateV1
from .regime_catalog import _is_sha256


_ALGORITHM = "quantbt.ri.consecutive_confirmation.v1"
_LEGACY_CHECKPOINT = "quantbt.ri.consecutive_confirmation_checkpoint.v1"
_CHECKPOINT = "quantbt.ri.consecutive_confirmation_checkpoint.v2"
_TAPE = "quantbt.ri.axis_tape.v1"


@dataclass(frozen=True, slots=True)
class RegimeAxisTapeV1:
    """One exclusive axis, with its explicit use contract and input vintage."""

    context: QuickContextV1
    recipe_id: str
    usage: str
    vintage: str = "AS_KNOWN"
    predecessor_id: str | None = None
    reasons: tuple[str | None, ...] = ()

    def __post_init__(self):
        if type(self.context) is not QuickContextV1 or not _is_sha256(self.recipe_id):
            raise TypeError("exact Quick context and recipe digest required")
        if self.usage not in ("ASOF_ELIGIBLE", "DESCRIPTIVE_ONLY"):
            raise ValueError("explicit axis use contract required")
        if not ((self.vintage == "AS_KNOWN" and self.predecessor_id is None)
                or (self.vintage == "RESTATED" and _is_sha256(self.predecessor_id))):
            raise ValueError("restated tapes require their original predecessor identity")
        if self.vintage == "RESTATED" and self.usage != "DESCRIPTIVE_ONLY":
            raise ValueError("restated state tapes are descriptive only")
        if (type(self.reasons) is not tuple or (self.reasons and len(self.reasons) != len(self.context.observations))
                or any(reason is not None and (type(reason) is not str or not reason) for reason in self.reasons)):
            raise ValueError("axis reasons must align with original observations")

    @property
    def identity(self):
        return self.seal().identity

    def seal(self):
        """Return immutable bytes with their original tape identity."""
        return Record.of(dict(schema=_TAPE, **asdict(self)))

    @classmethod
    def from_record(cls, record, *, expected_id):
        """Reconstruct the exact tape. Consumers still check current witness grants."""
        if type(record) is not Record or not _is_sha256(expected_id) or record.identity != expected_id:
            raise EvidenceError("exact registered axis tape required")
        data = record.data
        if data.pop("schema", None) != _TAPE:
            raise EvidenceError("unsupported axis tape schema")
        values = data.pop("context")
        context = QuickContextV1(values["axis_id"], values["scope_id"],
                                 tuple(_decode_row(row) for row in values["observations"]))
        data["reasons"] = tuple(data["reasons"])
        tape = cls(context, **data)
        if tape.seal() != record:
            raise EvidenceError("axis tape contains unsupported or altered fields")
        return tape

    def prefix(self, cutoff_ns):
        """Return the sealed information prefix at a report cutoff."""
        integer(cutoff_ns, "axis cutoff")
        rows = self.context.observations
        positions = tuple(index for index, row in enumerate(rows) if row.available_ns <= cutoff_ns)
        if len(positions) == len(rows):
            return self
        context = replace(self.context, observations=tuple(rows[index] for index in positions))
        reasons = tuple(self.reasons[index] for index in positions) if self.reasons else ()
        return replace(self, context=context, reasons=reasons)

    @classmethod
    def restate(cls, original, *, context, recipe_id):
        if type(original) is not cls or original.vintage != "AS_KNOWN":
            raise TypeError("original as-known axis required")
        if (context.axis_id, context.scope_id) != (original.context.axis_id, original.context.scope_id):
            raise ValueError("restatement must preserve the original axis and scope")
        return cls(context, recipe_id, "DESCRIPTIVE_ONLY", "RESTATED", original.identity)


@dataclass(frozen=True, slots=True)
class RegimeConfirmationV1:
    """A fresh label is emitted after consecutive adjacent eligible observations."""

    source_axis_id: str
    output_axis_id: str
    scope_id: str
    frequency_ns: int
    confirmations: int
    source_recipe_id: str

    def __post_init__(self):
        for field in ("source_axis_id", "output_axis_id", "scope_id"):
            text(getattr(self, field), field)
        integer(self.frequency_ns, "source bar frequency", minimum=1)
        integer(self.confirmations, "confirmations", minimum=1)
        if (self.confirmations > 16 or not _is_sha256(self.source_recipe_id)
                or self.source_axis_id == self.output_axis_id):
            raise ValueError("distinct axes, exact source recipe and at most 16 confirmations required")

    @property
    def identity(self):
        return digest(dict(schema=_ALGORITHM, **asdict(self)))


def _decode_row(data):
    values = dict(data)
    values["dependencies"] = tuple(AccessWitness(**item) for item in values["dependencies"])
    return QuickStateV1(**values)


class RegimeConfirmationSession:
    """Consume an ordered source vintage with bounded state and immutable checkpoints."""

    def __init__(self, *, rule, rule_witness, access, budget=None):
        if (type(rule) is not RegimeConfirmationV1 or type(rule_witness) is not AccessWitness
                or type(access) is not AccessPolicy):
            raise TypeError("exact confirmation rule, witness and access required")
        if rule_witness.manifest_id != rule.identity or access.purpose != "diagnostic":
            raise PermissionError("confirmation requires the registered diagnostic rule")
        access.require(rule_witness)
        budget = EvidenceBudget() if budget is None else budget
        if type(budget) is not EvidenceBudget:
            raise TypeError("typed evidence budget required")
        self._rule, self._rule_witness, self._access, self._budget = rule, rule_witness, access, budget
        self._pending = deque(maxlen=rule.confirmations)
        self._seen = {}
        self._last = None
        self._output = []
        self._reasons = []
        self._source = QuickContextV1(rule.source_axis_id, rule.scope_id, ())

    def _admit(self, row):
        if type(row) is not QuickStateV1:
            raise TypeError("typed raw state observation required")
        if row.end_ns - row.start_ns != self._rule.frequency_ns:
            raise EvidenceError("raw state interval differs from registered frequency")
        if row.available_ns > self._access.cutoff_ns:
            raise PermissionError("raw state delivery exceeds the checkpoint cutoff")
        witness = self._source.witness(row)
        for dependency in (witness, *row.dependencies):
            self._access.require(dependency)
        return witness

    def append(self, rows, *, source_recipe_id):
        """Append fresh observations. Replayed identities leave the state unchanged."""
        if source_recipe_id != self._rule.source_recipe_id:
            raise EvidenceError("raw provider recipe differs from the confirmation contract")
        if type(rows) is not tuple:
            raise TypeError("immutable raw state chunk required")
        if len(rows) > self._budget.max_rows:
            raise ResourceLimit("raw chunk exceeds the evidence row budget")
        # Validate on local state so a rejected suffix cannot advance the checkpoint.
        pending = deque(self._pending, maxlen=self._pending.maxlen)
        last = self._last
        added, emitted, reasons = {}, [], []
        for row in rows:
            witness = self._admit(row)
            previous = added.get(row.end_ns, self._seen.get(row.end_ns))
            if previous is not None:
                if previous != witness.manifest_id:
                    raise EvidenceError("revised raw observation requires a distinct tape vintage")
                continue
            if last is not None and (row.start_ns < last.end_ns or row.delivery_key <= last.delivery_key
                    or (row.start_ns - last.end_ns) % self._rule.frequency_ns):
                raise EvidenceError("raw observations require chronological fixed-grid delivery")
            if len(self._seen) + len(added) >= self._budget.max_rows:
                raise ResourceLimit("confirmation session exceeds the evidence row budget")
            added[row.end_ns] = witness.manifest_id
            gap = last is not None and last.end_ns != row.start_ns
            provenance = (last,) if gap else ()
            if gap:
                pending.clear()
            last = row
            expired = ()
            if row.label == "UNKNOWN" or row.expires_ns <= row.available_ns:
                pending.clear()
            else:
                if pending and pending[-1].label != row.label:
                    pending.clear()
                pending.append(row)
                # The bounded deque discards observations outside the new window.
                # A stale observation inside it can only break the earlier prefix.
                expired = tuple(item for item in pending if item.expires_ns <= row.available_ns)
                if expired:
                    discard = pending.index(expired[-1]) + 1
                    for _ in range(discard):
                        pending.popleft()
            if row.available_ns < self._rule_witness.ready_ns:
                continue
            label = row.label if len(pending) == self._rule.confirmations else "UNKNOWN"
            reason = (None if label != "UNKNOWN" else "EXPIRED_AT_DELIVERY" if row.expires_ns <= row.available_ns
                      else "SOURCE_STATE_UNKNOWN" if row.label == "UNKNOWN" else "GAP_RESET" if gap
                      else "STALE_PENDING_RESET" if expired else "CONFIRMATION_WARMUP")
            support = tuple(pending) or (row,)
            refs = [self._rule_witness]
            for item in (*support, *expired, *provenance):
                refs.extend((self._source.witness(item), *item.dependencies))
            dependencies = tuple(dict.fromkeys(refs))
            revision = digest(dict(rule=self._rule.identity, dependencies=[ref.identity for ref in dependencies],
                                   label=label, reason=reason, last=witness.manifest_id))
            emitted.append(QuickStateV1(row.start_ns,row.end_ns,row.known_ns,row.available_ns,row.sequence,
                row.expires_ns,revision,label,self._rule_witness.role,dependencies))
            reasons.append(reason)
        self._seen.update(added)
        self._pending, self._last = pending, last
        self._output.extend(emitted)
        self._reasons.extend(reasons)
        return tuple(emitted)

    def tape(self):
        context = QuickContextV1(self._rule.output_axis_id, self._rule.scope_id, tuple(self._output))
        return RegimeAxisTapeV1(context, self._rule.identity, "ASOF_ELIGIBLE", reasons=tuple(self._reasons))

    def checkpoint(self):
        fields = dict(schema=_CHECKPOINT, rule_id=self._rule.identity,
            rule_witness_id=self._rule_witness.identity, access_id=self._access.identity,
            budget=asdict(self._budget), last=asdict(self._last) if self._last is not None else None)
        arrays = dict(seen=self._seen.items(), pending=map(asdict, self._pending),
                      output=map(asdict, self._output), reasons=self._reasons)
        remaining = self._budget.max_total_bytes
        with StringIO() as output:
            def write(fragment):
                nonlocal remaining
                size = len(fragment) if fragment.isascii() else len(fragment.encode("utf-8"))
                if size > remaining:
                    raise ResourceLimit("confirmation checkpoint exceeds the evidence byte budget")
                remaining -= size
                output.write(fragment)

            write("{")
            for index, name in enumerate(sorted(fields.keys() | arrays.keys())):
                write(("," if index else "") + canonical(name) + ":")
                if name in arrays:
                    write("[")
                    rows = sorted(arrays[name]) if name == "seen" else arrays[name]
                    for row_index, row in enumerate(rows):
                        write(("," if row_index else "") + canonical(row))
                    write("]")
                else:
                    write(canonical(fields[name]))
            write("}")
            payload = output.getvalue()
        return Record(payload)

    @classmethod
    def resume(cls, checkpoint, *, expected_id, rule, rule_witness, access, budget=None):
        if type(checkpoint) is not Record or not _is_sha256(expected_id) or checkpoint.identity != expected_id:
            raise EvidenceError("exact registered confirmation checkpoint required")
        session = cls(rule=rule, rule_witness=rule_witness, access=access, budget=budget)
        if len(checkpoint.payload.encode()) > session._budget.max_total_bytes:
            raise ResourceLimit("confirmation checkpoint exceeds the evidence byte budget")
        data = checkpoint.data
        if (data.get("schema") not in (_CHECKPOINT, _LEGACY_CHECKPOINT) or data.get("rule_id") != rule.identity
                or data.get("rule_witness_id") != rule_witness.identity
                or data.get("access_id") != access.identity or data.get("budget") != asdict(session._budget)):
            raise EvidenceError("incompatible rule, source authority or cutoff for confirmation checkpoint")
        seen = dict(data["seen"])
        if (len(seen) != len(data["seen"]) or len(seen) > session._budget.max_rows
                or any(type(end) is not int or not _is_sha256(key) for end, key in seen.items())
                or len(data["pending"]) > rule.confirmations or len(data["output"]) > len(seen)):
            raise EvidenceError("invalid confirmation checkpoint dimensions")
        session._last = _decode_row(data["last"]) if data["last"] is not None else None
        session._pending.extend(_decode_row(row) for row in data["pending"])
        session._output = [_decode_row(row) for row in data["output"]]
        session._reasons = data["reasons"]
        if type(session._reasons) is not list or len(session._reasons) != len(session._output):
            raise EvidenceError("confirmation checkpoint status rows do not match emissions")
        if (data["schema"] == _LEGACY_CHECKPOINT and rule.confirmations > 1
                and (len(data["output"]) != len(seen) or "STALE_PENDING_RESET" in session._reasons)):
            raise EvidenceError("legacy confirmation checkpoint requires replay of the original raw state source")
        if bool(seen) != (session._last is not None):
            raise EvidenceError("checkpoint frontier differs from consumed raw identities")
        frontier = (session._last,) if session._last is not None else ()
        raw = (*session._pending, *frontier)
        for row in raw:
            if session._admit(row).manifest_id != seen.get(row.end_ns):
                raise EvidenceError("checkpoint buffer differs from consumed raw identities")
        if session._last is not None and session._last.end_ns != max(seen):
            raise EvidenceError("checkpoint frontier differs from consumed raw identities")
        for row in session._output:
            for dependency in row.dependencies:
                access.require(dependency)
        session._seen = seen
        session.tape()
        return session
