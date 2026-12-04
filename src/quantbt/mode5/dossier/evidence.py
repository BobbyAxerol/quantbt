"""Verified source snapshots and exact, independently registered matrix rosters."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from math import isfinite
from operator import itemgetter
import os
from pathlib import Path
import stat

from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from .records import Record, pointer, require_text

KINDS = ("parameter_representation", "candidate_environment", "center_neighbor_environment",
         "environment_environment", "recipe_split_seed", "execution_stress")
_READ_BLOCK = 1024 * 1024
_DEFAULT_MAX_BYTES = 64 * 1024**2


class EvidenceCatalogLimit(ValueError):
    """The approved source or aggregate intake size exceeds its byte cap."""


def _invalid_constant(value):
    raise ValueError(f"nonfinite evidence JSON value: {value}")


def _finite_float(value):
    result = float(value)
    if not isfinite(result):
        _invalid_constant(value)
    return result


def _ordered_object(items):
    # The decoder owns this temporary list. Stable sorting keeps the last
    # value for repeated keys while giving distinct keys deterministic order.
    items.sort(key=itemgetter(0))
    return dict(items)


def _detach_json(value):
    # Decoding creates a tree of built-in JSON values. Only containers
    # need copying, and they have no shared children to memoize.
    kind = type(value)
    if kind is dict:
        return {key: _detach_json(item) for key, item in value.items()}
    if kind is list:
        return [_detach_json(item) for item in value]
    return value


def _detach_deep_json(value):
    if type(value) not in (dict, list):
        return value

    def entries(container):
        return iter(container.items()) if type(container) is dict else enumerate(container)

    result = type(value)()
    pending = [(entries(value), result)]
    while pending:
        source, target = pending[-1]
        for key, item in source:
            kind = type(item)
            copied = kind() if kind in (dict, list) else item
            if type(target) is dict:
                target[key] = copied
            else:
                target.append(copied)
            if copied is not item:
                pending.append((entries(item), copied))
                break
        else:
            pending.pop()
    return result


def _source_bytes(source, *, materialize):
    path = Path(source.path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected regular input: {path}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != source.bytes:
            raise ValueError("evidence content changed")
        if materialize:
            payload = stream.read(source.bytes + 1)
            if len(payload) != source.bytes or sha256(payload).hexdigest() != source.sha256:
                raise ValueError("evidence changed during read")
            return payload
        digest = sha256()
        remaining = source.bytes
        while remaining:
            chunk = stream.read(min(_READ_BLOCK, remaining))
            if not chunk:
                break
            digest.update(chunk)
            remaining -= len(chunk)
        if remaining or stream.read(1) or digest.hexdigest() != source.sha256:
            raise ValueError("source changed since the verified snapshot")


@dataclass(frozen=True)
class Source:
    source_id: str
    path: str
    sha256: str
    bytes: int
    witness: AccessWitness

    def __post_init__(self):
        require_text(self.source_id)
        if (len(self.sha256) != 64 or any(c not in "0123456789abcdef" for c in self.sha256)
                or type(self.bytes) is not int or self.bytes < 0
                or not isinstance(self.witness, AccessWitness)):
            raise ValueError("typed content/access identity required")


class EvidenceCatalog:
    """One verified immutable snapshot per source, scoped to one assembly."""
    def __init__(self, sources, policy, *, max_source_bytes=_DEFAULT_MAX_BYTES, max_total_bytes=_DEFAULT_MAX_BYTES):
        sources = tuple(sources)
        if not isinstance(policy, AccessPolicy) or policy.purpose != "diagnostic":
            raise ValueError("diagnostic access required")
        if not sources or len({s.source_id for s in sources}) != len(sources):
            raise ValueError("distinct source identities required")
        if any(type(cap) is not int or cap < 1 for cap in (max_source_bytes, max_total_bytes)):
            raise ValueError("positive evidence catalog byte caps required")
        for source in sources:
            policy.require(source.witness)
        if any(source.bytes > max_source_bytes for source in sources):
            raise EvidenceCatalogLimit("evidence catalog source byte cap exceeded")
        if sum(source.bytes for source in sources) > max_total_bytes:
            raise EvidenceCatalogLimit("evidence catalog aggregate byte cap exceeded")
        self._sources, self._records = {}, {}
        self.policy = policy
        for source in sources:
            payload = _source_bytes(source, materialize=True)
            self._sources[source.source_id] = source
            self._records[source.source_id] = json.loads(payload, parse_constant=_invalid_constant,
                parse_float=_finite_float, object_pairs_hook=_ordered_object)
            del payload  # Release the consumed buffer before reading the next source.

    def read(self, source_id, path=""):
        value = pointer(self._records[source_id], path)
        try:
            return _detach_json(value)
        except RecursionError:
            pass
        # Release the failed copy frames before retrying an admitted deep tree.
        return _detach_deep_json(value)

    def verify_current(self):
        for source in self._sources.values():
            try:
                _source_bytes(source, materialize=False)
            except ValueError as error:
                raise ValueError("source changed since the verified snapshot") from error

    def ref(self, source_id, path=""):
        pointer(self._records[source_id], path)
        return {"source": source_id, "pointer": path,
                "sha256": self._sources[source_id].sha256}

    @property
    def manifest(self):
        return Record.of({"sources": [asdict(s) for s in self._sources.values()],
                          "access": asdict(self.policy)})

    def require_ref(self, ref):
        if ref != self.ref(ref["source"], ref["pointer"]):
            raise ValueError("reference digest mismatch")
        return self.read(ref["source"], ref["pointer"])


@dataclass(frozen=True)
class Matrix:
    record: Record

    @classmethod
    def assemble(cls, kind, roster, catalog):
        if kind not in KINDS or not isinstance(roster, Record):
            raise ValueError("typed matrix/roster required")
        expected = roster.data
        if expected.get("kind") != kind:
            raise ValueError("wrong roster kind")
        entries = expected["entries"]
        ids = [e["row_id"] for e in entries]
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("distinct expected rows required")
        rows = []
        for entry in entries:
            require_text(entry["row_id"])
            raw = catalog.require_ref(entry["ref"])
            rows.append({**entry, "value": raw})
        return cls(Record.of({"kind": kind, "roster_id": roster.identity,
                              "roster": expected, "rows": rows}))

    def verify(self, roster, catalog):
        if self != self.assemble(self.record.data["kind"], roster, catalog):
            raise ValueError("omitted, altered, reordered or extra matrix row")


def reconcile_rosters(rosters, registered_inventory):
    """Inventory must be frozen independently, not derived from retained successes."""
    actual = {r.data["kind"]: [e["row_id"] for e in r.data["entries"]] for r in rosters}
    if len(rosters) != len(KINDS) or actual != registered_inventory.data:
        raise ValueError("six expected matrix rosters must reconcile exactly")
