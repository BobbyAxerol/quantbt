"""RC11 SOURCE/COLD storage lifetimes; no finance, WFO recovery, or RC12 soak.

Authored chunks never enter a runtime/account harness. The parent admits
source-isolated optimization/metrics imports and executes nodes.
"""
from copy import deepcopy
import errno
import gc
from hashlib import sha256
import json
from pathlib import Path
import weakref

import pytest

from quantbt.core.research_audit import ColumnarResearchTableV1
from tools.q121_runtime import carry167_study_archive as archive
from tools.q121_runtime import carry167_study_provenance as provenance


BINDING = dict(source="AUTHORED_RC11_SOURCE_COLD", seed=731)
ROSTER = {
    "artifact-trials-0": dict(table="trials", rows=1),
    "artifact-trials-1": dict(table="trials", rows=1),
    "artifact-future": dict(table="future_artifact_table", rows=1),
    "artifact-empty": dict(table="source_empty", rows=0),
}
RECORDS = {
    "artifact-trials-0": [dict(study_id=0, trial_id=0, status="COMPLETE", objective=1.25)],
    "artifact-trials-1": [dict(study_id=0, trial_id=1, status="PRUNED", objective=None)],
    "artifact-future": [dict(optional=None, empty=(), provenance="source")],
    "artifact-empty": [],
}


def _owner(tmp_path, name, *, project=None, max_records=16):
    writer = archive.StudyArchive(tmp_path / name, binding=deepcopy(BINDING),
        limits=archive.Limits(max_bytes=2 * 1024**2, max_object_bytes=256 * 1024,
                              max_records=max_records, max_accounts=1))
    return provenance.StudySink(writer, project=project, page_rows=2)


def _publish(sink):
    chunks = (
        ("trials", "artifact-trials-0", [dict(study_id=0, trial_id=0, status="COMPLETE", objective=1.25)]),
        ("trials", "artifact-trials-1", [dict(study_id=0, trial_id=1, status="PRUNED", objective=None)]),
        ("future_artifact_table", "artifact-future", [dict(optional=None, empty=(), provenance="source")]),
        ("source_empty", "artifact-empty", []),
    )
    for table, identity, rows in chunks:
        sink.append_chunk(ColumnarResearchTableV1.from_records(table_name=table,
            chunk_id=identity, records=rows))
    assert sink.chunks == ROSTER
    assert sink.counts == dict(trials=2, future_artifact_table=1, source_empty=0)
    assert sink.artifact_trials == {0: {0, 1}}
    assert sink.accounts == {}


def _files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


def _preserved(root, before):
    for name, raw in before.items():
        assert (root / name).read_bytes() == raw, name


def _journal(writer):
    # No complete-read API is promised for failed owners: inspect their prefix.
    rows, previous = [], None
    for ordinal in range(writer.count):
        raw = (writer.root / f"record-{ordinal:06d}.json").read_bytes()
        row = json.loads(raw)
        assert row["ordinal"] == ordinal and row["previous_sha256"] == previous
        previous = sha256(raw).hexdigest()
        row["decoded"] = archive.codec.decode(writer.objects.get(row["payload"]["object"]))
        rows.append(row)
    assert previous == writer.head
    return rows


def _chunks(rows, expected_records=RECORDS, expected_roster=ROSTER):
    chunks = [archive.restore_chunk(row["decoded"]) for row in rows
              if row["kind"] == "table_chunk"]
    assert len(chunks) == len(expected_roster)
    assert {c.chunk_id: c.to_records() for c in chunks} == expected_records
    assert {c.chunk_id: dict(table=c.table_name, rows=c.row_count) for c in chunks} == expected_roster


def _seal(sink):
    manifest = sink.finalize(expected_chunks=deepcopy(ROSTER))
    rows = archive.read_records(sink.root, manifest_sha256=manifest["manifest_sha256"], limits=sink.limits)
    assert [row["kind"] for row in rows] == ["binding"] + ["table_chunk"] * 4 + ["source_chunk_roster"]
    assert rows[0]["decoded"] == BINDING and rows[-1]["decoded"] == ROSTER
    _chunks(rows)
    assert manifest["record_count"] == 6 and manifest["table_chunks"] == 4
    assert manifest["account_intents"] == 0 and manifest["financial_execution"] == "NONE"
    assert manifest["checkpoint_recovery"] == "NOT_PROVIDED"
    assert manifest["status"] == "COMPLETE_EVIDENCE_NOT_WFO_CHECKPOINT"
    return manifest, rows


def _refuses(sink):
    before = _files(sink.root)
    chunk = ColumnarResearchTableV1.from_records(table_name="refused", chunk_id="refused", records=[])
    for operation in (lambda: sink.append_chunk(chunk), lambda: sink.rows("refused", []),
                      lambda: sink.value("refused", "key", None),
                      lambda: sink.finalize(expected_chunks=deepcopy(ROSTER))):
        with pytest.raises(ValueError, match="closed or failed"):
            operation()
    assert _files(sink.root) == before


def _independent_success(tmp_path):
    other = _owner(tmp_path, "independent")
    _publish(other)
    _seal(other)
    assert other.closed and not other.poisoned


def _fail_path(monkeypatch, sink, name, failure):
    write, calls = archive.store.write_file, []

    def guarded(root, filename, raw):
        if Path(root) == sink.root and filename == name:
            calls.append(filename)
            raise failure
        return write(root, filename, raw)

    monkeypatch.setattr(archive.store, "write_file", guarded)
    return calls


def test_real_sink_archive_seals_authored_chunks_with_explicit_empty_census(tmp_path):
    sink = _owner(tmp_path, "study")
    _publish(sink)
    before = _files(sink.root)
    _seal(sink)
    _preserved(sink.root, before)
    assert sink.closed and not sink.poisoned
    assert not list(sink.root.glob("native-*"))


def test_projection_error_keeps_emitted_page_original_error_and_durable_prefix(tmp_path):
    failure = RuntimeError("authored third-row projection failure")
    seen, prefix = [], {}

    def project(row):
        seen.append(row["ordinal"])
        if row["ordinal"] == 2:
            prefix.update(_files(sink.root))
            raise failure
        return deepcopy(row)

    sink = _owner(tmp_path, "study", project=project)
    _publish(sink)
    with pytest.raises(RuntimeError) as caught:
        sink.rows("pages", [dict(ordinal=i, optional=None) for i in range(3)])
    assert caught.value is failure and seen == [0, 1, 2]
    assert prefix and _files(sink.root) == prefix
    page = "provenance:pages:000004:000000"
    expected = {**ROSTER, page: dict(table="pages", rows=2)}
    assert sink.chunks == expected and sink.counts["pages"] == 2
    rows = _journal(sink.writer)
    assert [r["kind"] for r in rows] == ["binding"] + ["table_chunk"] * 5
    _chunks(rows, {**RECORDS, page: [dict(ordinal=0, optional=None), dict(ordinal=1, optional=None)]}, expected)
    assert sink.poisoned and not sink.closed
    assert not (sink.root / "manifest.json").exists() and not (sink.root / "COMMIT").exists()
    _refuses(sink)
    assert seen == [0, 1, 2]
    _independent_success(tmp_path)
    assert _files(sink.root) == prefix


def test_real_append_record_io_error_retains_prefix_without_claiming_failed_chunk(tmp_path, monkeypatch):
    sink = _owner(tmp_path, "study")
    _publish(sink)
    before, head = _files(sink.root), sink.writer.head
    failure = OSError(errno.ENOSPC, "authored append record path full")
    chunk = ColumnarResearchTableV1.from_records(table_name="failed", chunk_id="unpublished",
                                                records=[dict(optional=None, ordinal=9)])
    with monkeypatch.context() as patch:
        calls = _fail_path(patch, sink, "record-000005.json", failure)
        with pytest.raises(OSError) as caught:
            sink.append_chunk(chunk)
    assert caught.value is failure and calls == ["record-000005.json"]
    assert sink.poisoned and not sink.closed and sink.writer.head == head
    assert sink.writer.count == 5 and sink.chunks == ROSTER and sink.writer.chunks == set(ROSTER)
    _preserved(sink.root, before)
    _chunks(_journal(sink.writer))
    assert not (sink.root / "record-000005.json").exists()
    assert not (sink.root / "manifest.json").exists() and not (sink.root / "COMMIT").exists()
    _refuses(sink)
    _independent_success(tmp_path)
    _preserved(sink.root, before)


def test_real_append_record_budget_keeps_durable_prefix_and_new_owner_succeeds(tmp_path):
    sink = _owner(tmp_path, "study", max_records=5)
    _publish(sink)
    before, head = _files(sink.root), sink.writer.head
    chunk = ColumnarResearchTableV1.from_records(table_name="over_budget", chunk_id="unpublished", records=[])
    with pytest.raises(ValueError, match="record count budget"):
        sink.append_chunk(chunk)
    assert sink.poisoned and not sink.closed and sink.writer.head == head
    assert sink.writer.count == 5 and sink.chunks == ROSTER and sink.writer.chunks == set(ROSTER)
    _preserved(sink.root, before)
    _chunks(_journal(sink.writer))
    assert not (sink.root / "manifest.json").exists() and not (sink.root / "COMMIT").exists()
    _refuses(sink)
    _independent_success(tmp_path)
    _preserved(sink.root, before)


@pytest.mark.parametrize("path", ["manifest.json", "COMMIT"])
def test_real_finalize_io_error_keeps_prefix_and_any_manifest_without_success_seal(tmp_path, monkeypatch, path):
    sink = _owner(tmp_path, "study")
    _publish(sink)
    before = _files(sink.root)
    failure = OSError(errno.EIO, "authored finalize " + path)
    with monkeypatch.context() as patch:
        calls = _fail_path(patch, sink, path, failure)
        with pytest.raises(OSError) as caught:
            sink.finalize(expected_chunks=deepcopy(ROSTER))
    assert caught.value is failure and calls == [path]
    assert sink.poisoned and not sink.closed and sink.writer.count == 6
    _preserved(sink.root, before)
    rows = _journal(sink.writer)
    assert [r["kind"] for r in rows] == ["binding"] + ["table_chunk"] * 4 + ["source_chunk_roster"]
    assert rows[-1]["decoded"] == ROSTER
    _chunks(rows)
    assert (sink.root / "manifest.json").exists() is (path == "COMMIT")
    assert not (sink.root / "COMMIT").exists()
    failed_files = _files(sink.root)
    pin = sha256(failed_files.get("manifest.json", b"")).hexdigest()
    with pytest.raises(ValueError, match="unsafe or missing payload"):
        archive.read_records(sink.root, manifest_sha256=pin, limits=sink.limits)
    _refuses(sink)
    _independent_success(tmp_path)
    assert _files(sink.root) == failed_files


def test_finalized_owner_refuses_sink_writes_without_changing_original_seal(tmp_path):
    sink = _owner(tmp_path, "study")
    _publish(sink)
    manifest, _ = _seal(sink)
    before = _files(sink.root)
    _refuses(sink)
    assert sink.closed and not sink.poisoned
    _chunks(archive.read_records(sink.root, manifest_sha256=manifest["manifest_sha256"], limits=sink.limits))
    assert _files(sink.root) == before


def test_escaped_manifest_and_chunk_snapshots_survive_other_owner_finalize_and_gc(tmp_path):
    first = _owner(tmp_path, "first")
    _publish(first)
    manifest, rows = _seal(first)
    saved_manifest = deepcopy(manifest)
    chunk = archive.restore_chunk(rows[1]["decoded"])
    records, roster = chunk.to_records(), rows[-1]["decoded"]
    root, limits, before = first.root, first.limits, _files(first.root)
    first_refs = weakref.ref(first), weakref.ref(first.writer)
    del first, rows
    gc.collect()
    assert all(ref() is None for ref in first_refs)

    def stable():
        assert manifest == saved_manifest
        assert records == chunk.to_records() == RECORDS["artifact-trials-0"]
        assert roster == ROSTER and _files(root) == before

    other = _owner(tmp_path, "second")
    _publish(other)
    other.value("owner_metadata", "second", dict(optional=None))
    stable()
    extra = "provenance:owner_metadata:000004:000000"
    second_manifest = other.finalize(expected_chunks={**ROSTER, extra: dict(table="owner_metadata", rows=1)})
    assert other.closed and not other.poisoned
    second_rows = archive.read_records(other.root, manifest_sha256=second_manifest["manifest_sha256"], limits=other.limits)
    _chunks(second_rows, {**RECORDS, extra: [dict(key="second", payload=dict(optional=None))]},
            {**ROSTER, extra: dict(table="owner_metadata", rows=1)})
    stable()
    other_refs = weakref.ref(other), weakref.ref(other.writer)
    del other, second_rows
    gc.collect()
    assert all(ref() is None for ref in other_refs)
    stable()
    _chunks(archive.read_records(root, manifest_sha256=manifest["manifest_sha256"], limits=limits))
