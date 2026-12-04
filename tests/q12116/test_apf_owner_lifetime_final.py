"""Focused source-only owner contracts; execution requires main's admission.

Five nodes, not independent soak replications or blanket R07 qualification.
APF's byte cap covers cached Record payloads, not its deliberately retained
source, caller-owned results, Python overhead, allocator arenas, or process RSS.
StudySink has no clear/close API: finalize seals its writer; census/descriptors
remain until owner GC. Limits bound this finite archive, not every R07 owner.
No research recipe, fit, optimizer, account execution, or native call is used.
"""
from copy import deepcopy
from dataclasses import asdict
import errno
import gc
from hashlib import sha256
import json
from pathlib import Path
import weakref

import pytest

from quantbt.core.research_audit import ColumnarResearchTableV1
from quantbt.diagnostics.apf import EvidenceBudget, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics.apf import service as apf_service
from quantbt.diagnostics.apf.normalization import normalize
from tests.apf_q12113.fixtures import bundle, manifest, plan
from tests.q12116.test_consumer167_study_lifetime import BINDING, RECORDS, ROSTER
from tools.q121_runtime import carry167_study_archive as archive
from tools.q121_runtime.carry167_study_provenance import StudySink


def _changing_evidence():
    return tuple(bundle((100., end), meta=manifest(run=f"owner-{i}"))
                 for i, end in enumerate((80., 90., 100., 110., 120., 130.)))


def _track_panels(monkeypatch):
    references = []
    original = apf_service.normalize

    def tracked(value, config):
        panel = original(value, config)
        references.append(weakref.ref(panel))
        return panel

    monkeypatch.setattr(apf_service, "normalize", tracked)
    return references


def _apf(owner, value, config):
    return owner.apf(runs=(value.manifest.key,), plan=config)


def _assert_result(result, value, expected_return, frozen):
    assert result.to_json() == frozen
    data = result.to_dict()
    assert data["status"] == "QUALIFIED_LEVEL_R"
    assert data["series"][0]["manifest"]["key"] == asdict(value.manifest.key)
    panel = data["series"][0]["panel"]
    assert panel["metrics"]["total_return"]["value"] == pytest.approx(expected_return)
    assert len(panel["rows"]) == 2
    page = result.page(asdict(value.manifest.key), offset=1, limit=1)
    assert page.data["rows"] == panel["rows"][1:]
    assert page.data["total_rows"] == 2 and page.data["next_offset"] is None
    data["series"][0]["panel"]["rows"].clear()
    detached_page = page.data
    detached_page["rows"].clear()
    assert len(page.data["rows"]) == 1
    assert result.to_json() == frozen


def test_changing_apf_inputs_bound_live_panels_and_clear_preserves_snapshots(monkeypatch):
    values, config = _changing_evidence(), plan()
    before = tuple(value.record.payload for value in values)
    sizes = [len(normalize(value, config).payload.encode()) for value in values]
    capacity = 2 * max(sizes)
    assert 3 * min(sizes) > capacity  # Exactly two panels fit, never three.
    owner = QuantBTDiagnostics(InMemoryEvidenceSource(values),
                              budget=EvidenceBudget(cache_bytes=capacity))
    references = _track_panels(monkeypatch)
    escaped = []
    for index, value in enumerate(values):
        result = _apf(owner, value, config)
        frozen = result.to_json()
        escaped.append((result, frozen))
        _assert_result(result, value, (80. + index * 10.) / 100. - 1., frozen)
        assert _apf(owner, value, config).to_json() == frozen
        assert owner.work["normalizations"] == index + 1
        assert owner.work["cache_hits"] == index + 1
        assert owner.work["cache_evictions"] == max(0, index - 1)
        assert len(owner._cache) == min(index + 1, 2)
        assert owner.retained_cache_bytes == sum(
            len(record.payload.encode()) for record in owner._cache.values())
        assert owner.retained_cache_bytes <= capacity
        gc.collect()
        assert len(references) == index + 1
        assert [ref() is not None for ref in references] == (
            [False] * max(0, index - 1) + [True] * min(index + 1, 2))

    owner.clear()
    owner.clear()
    gc.collect()
    assert not owner._cache and owner.retained_cache_bytes == 0
    assert all(ref() is None for ref in references)
    assert _apf(owner, values[0], config).to_json() == escaped[0][1]
    assert owner.work["normalizations"] == 7
    assert owner.work["financial_replays"] == 0
    owner_ref, source_ref = weakref.ref(owner), weakref.ref(owner.source)
    del owner
    gc.collect()
    assert owner_ref() is None and source_ref() is None
    assert all(ref() is None for ref in references)
    for index, (result, frozen) in enumerate(escaped):
        _assert_result(result, values[index], (80. + index * 10.) / 100. - 1., frozen)
    assert tuple(value.record.payload for value in values) == before


def test_oversize_apf_panels_are_not_owned_across_changed_plans(monkeypatch):
    values = _changing_evidence()[:3]
    owner = QuantBTDiagnostics(InMemoryEvidenceSource(values),
                              budget=EvidenceBudget(cache_bytes=1))
    references = _track_panels(monkeypatch)
    escaped = []
    for config in (plan(year_days=365), plan(year_days=360)):
        for index, value in enumerate(values):
            result = _apf(owner, value, config)
            assert result.to_dict()["plan"]["year_days"] == config.year_days
            frozen = result.to_json()
            escaped.append((result, value, index, frozen))
            assert not owner._cache and owner.retained_cache_bytes == 0
            gc.collect()
            assert all(ref() is None for ref in references)
    assert len({result.identity for result, _, _, _ in escaped}) == 6
    assert len(references) == owner.work["normalizations"] == 6
    assert owner.work["cache_hits"] == owner.work["cache_evictions"] == 0
    assert owner.work["financial_replays"] == 0
    owner.clear()
    ref = weakref.ref(owner)
    del owner
    gc.collect()
    assert ref() is None
    for result, value, index, frozen in escaped:
        _assert_result(result, value, (80. + index * 10.) / 100. - 1., frozen)


def _study(tmp_path, name, *, max_records=6):
    writer = archive.StudyArchive(tmp_path / name, binding=deepcopy(BINDING),
        limits=archive.Limits(max_bytes=2 * 1024**2, max_object_bytes=256 * 1024,
                              max_records=max_records, max_accounts=1))
    return StudySink(writer, page_rows=2)


def _publish(sink):
    array_refs = []
    for identity, description in ROSTER.items():
        chunk = ColumnarResearchTableV1.from_records(table_name=description["table"],
            chunk_id=identity, records=deepcopy(RECORDS[identity]))
        array_refs.extend(weakref.ref(array) for array in chunk.primitive_columns.values())
        array_refs.extend(weakref.ref(codes) for codes, _ in chunk.dictionary_columns.values())
        array_refs.extend(weakref.ref(array) for column in chunk.encoded_columns.values()
                          for array in (column.offsets, column.data))
        sink.append_chunk(chunk)
        del chunk
        gc.collect()
        assert all(ref() is None for ref in array_refs)
    assert array_refs  # This is a backing-array release check, not an empty census.
    assert sink.chunks == ROSTER and sink.writer.chunks == set(ROSTER)
    assert sink.artifact_trials == {0: {0, 1}}
    assert sink.accounts == {} and sink.native_returns == {}
    assert sink.writer.count == 5
    assert len(sink.writer.objects.refs) == 5
    return array_refs


def _files(root):
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file()}


def _prefix(writer):
    records, head = [], None
    for ordinal in range(writer.count):
        raw = (writer.root / f"record-{ordinal:06d}.json").read_bytes()
        row = json.loads(raw)
        assert row["ordinal"] == ordinal and row["previous_sha256"] == head
        head = sha256(raw).hexdigest()
        records.append(archive.codec.decode(writer.objects.get(row["payload"]["object"])))
    assert head == writer.head
    return records


def test_study_finalize_releases_chunk_arrays_and_snapshots_survive_gc(tmp_path):
    sink = _study(tmp_path, "sealed")
    array_refs = _publish(sink)
    manifest_snapshot = sink.finalize(expected_chunks=deepcopy(ROSTER))
    assert sink.closed and not sink.poisoned
    assert sink.writer.count == sink.limits.max_records == 6
    assert len(sink.writer.objects.refs) == 6
    assert sink.writer.objects.used == sum(part["encoded_bytes"]
        for ref in sink.writer.objects.refs.values() for part in ref["parts"])
    assert sink.writer.metadata_bytes + sink.writer.objects.used <= sink.limits.max_bytes
    rows = archive.read_records(sink.root,
        manifest_sha256=manifest_snapshot["manifest_sha256"], limits=sink.limits)
    chunks = [archive.restore_chunk(row["decoded"]) for row in rows if row["kind"] == "table_chunk"]
    assert {chunk.chunk_id: chunk.to_records() for chunk in chunks} == RECORDS
    assert rows[-1]["decoded"] == ROSTER
    assert manifest_snapshot["account_intents"] == 0
    assert manifest_snapshot["financial_execution"] == "NONE"
    root, limits = sink.root, sink.limits
    files, frozen_manifest = _files(root), deepcopy(manifest_snapshot)
    with pytest.raises(ValueError, match="closed or failed"):
        sink.rows("refused", [])
    assert _files(root) == files
    assert sink.chunks == ROSTER  # Finalize is not an in-memory census clear.
    refs = weakref.ref(sink), weakref.ref(sink.writer), weakref.ref(sink.writer.objects)
    del sink
    gc.collect()
    assert all(ref() is None for ref in (*refs, *array_refs))
    assert manifest_snapshot == frozen_manifest
    assert {chunk.chunk_id: chunk.to_records() for chunk in chunks} == RECORDS
    readback = archive.read_records(root, manifest_sha256=manifest_snapshot["manifest_sha256"],
                                   limits=limits)
    assert [row["kind"] for row in readback] == ["binding"] + ["table_chunk"] * 4 + ["source_chunk_roster"]
    assert readback[0]["decoded"] == BINDING and readback[-1]["decoded"] == ROSTER
    assert {archive.restore_chunk(row["decoded"]).chunk_id:
            archive.restore_chunk(row["decoded"]).to_records()
            for row in readback if row["kind"] == "table_chunk"} == RECORDS
    assert _files(root) == files


def test_failed_study_commit_preserves_prefix_then_releases_owner_not_evidence(tmp_path, monkeypatch):
    sink = _study(tmp_path, "failed")
    _publish(sink)
    before = _files(sink.root)
    root, limits = sink.root, sink.limits
    failure = OSError(errno.EIO, "authored source-only COMMIT failure")
    write, calls = archive.store.write_file, []

    def fail_commit(target, name, raw):
        if Path(target) == root and name == "COMMIT":
            calls.append(name)
            raise failure
        return write(target, name, raw)

    with monkeypatch.context() as patch:
        patch.setattr(archive.store, "write_file", fail_commit)
        with pytest.raises(OSError) as caught:
            sink.finalize(expected_chunks=deepcopy(ROSTER))
    assert caught.value is failure and calls == ["COMMIT"]
    assert sink.poisoned and not sink.closed
    assert sink.writer.count == limits.max_records == 6
    assert len(sink.writer.objects.refs) == 6
    prefix = _prefix(sink.writer)
    assert prefix[0] == BINDING and prefix[-1] == ROSTER
    assert {archive.restore_chunk(row).chunk_id: archive.restore_chunk(row).to_records()
            for row in prefix[1:-1]} == RECORDS
    failed_files = _files(root)
    assert all(failed_files[name] == raw for name, raw in before.items())
    assert "manifest.json" in failed_files and "COMMIT" not in failed_files
    pin = sha256(failed_files["manifest.json"]).hexdigest()
    with pytest.raises(ValueError, match="unsafe or missing payload"):
        archive.read_records(root, manifest_sha256=pin, limits=limits)
    with pytest.raises(ValueError, match="closed or failed"):
        sink.finalize(expected_chunks=deepcopy(ROSTER))
    assert _files(root) == failed_files
    refs = weakref.ref(sink), weakref.ref(sink.writer), weakref.ref(sink.writer.objects)
    # A caller-retained exception traceback intentionally owns stack locals.
    # Release it before testing owner GC; retaining it is not a cache leak.
    failure.__traceback__ = None
    del caught, failure, sink
    gc.collect()
    assert all(ref() is None for ref in refs)
    other = _study(tmp_path, "independent")
    _publish(other)
    manifest_snapshot = other.finalize(expected_chunks=deepcopy(ROSTER))
    assert other.closed and not other.poisoned
    assert manifest_snapshot["record_count"] == 6
    readback = archive.read_records(other.root,
        manifest_sha256=manifest_snapshot["manifest_sha256"], limits=other.limits)
    assert {archive.restore_chunk(row["decoded"]).chunk_id:
            archive.restore_chunk(row["decoded"]).to_records()
            for row in readback if row["kind"] == "table_chunk"} == RECORDS
    assert readback[-1]["decoded"] == ROSTER
    other_refs = weakref.ref(other), weakref.ref(other.writer), weakref.ref(other.writer.objects)
    del other
    gc.collect()
    assert all(ref() is None for ref in other_refs)
    assert _files(root) == failed_files and prefix[-1] == ROSTER


def test_study_record_budget_keeps_one_explicit_unjournaled_descriptor(tmp_path):
    """Current limit: object publication precedes record-count admission."""
    sink = _study(tmp_path, "budget", max_records=5)
    _publish(sink)
    before, head = _files(sink.root), sink.writer.head
    descriptor_ids = set(sink.writer.objects.refs)
    unpublished = ColumnarResearchTableV1.from_records(table_name="source_over_budget",
        chunk_id="source_over_budget", records=[dict(ordinal=9, optional=None)])
    raw = archive.codec.encode(archive.chunk_payload(unpublished))
    identity = sha256(raw).hexdigest()
    assert identity not in descriptor_ids
    with pytest.raises(ValueError, match="record count budget") as caught:
        sink.append_chunk(unpublished)
    assert sink.poisoned and not sink.closed
    assert sink.writer.count == 5 and sink.writer.head == head
    assert sink.chunks == ROSTER and sink.writer.chunks == set(ROSTER)
    assert set(sink.writer.objects.refs) == descriptor_ids | {identity}
    assert sink.writer.objects.get(sink.writer.objects.refs[identity]) == raw
    assert sink.writer.metadata_bytes + sink.writer.objects.used <= sink.limits.max_bytes
    failed_files = _files(sink.root)
    assert all(failed_files[name] == data for name, data in before.items())
    assert "record-000005.json" not in failed_files
    assert "manifest.json" not in failed_files and "COMMIT" not in failed_files
    for _ in range(2):
        with pytest.raises(ValueError, match="closed or failed"):
            sink.append_chunk(unpublished)
    assert len(sink.writer.objects.refs) == 6 and _files(sink.root) == failed_files
    refs = weakref.ref(sink), weakref.ref(sink.writer), weakref.ref(sink.writer.objects)
    caught.value.__traceback__ = None
    del caught, sink
    gc.collect()
    assert all(ref() is None for ref in refs)
