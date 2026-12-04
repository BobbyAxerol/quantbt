"""Authored storage/account identities; no native account or optimizer call."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.research_audit import ColumnarResearchTableV1
from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_packed_archive as packed
from tools.q121_runtime import carry167_study_archive as archive
from tools.q121_runtime import carry167_score_supplement as codec
from .test_joint166_archive import PROVENANCE, result, replace_file


@pytest.fixture(autouse=True)
def bounded_fixture(tmp_path):
    yield
    assert sum(p.stat().st_size for p in tmp_path.rglob("*") if p.is_file()) < 8 * 1024**2


def writer(tmp_path, **kwargs):
    return archive.StudyArchive(tmp_path / "study", binding=dict(source="AUTHORED", seed=731), **kwargs)


def account(value, tmp_path, *, identity="same-native-input", params=1):
    ref = value.register_request(b"fixed immutable request bytes", request_identity=identity)
    number = value.begin_account(request=ref, binding=dict(params=params, role="IS", cutoff=100), native_binding=dict(params=params))
    path = tmp_path / f"native-{number}"
    manifest = packed.write_output(path, result(), binding=dict(params=params), provenance=PROVENANCE)
    value.attach_native(number, path, manifest_sha256=manifest["manifest_sha256"])
    return number, ref, path


def read(value, manifest):
    return archive.read_records(value.root, manifest_sha256=manifest["manifest_sha256"], limits=value.limits)


def test_shared_request_bytes_never_share_accounts_or_policy_decisions(tmp_path):
    value = writer(tmp_path)
    a, first, _ = account(value, tmp_path, params=10)
    value.supplement(a, dict(score=None, status="ZERO_VARIANCE", reason="no variance"))
    b, second, _ = account(value, tmp_path, params=20)
    value.supplement(b, dict(score=1.5, status="VALID", labels=("independent",)))
    assert a != b and first == second
    manifest = value.finalize(expected_chunks={})
    rows = read(value, manifest)
    assert [r["payload"]["binding"] for r in rows if r["kind"] == "account_intent"][0] != [
        r["payload"]["binding"] for r in rows if r["kind"] == "account_intent"][1]
    assert len([r for r in rows if r["kind"] == "request"]) == 1
    assert [r["decoded"]["params"] for r in rows if r["kind"] == "account_intent"] == [10, 20]
    assert [r["decoded"]["score"] for r in rows if r["kind"] == "supplement"] == [None, 1.5]
    assert len([r for r in rows if r["kind"] == "native_packet"]) == 2
    assert all(r["payload"]["native_start_status"] == "NOT_INFERRED_FROM_INTENT" for r in rows if r["kind"] == "account_intent")
    assert manifest["checkpoint_recovery"] == "NOT_PROVIDED" and manifest["financial_execution"] == "NONE"


def test_native_request_identity_is_not_the_full_byte_identity(tmp_path):
    value = writer(tmp_path)
    a = value.register_request(b"first body", request_identity="same-semantic-identity")
    b = value.register_request(b"second body", request_identity="same-semantic-identity")
    assert a["request_identity"] == b["request_identity"] and a["raw_sha256"] != b["raw_sha256"]
    manifest = value.finalize(expected_chunks={})
    assert [r["decoded"] for r in read(value, manifest) if r["kind"] == "request"] == [b"first body", b"second body"]


def test_chunked_bytes_exact_dedup_and_immutable_readback(tmp_path):
    value = writer(tmp_path)
    raw = b"x" * archive.PART + b"y" * archive.PART + b"z"
    first = value.register_request(raw, request_identity="one")
    before = {str(p): p.read_bytes() for p in value.objects.root.rglob("*.blob")}
    second = value.register_request(raw, request_identity="two")
    assert first["raw_sha256"] == second["raw_sha256"]
    assert before == {str(p): p.read_bytes() for p in value.objects.root.rglob("*.blob")}
    manifest = value.finalize(expected_chunks={})
    assert all(r["decoded"] == raw for r in read(value, manifest) if r["kind"] == "request")


def test_full_chunk_rows_statuses_labels_and_metadata_survive(tmp_path):
    value = writer(tmp_path)
    records = [dict(attempt=i, status=("PRUNED" if i % 3 == 0 else "COMPLETE"),
        score=None if i % 3 == 0 else float(i), params=dict(p=i), label=("a", i),
        observed=np.array([i, -i], dtype=">i8")) for i in range(128)]
    chunk = ColumnarResearchTableV1.from_records(table_name="trials", chunk_id="fold0-trials", records=records)
    value.append_chunk(chunk)
    manifest = value.finalize(expected_chunks={"fold0-trials": dict(table="trials", rows=128)})
    restored = next(r for r in read(value, manifest) if r["kind"] == "table_chunk")
    actual = archive.restore_chunk(restored["decoded"])
    assert actual.row_count == 128 and actual.logical_digest == chunk.logical_digest
    assert [r["status"] for r in actual.to_records()] == [r["status"] for r in records]
    assert manifest["table_chunks"] == 1


def test_finish_account_retains_all_declared_extras_without_native_duplication(tmp_path):
    @dataclass
    class Wrapper:
        native: object
        metadata: dict
        observation_history: object
        score: object
        future_field: object
    value = writer(tmp_path)
    number, _, _ = account(value, tmp_path)
    source = np.array([1., -0., np.nan])
    value.finish_account(number, Wrapper(object(), {}, None, dict(nav=source), dict(extra="kept")))
    source[:] = 0
    restored = next(r["decoded"] for r in read(value, value.finalize(expected_chunks={})) if r["kind"] == "supplement")
    assert set(restored["fields"]) == {"score", "future_field", "metadata", "observation_history"}
    assert restored["fields"]["future_field"] == dict(extra="kept")
    nav = restored["fields"]["score"]["nav"]
    assert nav.tobytes() == np.array([1., -0., np.nan]).tobytes()
    with pytest.raises(ValueError): nav.setflags(write=True)


def test_native_is_durable_before_supplement_failure_and_no_retry(tmp_path):
    value = writer(tmp_path)
    number, _, path = account(value, tmp_path)
    before = {str(p): p.read_bytes() for p in path.rglob("*") if p.is_file()}
    with pytest.raises((TypeError, ValueError)):
        value.supplement(number, object())
    assert before == {str(p): p.read_bytes() for p in path.rglob("*") if p.is_file()}
    assert not (value.root / "manifest.json").exists()
    assert json.loads((value.root / f"record-{value.count-1:06d}.json").read_bytes())["kind"] == "supplement_failure"
    with pytest.raises(ValueError, match="closed or failed writer cannot retry"):
        value.supplement(number, dict(score=0))


def test_cannot_publish_score_before_native_or_seal_incomplete_account(tmp_path):
    value = writer(tmp_path)
    request = value.register_request(b"request", request_identity="request")
    number = value.begin_account(request=request, binding=dict(params=1), native_binding=dict(invocation=1))
    with pytest.raises(ValueError, match="native must be durable before supplement"):
        value.supplement(number, dict(score=1))
    assert not (value.root / "manifest.json").exists()
    other = archive.StudyArchive(tmp_path / "other", binding={})
    ref = other.register_request(b"request", request_identity="request")
    other.begin_account(request=ref, binding={}, native_binding=dict(invocation=1))
    with pytest.raises(ValueError, match="incomplete account remains"):
        other.finalize(expected_chunks={})


def test_native_packet_cannot_be_substituted_for_second_account(tmp_path):
    value = writer(tmp_path)
    a, request, path = account(value, tmp_path)
    value.supplement(a, dict(score=1))
    b = value.begin_account(request=request, binding=dict(params=2), native_binding=dict(params=2))
    with pytest.raises(ValueError, match="cannot substitute for another account"):
        value.attach_native(b, path, manifest_sha256=store.digest((path / "manifest.json").read_bytes()))


@pytest.mark.parametrize("limit,number", [("max_bytes", 1), ("max_object_bytes", 1),
    ("max_records", 1), ("max_accounts", 1)])
def test_finite_limits_fail_closed_and_retain_prefix(tmp_path, limit, number):
    caps = archive.Limits(**{limit: number})
    if limit in {"max_bytes", "max_object_bytes"}:
        with pytest.raises(ValueError): writer(tmp_path, limits=caps)
        return
    value = writer(tmp_path, limits=caps)
    if limit == "max_records":
        with pytest.raises(ValueError, match="record count budget"):
            value.register_request(b"request", request_identity="input")
    else:
        ref = value.register_request(b"request", request_identity="input")
        value.begin_account(request=ref, binding={}, native_binding=dict(invocation=1))
        with pytest.raises(ValueError, match="account intent budget"):
            value.begin_account(request=ref, binding={}, native_binding=dict(invocation=2))
    assert not (value.root / "manifest.json").exists() and value.poisoned


@pytest.mark.parametrize("value", [0, -1, True, 1.5, 2**60])
def test_limit_schema_is_strict(value):
    with pytest.raises(ValueError): archive.Limits(max_records=value).validate()


def test_root_is_create_only_and_parent_symlink_rejected(tmp_path):
    value = writer(tmp_path)
    before = (value.root / "intent.json").read_bytes()
    with pytest.raises(FileExistsError): writer(tmp_path)
    assert before == (value.root / "intent.json").read_bytes()
    (tmp_path / "alias").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match="unsafe or missing directory"):
        archive.StudyArchive(tmp_path / "alias/study2", binding={})


@pytest.mark.parametrize("fault", ["record", "manifest", "commit", "intent", "blob", "orphan", "orphan-blob", "native"])
def test_corruption_or_orphan_fails_complete_readback(tmp_path, fault):
    value = writer(tmp_path)
    a, _, native = account(value, tmp_path)
    value.supplement(a, dict(score=1))
    manifest = value.finalize(expected_chunks={})
    if fault == "orphan": (value.root / "extra.json").write_bytes(b"{}")
    elif fault == "orphan-blob":
        folder = next(p for p in value.objects.root.iterdir() if p.is_dir())
        (folder / ("f" * 64 + ".blob")).write_bytes(b"unknown")
    else:
        path = {"record": value.root / "record-000001.json", "manifest": value.root / "manifest.json",
            "commit": value.root / "COMMIT", "intent": value.root / "intent.json",
            "native": native / "manifest.json"}.get(fault)
        if fault == "blob": path = next(value.objects.root.rglob("*.blob"))
        raw = path.read_bytes()
        replace_file(path, raw[:-1] + bytes([raw[-1] ^ 1]))
    with pytest.raises((ValueError, UnicodeDecodeError)):
        read(value, manifest)


def test_full_account_publisher_uses_one_packet_and_missing_root_is_not_recovery(tmp_path):
    value = writer(tmp_path)
    ref = value.register_request(b"request", request_identity="r")
    number = value.begin_account(request=ref, binding=dict(params=1), native_binding=dict(test=True))
    value.publish_native(number, result(), binding=dict(test=True), provenance=PROVENANCE)
    value.supplement(number, dict(score=None, reason="INSUFFICIENT_SAMPLE"))
    manifest = value.finalize(expected_chunks={})
    assert len([r for r in read(value, manifest) if r["kind"] == "native_packet"]) == 1
    assert len(list(value.root.glob("native-*"))) == 1
    missing = tmp_path / "incomplete"
    missing.mkdir()
    with pytest.raises(ValueError, match="unsafe or missing payload"):
        archive.read_records(missing, manifest_sha256="0" * 64)


def test_stream_is_explicitly_a_single_record_iterator_not_a_full_result_cache(tmp_path):
    value = writer(tmp_path)
    value.register_request(b"body", request_identity="r")
    manifest = value.finalize(expected_chunks={})
    iterator = archive.iter_records(value.root, manifest_sha256=manifest["manifest_sha256"])
    assert iter(iterator) is iterator
    assert next(iterator)["kind"] == "binding"
    assert next(iterator)["kind"] == "request"
    assert next(iterator)["kind"] == "source_chunk_roster"
    with pytest.raises(StopIteration): next(iterator)


@pytest.mark.parametrize("roster", [{}, {"missing": dict(table="trials", rows=128)},
    {"fold0": dict(table="trials", rows=127)}])
def test_missing_source_ledger_chunks_or_rows_cannot_be_sealed(tmp_path, roster):
    value = writer(tmp_path)
    value.append_chunk(ColumnarResearchTableV1.from_records(table_name="trials", chunk_id="fold0",
        records=[dict(attempt=i) for i in range(128)]))
    with pytest.raises(ValueError, match="source (chunk roster incomplete|table row census differs)"):
        value.finalize(expected_chunks=roster)
    assert not (value.root / "COMMIT").exists()


def test_copied_native_packet_cannot_bind_to_different_policy(tmp_path):
    value = writer(tmp_path)
    ref = value.register_request(b"same request", request_identity="r")
    number = value.begin_account(request=ref, binding=dict(params=2), native_binding=dict(params=2))
    path = tmp_path / "wrong-packet"
    manifest = packed.write_output(path, result(), binding=dict(params=1), provenance=PROVENANCE)
    with pytest.raises(ValueError, match="differs from pre-dispatch binding"):
        value.attach_native(number, path, manifest_sha256=manifest["manifest_sha256"])


def test_native_budget_checked_before_any_packet_publication(tmp_path):
    value = writer(tmp_path, limits=archive.Limits(max_bytes=2 * 1024**2))
    ref = value.register_request(b"request", request_identity="r")
    number = value.begin_account(request=ref, binding={}, native_binding=dict(invocation=1))
    with pytest.raises(ValueError, match="native publication budget before mutation"):
        value.publish_native(number, result(), binding=dict(invocation=1), provenance=PROVENANCE,
            limits=packed.Limits(max_encoded_bytes=2 * 1024**2))
    assert not (value.root / f"native-{number:06d}").exists()


def test_finish_account_does_not_touch_score_before_native(tmp_path):
    @dataclass
    class Trap:
        score: object
        def __getattribute__(self, key):
            if key == "score": raise AssertionError("score read before native custody")
            return object.__getattribute__(self, key)
    value = writer(tmp_path)
    ref = value.register_request(b"request", request_identity="r")
    number = value.begin_account(request=ref, binding={}, native_binding=dict(invocation=1))
    with pytest.raises(ValueError, match="native must be durable before supplement"):
        value.finish_account(number, Trap(None))


@pytest.mark.parametrize("kind,field", [("binding", "object"), ("account_intent", "binding"),
    ("supplement", "object"), ("account_intent", "native_binding_sha256")])
def test_rehashed_record_cannot_omit_required_payload_fields(tmp_path, kind, field):
    value = writer(tmp_path)
    number, _, _ = account(value, tmp_path)
    value.supplement(number, dict(score=None))
    manifest = value.finalize(expected_chunks={})
    previous, changed = None, False
    for index in range(manifest["record_count"]):
        path = value.root / f"record-{index:06d}.json"
        row = json.loads(path.read_bytes())
        if row["kind"] == kind and not changed:
            del row["payload"][field]
            changed = True
        row["previous_sha256"] = previous
        raw = store.json_bytes(row)
        replace_file(path, raw)
        previous = store.digest(raw)
    assert changed
    manifest = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    manifest["head_sha256"] = previous
    raw = store.json_bytes(manifest)
    replace_file(value.root / "manifest.json", raw)
    manifest["manifest_sha256"] = store.digest(raw)
    replace_file(value.root / "COMMIT", store.json_bytes(dict(schema=archive.SCHEMA + ".commit",
        manifest_sha256=manifest["manifest_sha256"])))
    with pytest.raises(ValueError, match="exact record payload schema/opening binding required"):
        read(value, manifest)


def test_object_shard_parent_entries_are_fsynced_before_record_publication(tmp_path, monkeypatch):
    paths, original = [], os.fsync
    def observe(fd):
        paths.append(os.readlink(f"/proc/self/fd/{fd}"))
        return original(fd)
    monkeypatch.setattr(os, "fsync", observe)
    value = writer(tmp_path)
    value.register_request(b"immutable", request_identity="request")
    assert str(value.root) in paths and str(value.objects.root) in paths
    assert any(str(value.objects.root) + "/" in path for path in paths)


def test_final_wrapper_metadata_history_and_actual_score_declared_fields(tmp_path):
    from dataclasses import fields
    from quantbt.metrics.financial_wfo import FinancialWfoScore, FinancialWfoStatus
    @dataclass(slots=True)
    class History:
        header: dict
        buffers: dict
    @dataclass(slots=True)
    class Wrapper:
        native: object
        metadata: dict
        observation_history: object
        score: object
    score = FinancialWfoScore(end_times_ns=np.array([10, 20], dtype="i8"), nav=np.array([20., 20.]),
        unit_nav=np.array([1., 1.]), returns=np.array([0., 0.]), valid=np.array([True, True]),
        sample_status=(FinancialWfoStatus.VALID,) * 2, sample_reasons=(None, None), opening_at_ns=0,
        opening_nav=20., status=FinancialWfoStatus.ZERO_VARIANCE, reason="authored constant NAV",
        original_fill_count=0, reporting=None, source_identity="authored-existing-fields-not-scoring")
    history = History(dict(source_revision="r2", dtype=np.dtype("<i8")), dict(times=np.array([10, 20], dtype="i8")))
    wrapper = Wrapper(object(), dict(post_score_metric_identity=score.identity, extra_revision="r2"), history, score)
    value = writer(tmp_path)
    number, _, _ = account(value, tmp_path)
    value.finish_account(number, wrapper)
    restored = next(r["decoded"]["fields"] for r in read(value, value.finalize(expected_chunks={})) if r["kind"] == "supplement")
    assert set(restored) == {"metadata", "observation_history", "score"}
    assert restored["metadata"] == wrapper.metadata
    assert restored["observation_history"]["fields"]["header"]["source_revision"] == "r2"
    assert set(restored["score"]["fields"]) == {f.name for f in fields(score)}
    assert restored["score"]["fields"]["identity"] == score.identity
    assert restored["score"]["fields"]["status"]["value"] == "ZERO_VARIANCE"
    assert restored["score"]["fields"]["nav"].tobytes() == score.nav.tobytes()


@pytest.mark.parametrize("field", ["account_intents", "table_chunks"])
def test_boolean_census_cannot_impersonate_zero_count(tmp_path, field):
    value = writer(tmp_path)
    manifest = value.finalize(expected_chunks={})
    row = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    row[field] = False
    raw = store.json_bytes(row)
    replace_file(value.root / "manifest.json", raw)
    manifest["manifest_sha256"] = store.digest(raw)
    replace_file(value.root / "COMMIT", store.json_bytes(dict(schema=archive.SCHEMA + ".commit", manifest_sha256=manifest["manifest_sha256"])))
    with pytest.raises(ValueError, match="manifest schema/state/budget"):
        read(value, manifest)


def test_pure_capacity_reservation_precedes_native_and_writes_nothing(tmp_path):
    value = writer(tmp_path)
    before = {str(p): p.read_bytes() for p in value.root.rglob("*") if p.is_file()}
    admitted = value.admit_capacity(16 * 1024**2, records=12)
    assert admitted["available_bytes"] >= admitted["reserved_bytes"]
    for amount, records in ((value.limits.max_bytes, 12), (1, value.limits.max_records), (True, 12), (1, False)):
        with pytest.raises(ValueError): value.admit_capacity(amount, records=records)
    assert before == {str(p): p.read_bytes() for p in value.root.rglob("*") if p.is_file()}
    assert value.accounts == {} and not value.poisoned
