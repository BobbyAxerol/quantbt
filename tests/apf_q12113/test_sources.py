"""Synthetic source/security contracts; no strategy, financial engine or network."""

from dataclasses import FrozenInstanceError
from hashlib import sha256
import json
import pickle

import pytest

from quantbt.diagnostics.apf import safe_io
from quantbt.diagnostics.apf.contracts import EvidenceBudget, EvidenceBundle, EvidenceManifest
from quantbt.diagnostics.apf.errors import ArchiveSecurityError, EvidenceConflict, EvidenceError, ResourceLimit
from quantbt.diagnostics.apf.sources import (
    DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource,
)


def _bundle(run="run", *, status="COMMITTED", available=20, terminal=110.0):
    manifest = EvidenceManifest.from_dict(dict(
        schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="synthetic", producer_id="tests", run_id=run, revision="r1"),
        alpha=dict(family_id="family", version_id="v1", lineage_id="lineage", code_digest="a" * 64,
                   parameter_binding=dict(kind="STATIC", digest="b" * 64)),
        scope=dict(scope_id="account", kind="ACCOUNT", members=["account"], attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=0, end_ns=20, available_at_ns=available, watermark_ns=20,
                   calendar="UTC", frequency_ns=10),
        stage="research", execution_environment="synthetic", promotion_stage="NOT_PROMOTED",
        evidence_role="strict_OOS", observation_status="original", status=status,
        economics=dict(native_currency="USD", risk_numeraire="USD", capital_basis="account",
                       valuation_basis="net_mtm", flow_contract="ATTESTED_NONE", flow_attestation="c" * 64,
                       execution_profile="synthetic", account_profile="synthetic", fee_profile="net",
                       funding_profile="net"),
        reconciliation="RECONCILED", source_revisions=[dict(source_id="marks", revision="r1",
            kind="valuation", depends_on=[], independent=True)], supersedes=None,
        worker_attempt="worker1", research_attempt="research1"))
    return EvidenceBundle.from_frames(manifest, economic_path=[
        dict(time_ns=5, equity=100.0), dict(time_ns=15, equity=terminal)])


def _json(value, *, pretty=False):
    return json.dumps(value, sort_keys=True, allow_nan=False,
                      indent=2 if pretty else None).encode("utf-8")


def _envelope(root, envelope):
    raw = _json(envelope)
    (root / "manifest.json").write_bytes(raw)
    (root / "COMMITTED").write_text(sha256(raw).hexdigest() + "\n", encoding="ascii")
    return raw


def _directory(root, bundle, *, pretty=False, payload=None):
    (root / "tables").mkdir(parents=True)
    rows = bundle.record.data["tables"]["economic_path"]
    raw = _json(rows, pretty=pretty) if payload is None else payload
    (root / "tables" / "economic_path.json").write_bytes(raw)
    envelope = dict(schema="quantbt.apf_directory.v1", manifest=bundle.manifest.record.data,
        tables=dict(economic_path=dict(path="tables/economic_path.json", format="json",
            sha256=sha256(raw).hexdigest(), bytes=len(raw), rows=len(rows), columns=sorted(rows[0]))))
    _envelope(root, envelope)
    return envelope


class _Resolver:
    def __init__(self, bundle):
        self.bundle, self.calls = bundle, []

    def manifests(self):
        return (self.bundle.manifest,)

    def resolve(self, key):
        self.calls.append(key)
        return self.bundle


def test_folder_frame_resolver_parity_and_requested_order(tmp_path):
    first, second = _bundle("a"), _bundle("b")
    root = tmp_path / "archive"
    _directory(root / "a", first)
    _directory(root / "b", second, pretty=True)
    keys = (second.manifest.key, first.manifest.key)
    folder = DirectoryEvidenceSource(root)
    memory = InMemoryEvidenceSource((first, second))
    assert folder.protected_roots == (str(root),)
    assert folder.catalog(20).identity == memory.catalog(20).identity
    assert tuple(b.identity for b in folder.catalog(20).snapshot(keys)) == (
        second.identity, first.identity)
    resolver = _Resolver(first)
    catalog = ResolverEvidenceSource(resolver).catalog(20)
    assert resolver.calls == []
    assert catalog.snapshot((first.manifest.key,)) == (first,)
    assert resolver.calls == [first.manifest.key]


def test_catalog_and_bundle_are_detached_immutable_values():
    bundle = _bundle()
    catalog = InMemoryEvidenceSource((bundle, bundle)).catalog(20)
    assert len(catalog.manifests) == 1
    data = catalog.manifests[0].record.data
    data["key"]["run_id"] = "changed"
    snapshot = catalog.snapshot((bundle.manifest.key,))
    snapshot[0].record.data["tables"]["economic_path"].clear()
    assert catalog.snapshot((bundle.manifest.key,))[0].identity == bundle.identity
    with pytest.raises(FrozenInstanceError):
        catalog.manifests = ()


def test_manifest_first_cutoff_does_not_read_heavy_tables(tmp_path):
    bundle = _bundle(available=30)
    root = tmp_path / "run"
    _directory(root, bundle)
    (root / "tables" / "economic_path.json").unlink()
    source = DirectoryEvidenceSource(root)
    assert source.catalog(29).manifests == ()
    assert source.catalog(29).snapshot(()) == ()
    catalog = source.catalog(30)
    assert catalog.manifests == (bundle.manifest,)
    with pytest.raises(ArchiveSecurityError):
        catalog.snapshot((bundle.manifest.key,))


def test_conflicting_eligible_key_is_rejected_even_when_not_requested(tmp_path):
    selected, duplicate, conflict = _bundle("selected"), _bundle("duplicate"), _bundle("duplicate", terminal=90.0)
    for name, bundle in (("selected", selected), ("one", duplicate), ("two", conflict)):
        _directory(tmp_path / name, bundle)
    with pytest.raises(EvidenceConflict):
        DirectoryEvidenceSource(tmp_path).catalog(20)
    with pytest.raises(EvidenceConflict):
        InMemoryEvidenceSource((selected, duplicate, conflict)).catalog(20)


def test_duplicate_runs_use_semantic_not_transport_identity(tmp_path):
    bundle = _bundle()
    _directory(tmp_path / "one", bundle)
    _directory(tmp_path / "two", bundle, pretty=True)
    catalog = DirectoryEvidenceSource(tmp_path).catalog(20)
    assert catalog.manifests == (bundle.manifest,)
    assert catalog.snapshot((bundle.manifest.key,)) == (bundle,)


@pytest.mark.parametrize("member", ["../outside.json", "/tmp/outside.json", "tables/../x.json",
    "tables//x.json", "./x.json", "file:///tmp/x.json", "https://example.invalid/x", "tables\\x.json"])
def test_archive_member_paths_are_strictly_relative(tmp_path, member):
    envelope = _directory(tmp_path / "run", _bundle())
    envelope["tables"]["economic_path"]["path"] = member
    _envelope(tmp_path / "run", envelope)
    with pytest.raises(ArchiveSecurityError):
        DirectoryEvidenceSource(tmp_path / "run").catalog(20)


def test_archive_refuses_a_sealed_non_json_manifest(tmp_path):
    envelope = _directory(tmp_path / "run", _bundle())
    raw = pickle.dumps(envelope)
    root = tmp_path / "run"
    (root / "manifest.json").write_bytes(raw)
    (root / "COMMITTED").write_text(sha256(raw).hexdigest() + "\n", encoding="ascii")
    with pytest.raises(EvidenceError, match="bounded UTF-8 JSON required"):
        DirectoryEvidenceSource(root).catalog(20)


@pytest.mark.parametrize("payload", [b'{"x":1,"x":2}', b'{"x":{"y":1,"y":2}}',
    b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}', b'{"x":1e999}'])
def test_strict_json_rejects_duplicate_and_nonfinite_fields(payload):
    with pytest.raises(EvidenceError):
        safe_io.strict_json(payload)


def test_table_json_rejects_nested_duplicate_fields(tmp_path):
    root = tmp_path / "run"
    _directory(root, _bundle(), payload=b'[{"equity":100,"equity":101,"time_ns":5},{"equity":110,"time_ns":15}]')
    catalog = DirectoryEvidenceSource(root).catalog(20)
    with pytest.raises(EvidenceError):
        catalog.snapshot((_bundle().manifest.key,))


@pytest.mark.parametrize("status,allowed", [("COMMITTED", False), ("SEALED_PREFIX", True)])
def test_append_only_sealed_prefix_is_exact_and_immutable(tmp_path, status, allowed):
    bundle = _bundle(status=status)
    root = tmp_path / "run"
    _directory(root, bundle)
    catalog = DirectoryEvidenceSource(root).catalog(20)
    table = root / "tables" / "economic_path.json"
    original = table.read_bytes()
    table.write_bytes(original + b"\nnot-yet-committed")
    if allowed:
        assert catalog.snapshot((bundle.manifest.key,)) == (bundle,)
    else:
        with pytest.raises(EvidenceError):
            catalog.snapshot((bundle.manifest.key,))
    table.write_bytes(original.replace(b"110.0", b"111.0"))
    with pytest.raises(EvidenceError):
        catalog.snapshot((bundle.manifest.key,))


def test_incomplete_commit_and_changed_commit_are_rejected(tmp_path):
    bundle = _bundle()
    root = tmp_path / "run"
    envelope = _directory(root, bundle)
    catalog = DirectoryEvidenceSource(root).catalog(20)
    envelope["manifest"]["worker_attempt"] = "changed"
    _envelope(root, envelope)
    with pytest.raises(EvidenceConflict):
        catalog.snapshot((bundle.manifest.key,))
    (root / "COMMITTED").unlink()
    with pytest.raises(EvidenceError):
        DirectoryEvidenceSource(root).catalog(20)


def test_symlink_root_parent_and_table_parent_are_rejected(tmp_path):
    bundle = _bundle()
    root = tmp_path / "real" / "run"
    _directory(root, bundle)
    (tmp_path / "linked").symlink_to(tmp_path / "real", target_is_directory=True)
    with pytest.raises(ArchiveSecurityError):
        DirectoryEvidenceSource(tmp_path / "linked" / "run").catalog(20)
    catalog = DirectoryEvidenceSource(root).catalog(20)
    (root / "tables").rename(root / "original_tables")
    (root / "tables").symlink_to(root / "original_tables", target_is_directory=True)
    with pytest.raises(ArchiveSecurityError):
        catalog.snapshot((bundle.manifest.key,))


def test_parent_symlink_swap_at_open_cannot_escape(tmp_path, monkeypatch):
    bundle = _bundle()
    root = tmp_path / "run"
    _directory(root, bundle)
    catalog = DirectoryEvidenceSource(root).catalog(20)
    original_open = safe_io.os.open
    swapped = []

    def swap(name, flags, *args, **kwargs):
        if name == "tables" and not swapped:
            swapped.append(True)
            (root / "tables").rename(root / "old_tables")
            (root / "tables").symlink_to(root / "old_tables", target_is_directory=True)
        return original_open(name, flags, *args, **kwargs)

    monkeypatch.setattr(safe_io.os, "open", swap)
    with pytest.raises(ArchiveSecurityError):
        catalog.snapshot((bundle.manifest.key,))
    assert swapped == [True]


def test_exact_limits_and_global_duplicate_root_budget(tmp_path):
    bundle = _bundle()
    root = tmp_path / "run"
    envelope = _directory(root, bundle)
    raw = (root / "manifest.json").read_bytes()
    artifact_size = envelope["tables"]["economic_path"]["bytes"]
    exact = EvidenceBudget(max_manifest_bytes=len(raw), max_artifact_bytes=artifact_size,
                           max_total_bytes=len(raw) + artifact_size + 130, max_rows=2, max_scan_entries=3)
    assert DirectoryEvidenceSource(root, budget=exact).catalog(20).snapshot((bundle.manifest.key,)) == (bundle,)
    with pytest.raises(ResourceLimit):
        DirectoryEvidenceSource((root, root), budget=exact).catalog(20)
    with pytest.raises(ResourceLimit):
        DirectoryEvidenceSource(root, budget=EvidenceBudget(max_artifact_bytes=artifact_size - 1)).catalog(20)
    with pytest.raises(ResourceLimit):
        DirectoryEvidenceSource(root, budget=EvidenceBudget(max_scan_entries=2)).catalog(20)
    with pytest.raises(ResourceLimit):
        DirectoryEvidenceSource(root, budget=EvidenceBudget(max_rows=1)).catalog(20)


def test_resolver_cannot_relabel_manifest_or_return_uri():
    bundle = _bundle()
    resolver = _Resolver(bundle)
    catalog = ResolverEvidenceSource(resolver).catalog(20)
    resolver.bundle = _bundle("different")
    with pytest.raises(EvidenceConflict):
        catalog.snapshot((bundle.manifest.key,))
    resolver.resolve = lambda key: "https://example.invalid/evidence.json"
    with pytest.raises(EvidenceError):
        catalog.snapshot((bundle.manifest.key,))


def test_global_snapshot_rows_and_catalog_run_limits():
    first, second = _bundle("a"), _bundle("b")
    source = InMemoryEvidenceSource((first, second), budget=EvidenceBudget(max_rows=3))
    with pytest.raises(ResourceLimit):
        source.catalog(20).snapshot((first.manifest.key, second.manifest.key))
    with pytest.raises(ResourceLimit):
        InMemoryEvidenceSource((first, second), budget=EvidenceBudget(max_runs=1)).catalog(20)
    with pytest.raises(EvidenceError):
        source.catalog(20).snapshot((first.manifest.key, first.manifest.key))
