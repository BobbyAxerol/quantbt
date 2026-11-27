"""Manifest-first APF catalogs and bounded immutable source snapshots.

Sources implement pinned_run_set only: catalogs expose every eligible revision,
and callers request exact RunKeys. No source chooses a latest or winning run.
Resolver code is a trusted caller plugin, not a URL loader or execution sandbox.
"""

from dataclasses import dataclass, field
from hashlib import sha256
import os
from typing import Iterable, Protocol

from quantbt.mode5.dossier.records import Record

from .contracts import (BUNDLE_SCHEMA, TABLES, EvidenceBudget, EvidenceBundle,
                        EvidenceManifest, RunKey, integer, sha)
from .errors import EvidenceConflict, EvidenceError, ResourceLimit
from .safe_io import ByteBudget, decode_json, decode_table, open_root, relative_parts, root_path


DIRECTORY_SCHEMA = "quantbt.apf_directory.v1"


class EvidenceSource(Protocol):
    protected_roots: tuple[str, ...]

    def catalog(self, asof_ns: int, selection_mode: str = "pinned_run_set") -> "Catalog": ...


class EvidenceResolver(Protocol):
    """The trusted plugin must bind each RunKey to immutable semantic content."""

    def manifests(self) -> Iterable[EvidenceManifest]: ...

    def resolve(self, key: RunKey) -> EvidenceBundle: ...


def _budget(value):
    if not isinstance(value, EvidenceBudget):
        raise EvidenceError("typed EvidenceBudget required")
    value.__post_init__()
    return value


def _bounded(values, maximum, name):
    try:
        iterator = iter(values)
    except TypeError as error:
        raise EvidenceError("iterable " + name + " required") from error
    rows = []
    for value in iterator:
        if len(rows) >= maximum:
            raise ResourceLimit(name + " budget exceeded; nothing truncated")
        rows.append(value)
    return tuple(rows)


def _manifest(value, budget):
    if not isinstance(value, EvidenceManifest):
        raise EvidenceError("resolver/catalog entries must be EvidenceManifest values")
    if len(value.record.payload.encode("utf-8")) > budget.max_manifest_bytes:
        raise ResourceLimit("manifest byte budget exceeded")
    copied = EvidenceManifest(Record(value.record.payload))
    if "table_digest" not in copied.record.data:
        raise EvidenceError("source manifest requires a semantic table digest before catalog admission")
    if copied.identity != value.identity:
        raise EvidenceConflict("manifest identity differs from immutable content")
    return copied


def _eligible(manifest, asof_ns):
    clock = manifest.record.data["clock"]
    return clock["available_at_ns"] <= asof_ns and clock["watermark_ns"] <= asof_ns


def _request(asof_ns, selection_mode):
    integer(asof_ns, "catalog as-of")
    if selection_mode != "pinned_run_set":
        raise EvidenceError("source catalogs require pinned_run_set; choose exact RunKeys explicitly")


def _bundle(value, manifest, budget, usage):
    if not isinstance(value, EvidenceBundle):
        raise EvidenceError("resolver must return EvidenceBundle, never paths or URIs")
    payload = value.record.payload
    if len(payload.encode("utf-8")) > budget.max_total_bytes:
        raise ResourceLimit("bundle byte budget exceeded")
    copied = EvidenceBundle(Record(payload))
    if copied.identity != value.identity or copied.manifest.identity != manifest.identity:
        raise EvidenceConflict("resolved bundle differs from the catalog's immutable identity")
    tables = copied.record.data["tables"]
    usage.take(len(manifest.record.payload.encode("utf-8")))
    rows = 0
    for table in tables.values():
        rows += len(table)
        if rows > budget.max_rows:
            raise ResourceLimit("bundle row budget exceeded; nothing truncated")
        size = len(Record.of({"rows": table}).payload.encode("utf-8"))
        if size > budget.max_artifact_bytes:
            raise ResourceLimit("table byte budget exceeded; nothing truncated")
        usage.take(size)
    return copied, rows


@dataclass(frozen=True)
class _MemoryEntry:
    manifest: EvidenceManifest
    bundle: EvidenceBundle
    rows: int
    bytes: int
    max_table_bytes: int

    def load(self, budget, usage):
        # Admission already detached and validated this immutable Record. Only
        # accounting for the current request's resource budget repeats here.
        if self.rows > budget.max_rows or self.max_table_bytes > budget.max_artifact_bytes:
            raise ResourceLimit("prepared evidence exceeds current request budget")
        if len(self.manifest.record.payload.encode()) > budget.max_manifest_bytes:
            raise ResourceLimit("prepared manifest exceeds current request budget")
        usage.take(self.bytes)
        return self.bundle, self.rows


@dataclass(frozen=True)
class _ResolverEntry:
    manifest: EvidenceManifest
    resolver: EvidenceResolver = field(repr=False, compare=False)

    def load(self, budget, usage):
        return _bundle(self.resolver.resolve(self.manifest.key), self.manifest, budget, usage)


@dataclass(frozen=True)
class _DirectoryEntry:
    manifest: EvidenceManifest
    root: str
    relative: str | None
    root_identity: tuple
    directory_identity: tuple
    envelope_digest: str
    envelope_bytes: int
    tables: Record

    def load(self, budget, usage):
        with open_root(self.root) as root:
            if root.identity != self.root_identity:
                raise EvidenceConflict("archive root changed since catalog discovery")
            if self.relative is None:
                result = self._read(root, budget, usage)
            else:
                with root.directory(self.relative) as directory:
                    result = self._read(directory, budget, usage)
        with open_root(self.root) as current:
            if current.identity != self.root_identity:
                raise EvidenceConflict("archive root changed while reading the snapshot")
        return result

    def _read(self, directory, budget, usage):
        if directory.identity != self.directory_identity:
            raise EvidenceConflict("run directory changed since catalog discovery")
        _commit(directory, usage, expected=self.envelope_digest)
        raw_manifest = directory.read_bytes("manifest.json", max_bytes=budget.max_manifest_bytes, budget=usage,
            expected_bytes=self.envelope_bytes, expected_sha256=self.envelope_digest)
        loaded = EvidenceManifest.from_dict(decode_json(raw_manifest)["manifest"])
        if loaded.identity != self.manifest.identity:
            raise EvidenceConflict("loaded manifest differs from admitted catalog metadata")
        tables, rows = {}, 0
        prefix = self.manifest.record.data["status"] == "SEALED_PREFIX"
        for name, descriptor in self.tables.data.items():
            raw = directory.read_bytes(descriptor["path"], max_bytes=budget.max_artifact_bytes,
                budget=usage, expected_bytes=descriptor["bytes"],
                expected_sha256=descriptor["sha256"], prefix=prefix)
            table = decode_table(raw, rows=descriptor["rows"], columns=descriptor["columns"],
                                 max_rows=budget.max_rows - rows)
            rows += len(table)
            if rows > budget.max_rows:
                raise ResourceLimit("bundle row budget exceeded; nothing truncated")
            tables[name] = table
        result = EvidenceBundle(Record.of(dict(schema=BUNDLE_SCHEMA,
            manifest=loaded.record.data, tables=tables)))
        if result.manifest.identity != self.manifest.identity:
            raise EvidenceConflict("loaded bundle differs from admitted catalog metadata")
        _commit(directory, usage, expected=self.envelope_digest)
        return result, rows


@dataclass(frozen=True)
class Catalog:
    """Immutable metadata; snapshot materializes exact keys, without pagination."""

    manifests: tuple[EvidenceManifest, ...]
    asof_ns: int
    selection_mode: str
    _groups: tuple = field(repr=False)
    _budget: EvidenceBudget = field(repr=False)
    _content_identities: tuple = field(repr=False)

    @property
    def identity(self):
        return Record.of(dict(schema="quantbt.apf_catalog.v1", asof_ns=self.asof_ns,
            selection_mode=self.selection_mode,
            manifests=[manifest.record.data for manifest in self.manifests])).identity

    def snapshot(self, keys) -> tuple[EvidenceBundle, ...]:
        requested = _bounded(keys, self._budget.max_runs, "requested run count")
        if any(not isinstance(key, RunKey) for key in requested):
            raise EvidenceError("snapshots require exact typed RunKeys, never paths or URIs")
        if len(set(requested)) != len(requested):
            raise EvidenceError("duplicate requested RunKeys are ambiguous")
        groups = {manifest.key: entries for manifest, entries in zip(self.manifests, self._groups)}
        identities = {manifest.key: identity for manifest, identity
                      in zip(self.manifests, self._content_identities)}
        if any(key not in groups for key in requested):
            raise EvidenceError("requested run is absent or unavailable at the catalog cutoff")
        usage = ByteBudget(self._budget.max_total_bytes)
        result, total_rows = [], 0
        for key in requested:
            retained = None
            for entry in groups[key]:
                bundle, rows = entry.load(self._budget, usage)
                if identities[key] is not None and bundle.identity != identities[key]:
                    raise EvidenceConflict("run content changed since duplicate reconciliation")
                total_rows += rows
                if total_rows > self._budget.max_rows:
                    raise ResourceLimit("snapshot row budget exceeded; nothing truncated")
                if retained is not None and bundle.identity != retained.identity:
                    raise EvidenceConflict("one RunKey has conflicting semantic table content")
                retained = bundle
            result.append(retained)
        return tuple(result)


def _catalog(entries, asof_ns, selection_mode, budget, usage=None, *, admit_manifest=None):
    usage = usage if usage is not None else ByteBudget(budget.max_total_bytes)
    groups = {}
    for entry in entries:
        manifest = entry.manifest
        if not _eligible(manifest, asof_ns):
            continue
        if admit_manifest is not None and not admit_manifest(manifest):
            continue
        prior = groups.setdefault(manifest.key, [])
        if prior and prior[0].manifest.identity != manifest.identity:
            raise EvidenceConflict("one RunKey has conflicting manifest content")
        if isinstance(entry, _MemoryEntry):
            for old in prior:
                if isinstance(old, _MemoryEntry) and old.bundle.identity != entry.bundle.identity:
                    raise EvidenceConflict("one RunKey has conflicting semantic table content")
            if prior:
                continue
        prior.append(entry)
        if len(groups) > budget.max_runs:
            raise ResourceLimit("catalog run budget exceeded; nothing truncated")
    ordered = tuple(sorted(groups))
    identities, checked_rows = [], 0
    for key in ordered:
        group = groups[key]
        identity = group[0].bundle.identity if isinstance(group[0], _MemoryEntry) else None
        # Reconcile duplicates within the catalog's admitted manifest set.
        # An ordinary catalog still checks every eligible key.
        if len(group) > 1:
            for entry in group:
                bundle, rows = entry.load(budget, usage)
                checked_rows += rows
                if checked_rows > budget.max_rows:
                    raise ResourceLimit("duplicate reconciliation row budget exceeded")
                if identity is not None and bundle.identity != identity:
                    raise EvidenceConflict("one eligible RunKey has conflicting semantic content")
                identity = bundle.identity
        identities.append(identity)
    return Catalog(tuple(groups[key][0].manifest for key in ordered), asof_ns, selection_mode,
                   tuple(tuple(groups[key]) for key in ordered), budget, tuple(identities))


class InMemoryEvidenceSource:
    protected_roots = ()

    def __init__(self, bundles, *, budget=EvidenceBudget()):
        self.budget = _budget(budget)
        usage = ByteBudget(self.budget.max_total_bytes)
        entries = []
        for bundle in _bounded(bundles, self.budget.max_scan_entries, "source entry count"):
            if not isinstance(bundle, EvidenceBundle):
                raise EvidenceError("in-memory sources require EvidenceBundle values")
            if len(bundle.record.payload.encode("utf-8")) > self.budget.max_total_bytes:
                raise ResourceLimit("bundle byte budget exceeded")
            usage.take(len(bundle.record.payload.encode("utf-8")))
            copied = EvidenceBundle(Record(bundle.record.payload))
            manifest = _manifest(copied.manifest, self.budget)
            admission = ByteBudget(self.budget.max_total_bytes)
            copied, rows = _bundle(copied, manifest, self.budget, admission)
            maximum = max(len(Record.of({"rows":r}).payload.encode()) for r in copied.record.data["tables"].values())
            entries.append(_MemoryEntry(manifest, copied, rows, admission.used, maximum))
        self._entries = tuple(entries)

    def catalog(self, asof_ns, selection_mode="pinned_run_set", *, admit_manifest=None):
        _request(asof_ns, selection_mode)
        return _catalog(self._entries, asof_ns, selection_mode, self.budget, admit_manifest=admit_manifest)


class ResolverEvidenceSource:
    def __init__(self, resolver: EvidenceResolver, *, budget=EvidenceBudget()):
        if not callable(getattr(resolver, "manifests", None)) or not callable(getattr(resolver, "resolve", None)):
            raise EvidenceError("trusted resolver must implement manifests() and resolve(RunKey)")
        self.resolver, self.budget = resolver, _budget(budget)
        self.protected_roots = tuple(root_path(root) for root in _bounded(
            getattr(resolver, "protected_roots", ()), self.budget.max_scan_entries, "resolver protected roots"))

    def catalog(self, asof_ns, selection_mode="pinned_run_set", *, admit_manifest=None):
        _request(asof_ns, selection_mode)
        usage = ByteBudget(self.budget.max_total_bytes)
        entries = []
        for value in _bounded(self.resolver.manifests(), self.budget.max_scan_entries, "resolver manifest count"):
            manifest = _manifest(value, self.budget)
            usage.take(len(manifest.record.payload.encode("utf-8")))
            if _eligible(manifest, asof_ns):
                entries.append(_ResolverEntry(manifest, self.resolver))
        return _catalog(entries, asof_ns, selection_mode, self.budget, usage, admit_manifest=admit_manifest)


def _commit(directory, usage, *, expected=None):
    raw = directory.read_bytes("COMMITTED", max_bytes=65, budget=usage)
    try:
        value = raw.decode("ascii")
    except UnicodeError as error:
        raise EvidenceError("COMMITTED must contain the envelope SHA256") from error
    if value.endswith("\n"):
        value = value[:-1]
    sha(value)
    if expected is not None and value != expected:
        raise EvidenceConflict("commit watermark changed since catalog discovery")
    return value


def _descriptors(value, budget):
    if type(value) is not dict or not set(value) <= TABLES or "economic_path" not in value:
        raise EvidenceError("known table descriptors including economic_path required")
    paths, rows, size = set(), 0, 0
    for descriptor in value.values():
        if type(descriptor) is not dict or set(descriptor) != {"path", "format", "sha256", "bytes", "rows", "columns"}:
            raise EvidenceError("exact APF JSON table descriptor required")
        path = descriptor["path"]
        relative_parts(path)
        if path in {"manifest.json", "COMMITTED"} or path in paths:
            raise EvidenceError("distinct non-control table paths required")
        paths.add(path)
        if descriptor["format"] != "json":
            raise EvidenceError("only JSON table arrays are supported; no executable deserialization")
        sha(descriptor["sha256"])
        integer(descriptor["bytes"], "artifact bytes", minimum=0)
        integer(descriptor["rows"], "artifact rows", minimum=0)
        columns = descriptor["columns"]
        if type(columns) is not list or any(type(name) is not str or not name for name in columns):
            raise EvidenceError("explicit JSON table column names required")
        if len(set(columns)) != len(columns):
            raise EvidenceError("duplicate table columns")
        rows += descriptor["rows"]
        size += descriptor["bytes"]
        if descriptor["bytes"] > budget.max_artifact_bytes or size > budget.max_total_bytes:
            raise ResourceLimit("declared artifact byte budget exceeded")
        if rows > budget.max_rows:
            raise ResourceLimit("declared table row budget exceeded")
    return Record.of(value)


class DirectoryEvidenceSource:
    """A run directory or bounded tree of run directories; never execute files."""

    def __init__(self, root, *, budget=EvidenceBudget()):
        self.budget = _budget(budget)
        roots = (root,) if isinstance(root, (str, os.PathLike)) else _bounded(
            root, self.budget.max_scan_entries, "archive root count")
        if not roots:
            raise EvidenceError("at least one caller-authorized archive root required")
        self.roots = tuple(root_path(value) for value in roots)
        self.protected_roots = tuple(dict.fromkeys(self.roots))

    def catalog(self, asof_ns, selection_mode="pinned_run_set", *, admit_manifest=None):
        _request(asof_ns, selection_mode)
        usage = ByteBudget(self.budget.max_total_bytes)
        entries = []
        scanned = 0
        for path in self.roots:
            with open_root(path) as root:
                pending = [None]
                while pending:
                    relative = pending.pop()
                    if relative is None:
                        children, entry = self._inspect(root, path, relative, root.identity, usage, asof_ns,
                                                        self.budget.max_scan_entries - scanned)
                    else:
                        with root.directory(relative) as directory:
                            children, entry = self._inspect(directory, path, relative, root.identity, usage, asof_ns,
                                                            self.budget.max_scan_entries - scanned)
                    scanned += len(children)
                    if entry is not None:
                        entries.append(entry)
                    if any(name == "manifest.json" for name, _ in children):
                        continue
                    for name, is_directory in reversed(children):
                        if is_directory:
                            pending.append(name if relative is None else relative + "/" + name)
                with open_root(path) as current:
                    if current.identity != root.identity:
                        raise EvidenceConflict("archive root changed during catalog discovery")
        return _catalog(entries, asof_ns, selection_mode, self.budget, usage, admit_manifest=admit_manifest)

    def _inspect(self, directory, path, relative, root_identity, usage, asof_ns, remaining):
        children = directory.entries(remaining)
        names = {name for name, _ in children}
        if not {"manifest.json", "COMMITTED"} & names:
            return children, None
        if not {"manifest.json", "COMMITTED"} <= names:
            raise EvidenceError("incomplete run directory: manifest and COMMITTED are both required")
        committed = _commit(directory, usage)
        raw = directory.read_bytes("manifest.json", max_bytes=self.budget.max_manifest_bytes,
                                   budget=usage, expected_sha256=committed)
        envelope = decode_json(raw)
        if (type(envelope) is not dict or set(envelope) != {"schema", "manifest", "tables"}
                or envelope["schema"] != DIRECTORY_SCHEMA):
            raise EvidenceError("exact apf_directory.v1 envelope required")
        try:
            manifest = _manifest(EvidenceManifest.from_dict(envelope["manifest"]), self.budget)
        except (KeyError, TypeError, AttributeError) as error:
            raise EvidenceError("complete typed directory manifest required") from error
        if not _eligible(manifest, asof_ns):
            return children, None
        tables = _descriptors(envelope["tables"], self.budget)
        _commit(directory, usage, expected=committed)
        return children, _DirectoryEntry(manifest, path, relative, root_identity,
            directory.identity, sha256(raw).hexdigest(), len(raw), tables)
