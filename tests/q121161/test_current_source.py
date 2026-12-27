from dataclasses import FrozenInstanceError
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

import pytest

from tools.q121_runtime import current_source as guard


def test_exact_current_source_is_not_a_reissued_financial_or_artifact_certificate():
    historical = guard.profile()
    result = guard.convergence_profile().verify()
    assert result["status"] == "PASS_EXACT_CURRENT_SOURCE_ONLY"
    assert len(historical.members) == 777
    assert result["source_commit"] == guard.CURRENT_SOURCE_COMMIT
    assert result["source_commit"] != historical.source_commit
    assert result["pair"] == {"core": "1.5.0", "native": "0.4.7"}
    assert historical.pair == ("1.2.1", "0.4.4")
    mac_delta = json.loads((guard.ROOT / guard.MAC_SOURCE_DELTA).read_text())["approved_delta"]
    p0_delta = json.loads((guard.ROOT / guard.P0_SOURCE_DELTA).read_text())["approved_delta"]
    assert len(p0_delta) == 270
    assert result["members"] == 1491 + sum(
        int(before is None) - int(after is None)
        for delta in (mac_delta, p0_delta)
        for before, after in delta.values()
    )
    assert result["inventory_scans"] == 1
    assert not result["historical_financial_invariance_claim_reissued"]
    assert not result["native_artifacts_qualified"]


@pytest.mark.parametrize("name,expected", [("unreviewed.py", None),
    ("src/quantbt/endpoint.py", "0" * 64),
    ("src/quantbt/endpoint.py", guard.sha(b"new invented baseline"))])
def test_unknown_source_or_rebased_historical_expectation_fails(name, expected):
    with pytest.raises(AssertionError, match="unreviewed"):
        guard.assert_reviewed_member(name, expected)


def small_profile(tmp_path):
    path = tmp_path / "src/a.py"
    path.parent.mkdir()
    path.write_bytes(b"approved = 1\n")
    return guard.SourceProfile(tmp_path, "a" * 40,
        MappingProxyType({"src/a.py": guard.sha(path.read_bytes())}),
        MappingProxyType({}), MappingProxyType({"src/a.py": frozenset({"1" * 64})}))


def test_profile_cache_never_caches_acceptance_of_mutated_live_bytes(tmp_path):
    profile = small_profile(tmp_path)
    assert profile.assert_member("src/a.py", "1" * 64) == b"approved = 1\n"
    (tmp_path / "src/a.py").write_bytes(b"approved = 2\n")
    with pytest.raises(AssertionError, match="current source bytes"):
        profile.assert_member("src/a.py", "1" * 64)


@pytest.mark.parametrize("names", [set(), {"src/a.py", "src/unknown.py"}])
def test_inventory_rejects_added_and_missing_production_paths(tmp_path, monkeypatch, names):
    profile = small_profile(tmp_path)
    monkeypatch.setattr(guard, "working_names", lambda *args: names)
    with pytest.raises(AssertionError, match="source paths"):
        profile.verify()


def test_metadata_and_native_manifest_bytes_are_not_exempt_from_checks(tmp_path):
    profile = small_profile(tmp_path)
    manifest = tmp_path / "rust/native_event/Cargo.toml"
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes(b'version = "0.4.4"\n')
    profile = guard.SourceProfile(tmp_path, "a" * 40,
        MappingProxyType({"rust/native_event/Cargo.toml": guard.sha(manifest.read_bytes())}),
        MappingProxyType({}), MappingProxyType({}))
    manifest.write_bytes(b'version = "0.4.3"\n')
    with pytest.raises(AssertionError, match="source bytes"):
        profile.assert_member("rust/native_event/Cargo.toml")


@pytest.mark.parametrize("name", ["", "../x", "/tmp/x", "src/../a.py", "src//a.py"])
def test_source_paths_are_canonical_and_bounded(tmp_path, name):
    with pytest.raises(ValueError):
        guard.safe_file(tmp_path, name)


def test_parent_or_leaf_symlinks_never_enter_source_snapshot(tmp_path):
    outside = tmp_path / "actual"
    outside.mkdir()
    (outside / "a.py").write_bytes(b"unchanged")
    (tmp_path / "src").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="non-file"):
        guard.safe_file(tmp_path, "src/a.py")


def test_current_contract_digest_cannot_be_replaced(tmp_path, monkeypatch):
    path = tmp_path / guard.MANIFEST
    path.parent.mkdir(parents=True)
    path.write_text("{}")
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    with pytest.raises(AssertionError, match="digest"):
        guard.profile()


def test_next07_profile_rejects_modified_delta_even_with_rebased_digest(tmp_path, monkeypatch):
    from tools.portfolio_repair_source_guard import _committed_source_hashes

    release = _committed_source_hashes(guard.RELEASE_SOURCE_COMMIT, guard.SCOPES)
    current = _committed_source_hashes(guard.NEXT07_SOURCE_COMMIT, guard.SCOPES)
    manifest = json.loads((guard.ROOT / guard.NEXT07_SOURCE_DELTA).read_text())
    manifest["approved_delta"].pop("src/quantbt/endpoint.py")
    path = tmp_path / guard.NEXT07_SOURCE_DELTA
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(manifest))
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    with pytest.raises(AssertionError, match="digest"):
        guard._verify_next07_delta(release, current)
    monkeypatch.setattr(guard, "NEXT07_SOURCE_DELTA_SHA256", guard.sha(path.read_bytes()))
    with pytest.raises(AssertionError, match="missing NEXT-07 source delta"):
        guard._verify_next07_delta(release, current)


@pytest.mark.parametrize("field,value", [("identity", "unreviewed"),
    ("pair", {"core": "1.2.0", "native": "0.4.3"}), ("scopes", ["src"])])
def test_profile_identity_still_rejects_when_digest_is_rebased(tmp_path, monkeypatch, field, value):
    data = json.loads((guard.ROOT / guard.MANIFEST).read_text())
    data[field] = value
    path = tmp_path / guard.MANIFEST
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(data))
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "MANIFEST_SHA256", guard.sha(path.read_bytes()))
    with pytest.raises(AssertionError, match="identity/schema"):
        guard.profile()


def test_profile_maps_cannot_be_modified_by_callers():
    value = guard.profile()
    with pytest.raises(TypeError):
        value.members["src/quantbt/endpoint.py"] = "0" * 64
    with pytest.raises(FrozenInstanceError):
        value.source_commit = "0" * 40


def test_historical_receipt_changes_fail_even_on_reused_profile(tmp_path, monkeypatch):
    value = small_profile(tmp_path)
    record = tmp_path / "receipt.json"
    record.write_bytes(b'{"status":"FAIL_RETAINED"}')
    value = guard.SourceProfile(tmp_path, value.source_commit, value.members,
        MappingProxyType({"receipt.json": guard.sha(record.read_bytes())}), value.legacy_expectations)
    monkeypatch.setattr(guard, "working_names", lambda *args: {"src/a.py"})
    assert value.verify()["members"] == 1
    record.write_bytes(b'{"status":"PASS"}')
    with pytest.raises(AssertionError, match="historical input"):
        value.verify()


def test_47_historical_failures_have_exact_nonempty_successor_inventory():
    mapping = json.loads((guard.ROOT / "docs/upgrades/q121-16-1/source_lock_successors.json").read_text())
    entry = mapping["historical_inventory"]
    expected_sha = "5144dbbf4e0743c199caafb95c81700607558b94a23e1755bd2f380a930c8051"
    assert entry["sha256"] == expected_sha
    rows = {r["historical_node"]: r["historical_receipt"] for r in mapping["rows"]}
    archive = guard.ROOT / entry["path"]
    if archive.exists():
        raw = archive.read_bytes()
    else:
        index = json.loads((guard.ROOT / "docs/upgrades/q121-16/full_test_and_mutation_index.json").read_text())
        locks = index["historical_source_locks"]
        assert locks["inventory"] == entry and locks["count"] == 47
        doc = dict(status=locks["status"], rows=rows, successor=locks["successor"])
        raw = (json.dumps(doc, sort_keys=True, indent=2) + "\n").encode("utf-8")
    assert hashlib.sha256(raw).hexdigest() == expected_sha
    historical = json.loads(raw)
    assert historical["status"] == "HISTORICAL_NOT_PASS"
    original = historical["rows"]
    assert len(original) == len(mapping["rows"]) == 47
    assert rows == original
    assert len({r["current_node"] for r in mapping["rows"]}) == 47
    assert mapping["historical_status"] == "HISTORICAL_NOT_PASS_UNCHANGED"


def test_release_150_delta_rejects_unrelated_runtime_edits():
    data = json.loads((guard.ROOT / guard.RELEASE_150_DELTA).read_text())
    changes = data["approved_delta"]
    assert len(changes) == 14
    assert {k for k in changes if k.endswith((".py", ".rs"))} == {
        "src/quantbt/__init__.py",
        "src/quantbt/core/generated_product_contracts.py",
        "rust/crates/quantbt-domain/src/generated_product_contracts.rs",
        "rust/crates/quantbt-engine/src/account/carry/orders/risk/observations.rs",
        "rust/crates/quantbt-engine/src/orders/parent_fill_basis.rs",
    }
    before = {k: v[0] for k, v in changes.items()}
    after = {k: v[1] for k, v in changes.items()}
    for altered in (after | {"src/quantbt/endpoint.py": "0" * 64},
                    after | {"pyproject.toml": "0" * 64}):
        with pytest.raises(AssertionError, match="source delta"):
            guard._verify_successor_delta(
                "Release 1.5.0", data["schema"], guard.RELEASE_150_DELTA,
                guard.RELEASE_150_DELTA_SHA256, guard.P0_SOURCE_COMMIT,
                guard.CURRENT_SOURCE_COMMIT, before, altered,
            )
