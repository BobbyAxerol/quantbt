"""The hosted and local archive lanes must account for the exact same IDs."""

from hashlib import sha256
import json
from types import SimpleNamespace

import pytest

from tools import v3_test_roster, verify_core_archive_receipt
from tools.run_test_shards import _verify_archive_collections


@pytest.fixture
def partition(tmp_path, monkeypatch):
    test_path = tmp_path / "tests/test_book.py"
    test_path.parent.mkdir()
    test_path.write_text("# fixed reviewed fixture\n")
    file_hash = sha256(test_path.read_bytes()).hexdigest()
    entry = {"sha256": file_hash, "nodes": ["test_trade[original]"]}
    manifest_path = tmp_path / v3_test_roster.CORE_ARCHIVE_ROSTER
    manifest_path.write_text(json.dumps({
        "schema": "quantbt.test-core-archive.v1",
        "files": {"tests/test_book.py": entry},
        "historical_count": 1,
    }))
    v3_path = tmp_path / "tests/v3.json"
    v3_path.write_text(json.dumps({
        "schema": "quantbt.test-v3-history.v1",
        "files": {},
        "historical_count": 0,
    }))
    monkeypatch.setattr(v3_test_roster, "ROSTER", v3_path)
    collection = tmp_path / "collection.json"
    deselected = []
    config = SimpleNamespace(rootpath=tmp_path, stash={},
        getoption={"--v3-test-lane": "current", "--core-archive-collection": collection}.__getitem__,
        hook=SimpleNamespace(pytest_deselected=lambda *, items: deselected.extend(items)),
    )
    return manifest_path, test_path, collection, deselected, config


def test_archive_routes_only_full_ids_and_records_the_union(partition):
    manifest, _, collection, deselected, config = partition
    history = "tests/test_book.py::test_trade[original]"
    active = "tests/test_book.py::test_trade[original-synthetic]"
    items = [SimpleNamespace(nodeid=nodeid) for nodeid in (history, active)]

    v3_test_roster.pytest_collection_modifyitems(config, items)

    assert [item.nodeid for item in items] == [active]
    assert [item.nodeid for item in deselected] == [history]
    assert json.loads(collection.read_text())["nodes"] == [history]
    _verify_archive_collections(manifest.read_bytes(), [collection])
    with pytest.raises(ValueError, match="collection mismatch"):
        _verify_archive_collections(manifest.read_bytes(), [collection, collection])
    with pytest.raises(ValueError, match="collection mismatch"):
        _verify_archive_collections(manifest.read_bytes(), [])


def test_archive_rejects_source_drift_before_routing(partition):
    _, source, collection, _, config = partition
    source.write_text("# changed fixture\n")
    items = [SimpleNamespace(nodeid="tests/test_book.py::test_trade[original]")]

    with pytest.raises(pytest.UsageError, match="review Core archive roster"):
        v3_test_roster.pytest_collection_modifyitems(config, items)
    assert len(items) == 1
    assert not collection.exists()


def test_archive_only_shard_succeeds_after_exact_routing(partition):
    _, _, collection, _, config = partition
    items = [SimpleNamespace(nodeid="tests/test_book.py::test_trade[original]")]

    v3_test_roster.pytest_collection_modifyitems(config, items)

    session = SimpleNamespace(config=config, exitstatus=pytest.ExitCode.NO_TESTS_COLLECTED)
    v3_test_roster.pytest_sessionfinish(session, session.exitstatus)
    assert not items
    assert session.exitstatus == pytest.ExitCode.OK
    assert collection.is_file()


def test_archive_and_v3_cannot_route_the_same_id(partition):
    manifest, _, collection, _, config = partition
    v3_test_roster.ROSTER.write_text(json.dumps(
        json.loads(manifest.read_text()) | {"schema": "quantbt.test-v3-history.v1"},
    ))
    with pytest.raises(pytest.UsageError, match="rosters overlap"):
        v3_test_roster.pytest_collection_modifyitems(config, [])
    assert not collection.exists()


def test_archive_refuses_same_count_receipt_for_different_source(partition):
    manifest, _, collection, _, _ = partition
    collection.write_text(json.dumps({
        "manifest_sha256": "0" * 64,
        "nodes": ["tests/test_book.py::test_trade[original]"],
    }))

    with pytest.raises(ValueError, match="roster changed between shards"):
        _verify_archive_collections(manifest.read_bytes(), [collection])


def test_local_gate_requires_a_bound_pass_for_each_id(partition, monkeypatch, tmp_path):
    manifest, source, _, _, _ = partition
    commit, tree = "a" * 40, "b" * 40
    git_objects = {
        ("rev-parse", f"{commit}^{{tree}}"): tree.encode(),
        ("show", f"{commit}:{verify_core_archive_receipt.MANIFEST}"): manifest.read_bytes(),
        ("show", f"{commit}:tests/test_book.py"): source.read_bytes(),
    }
    monkeypatch.setattr(verify_core_archive_receipt, "_git", lambda root, *args: git_objects[args])

    def write_evidence(name, raw):
        (tmp_path / name).write_bytes(raw)
        return {"path": name, "sha256": sha256(raw).hexdigest()}

    raw = b'<testsuite><testcase classname="tests.test_book" name="test_trade[original]"/></testsuite>'
    node = "tests/test_book.py::test_trade[original]"
    result = {
        "status": "PASS",
        "source_commit": commit,
        "source_sha256": sha256(source.read_bytes()).hexdigest(),
        "junit": write_evidence("report.xml", raw),
        "custody": [write_evidence("entry.json", b"{}")],
    }
    proof = {
        "schema": "quantbt.core-archive-receipt.v1",
        "commit": commit,
        "tree": tree,
        "manifest_sha256": sha256(manifest.read_bytes()).hexdigest(),
        "results": {node: result},
    }
    verify = verify_core_archive_receipt.verify
    assert verify(tmp_path, tmp_path, proof, commit, tree)["status"] == "PASS_CORE_ARCHIVE_LOCAL"
    with pytest.raises(ValueError, match="proof roster mismatch"):
        verify(tmp_path, tmp_path, proof | {"results": {}}, commit, tree)

    result["junit"] = write_evidence("report.xml", raw.replace(b'"/>', b'"><skipped/></testcase>'))
    with pytest.raises(ValueError, match="one explicit PASS"):
        verify(tmp_path, tmp_path, proof, commit, tree)
