"""Authored archive tests only; none of these fixtures executes finance."""
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import joint166_archive as archive
from tools.q121_runtime import joint166_archive_columns as columns
from tools.q121_runtime.controller_controls_output import AUDIT_FIELDS
from tools.q121_runtime.limited165 import packets

SHA = "a" * 64
PROVENANCE = dict(kind="synthetic_test", fidelity="AUTHORED_NOT_NATIVE")


def audit_rows():
    rows = []
    for index, (raw, reason, status) in enumerate(((None, None, "OPEN"),
            (2**127-1, "ENTRY", "FILLED"), (-(2**127), "STOP", None))):
        rows.append(dict(bar_id=2**64-1-index, source_event_id=100+index,
            source_economic_at=-(2**63)+index, committed_at=2**63-1-index,
            order_id=None if index == 0 else 2**64-1, reason=reason,
            requested_lots=-10, actual_fill_lots=3, actual_position_lots=-7,
            average_entry=-0.0 if index == 0 else 123.25,
            stop_ticks=None if index == 0 else -12, take_ticks=None,
            raw_stop_numerator=raw, raw_take_numerator=raw,
            level_denominator=None if raw is None else 2**126,
            ambiguous=index == 2, status=status))
    return rows


def result():
    native = NS(balance_counts=np.array([20_000, -20], dtype="<i8"),
        position_ids=np.array([2**64-1], dtype="<u8"),
        nested=NS(rates=np.asarray([1.001, -0.0], dtype="<f8")),
        bar_controller=dict(schema_version=2, audit_budget=dict(schema_version=2, maximum_rows=131072), audit_dropped=0,
            audit_detail_status="AVAILABLE", future_v2_metadata=dict(finite=True, maximum=200000),
            audit=audit_rows()), observation_history=NS(complete=True,
                times=np.array([0, 10, 20], dtype="<i8"), nav=np.array([20_000., 20_001., 20_002.])))
    history = NS(buffers=dict(times=np.array([0, 10, 20], dtype="<i8"),
                             nav=np.array([20_000., 20_001., 20_002.])),
                 header=dict(complete=True, layout=["times", "nav"], opening=0, terminal=20))
    return NS(native=native, metadata=dict(status="OK", request_sha256=SHA,
        future_metadata=dict(cutoff=20, labels=[None, "kept"])), observation_history=history)


def write(root, value=None, **kwargs):
    return archive.write_output(root, result() if value is None else value,
                                binding=dict(request_sha256=SHA), provenance=PROVENANCE, **kwargs)


def read(root, manifest):
    return archive.read_output(root, manifest_sha256=manifest["manifest_sha256"])


def replace_file(path, raw):
    path.chmod(0o644)
    path.write_bytes(raw)


def manifest_json(root):
    return json.loads((root / archive.MANIFEST).read_bytes())


def resign(root, manifest):
    raw = store.json_bytes(manifest)
    sha = store.digest(raw)
    replace_file(root / archive.MANIFEST, raw)
    replace_file(root / archive.COMMIT, store.json_bytes(dict(schema=archive.SCHEMA + ".commit", manifest_sha256=sha)))
    return dict(manifest, manifest_sha256=sha)


def edit_tree(root, change):
    manifest = manifest_json(root)
    index = manifest["root_segment"]
    path = root / archive._name(index)
    record = json.loads(path.read_bytes())
    raw = store.get_blob(root / "blobs", record["payloads"]["header"], "header")
    tree = store.json_object(raw)
    change(tree)
    record["payloads"]["header"] = store.BlobStore(root / "blobs").put(store.json_bytes(tree))
    raw = store.json_bytes(record)
    replace_file(path, raw)
    manifest["segments"][index] = dict(sha256=store.digest(raw), bytes=len(raw))
    return resign(root, manifest)


def assert_same(a, b):
    if type(a) is np.ndarray:
        assert type(b) is np.ndarray and a.dtype.str == b.dtype.str and a.shape == b.shape
        order = "F" if a.flags.f_contiguous and not a.flags.c_contiguous else "C"
        assert a.tobytes(order=order) == b.tobytes(order=order)
        assert not b.flags.writeable
        with pytest.raises(ValueError):
            b.setflags(write=True)
    elif type(a) is NS:
        assert set(vars(a)) == set(vars(b))
        for key, value in vars(a).items():
            assert_same(value, getattr(b, key))
    elif type(a) is dict:
        assert type(b) is dict and a.keys() == b.keys()
        for key in a:
            assert_same(a[key], b[key])
    elif type(a) in (list, tuple):
        assert len(a) == len(b)
        for left, right in zip(a, b, strict=True):
            assert_same(left, right)
    elif type(a) is float:
        assert np.asarray(a, dtype="<f8").tobytes() == np.asarray(b, dtype="<f8").tobytes()
    else:
        assert type(a) is type(b) and a == b


def test_whole_synthetic_roundtrip_preserves_every_field_and_i128(tmp_path):
    value, root = result(), tmp_path / "packet"
    manifest = write(root, value)
    packet = read(root, manifest)
    assert_same(value.native, packet.result.native)
    assert_same(value.metadata, packet.result.metadata)
    assert_same(value.observation_history, packet.result.observation_history)
    assert packet.manifest["complete_output"] is True
    assert packet.manifest["financial_qualification"] == "NOT_PERFORMED"
    assert packet.result.native.bar_controller["audit_budget"] == dict(schema_version=2, maximum_rows=131072)
    assert type(packet.result.native.bar_controller["audit_budget"]["maximum_rows"]) is int
    rows = packet.result.native.bar_controller["audit"]
    assert rows[1]["raw_stop_numerator"] == 2**127-1
    assert rows[2]["raw_take_numerator"] == -(2**127)
    assert rows[0]["raw_stop_numerator"] is None
    record = store.json_object((root / archive._name(manifest["root_segment"])).read_bytes())
    tree = store.json_object(store.get_blob(root / "blobs", record["payloads"]["header"], "header"))
    audit = tree["native"]["$object"]["bar_controller"]["audit"]
    assert set(audit) == {columns.TAG}
    assert set(audit[columns.TAG]["columns"]) == set(AUDIT_FIELDS)
    assert "requested_lots" not in audit


def test_many_packets_do_not_claim_whole_account_fits_legacy_cap(tmp_path):
    value, root = result(), tmp_path / "large"
    value.native.large = np.arange(700_000, dtype="<u8").reshape(1000, 700)
    manifest = write(root, value)
    assert manifest["raw_bytes"] > packets.MAX_BYTES
    packet = read(root, manifest)
    assert_same(value.native.large, packet.result.native.large)
    assert manifest["raw_bytes"] < archive.Limits().max_raw_bytes
    root_header_bytes = 0
    for index in range(len(manifest["segments"])):
        record_raw = (root / archive._name(index)).read_bytes()
        record = store.json_object(record_raw)
        blobs = record["payloads"]
        assert len(record["arrays"]) <= 256
        assert sum(ref["raw_bytes"] for ref in blobs.values()) + len(record_raw) <= packets.MAX_BYTES
        assert blobs["header"]["raw_bytes"] + len(record_raw) <= packets.MAX_HEADER
        if index == manifest["root_segment"]:
            root_header_bytes = blobs["header"]["raw_bytes"]
    assert len((root / archive.MANIFEST).read_bytes()) + root_header_bytes <= packets.MAX_HEADER


def test_noncontiguous_fortran_big_endian_scalar_and_empty_are_readonly(tmp_path):
    value, root = result(), tmp_path / "layouts"
    value.native.layouts = dict(noncontiguous=np.arange(48, dtype=">i8").reshape(6, 8)[::2, ::-2],
        fortran=np.asfortranarray(np.arange(12, dtype="<f8").reshape(3, 4)),
        scalar=np.array(-0.0), empty=np.empty((0, 3), dtype="<i2"))
    manifest = write(root, value)
    packet = read(root, manifest)
    assert_same(value.native.layouts, packet.result.native.layouts)
    assert packet.result.native.layouts["fortran"].flags.f_contiguous


def test_source_arrays_can_change_without_changing_published_snapshot(tmp_path):
    value, root = result(), tmp_path / "snapshot"
    before = value.native.balance_counts.tobytes()
    manifest = write(root, value)
    value.native.balance_counts[:] = 0
    assert read(root, manifest).result.native.balance_counts.tobytes() == before


def test_shared_getter_traversal_keeps_risk_summary_and_future_fields(tmp_path):
    value, root, calls = result(), tmp_path / "risk-getter", []

    def summary():
        calls.append("risk_summary")
        return dict(future_field=dict(amounts=np.array([10, 20], dtype="<i8")))

    value.native.risk_summary = summary
    manifest = write(root, value)
    packet = read(root, manifest)
    assert calls == ["risk_summary"]
    assert_same(np.array([10, 20], dtype="<i8"),
                packet.result.native.risk_summary["future_field"]["amounts"])


def test_capture_depth_limit_is_not_reset_by_child_delegation(tmp_path):
    value, root = result(), tmp_path / "depth"
    nested = None
    for _ in range(30):
        nested = [nested]
    value.metadata["nested"] = nested
    with pytest.raises(ValueError, match="limited packet: output nesting budget exceeded"):
        write(root, value)
    assert (root / archive.FAILURE).is_file()
    assert not (root / archive.COMMIT).exists()


def test_columns_preserve_nan_payload_negative_zero_and_dictionary_nulls():
    rows = audit_rows()
    bits = np.array([0x7ff8000000000042], dtype="<u8")
    rows[1]["average_entry"] = bits.view("<f8")[0].item()
    rows[2]["reason"], rows[2]["status"] = "", "non-ascii-\u03a9"
    arrays = []

    def emit(value):
        arrays.append(np.frombuffer(value.tobytes(), dtype=value.dtype).reshape(value.shape))
        return len(arrays)-1

    tag = columns.encode_audit(rows, emit)
    decoded = columns.decode_audit(tag, arrays.__getitem__)
    assert_same(rows, decoded)
    assert all(not a.dtype.hasobject and not a.flags.writeable for a in arrays)


@pytest.mark.parametrize("field,value", [("bar_id", -1), ("order_id", 2**64),
    ("requested_lots", 2**63), ("committed_at", True),
    ("raw_stop_numerator", 2**127), ("level_denominator", -(2**127)-1),
    ("ambiguous", 1), ("average_entry", 1), ("reason", object())])
def test_invalid_column_types_or_integer_ranges_are_rejected(field, value):
    rows = audit_rows()
    rows[0][field] = value
    with pytest.raises(ValueError):
        columns.encode_audit(rows, lambda _: None)


@pytest.mark.parametrize("change", [lambda row: row.pop("raw_stop_numerator"),
                                     lambda row: row.update(unregistered=1)])
def test_audit_roster_is_not_projected(change):
    rows = audit_rows()
    change(rows[0])
    with pytest.raises(ValueError, match="complete audit field roster"):
        columns.encode_audit(rows, lambda _: None)


@pytest.mark.parametrize("fault", ["dtype", "shape", "mask", "null", "code", "orphan", "fields"])
def test_malformed_columns_masks_and_dictionaries_are_rejected(fault):
    arrays = []

    def frozen(value):
        return np.frombuffer(value.tobytes(), dtype=value.dtype).reshape(value.shape)

    def emit(value):
        arrays.append(frozen(value))
        return len(arrays)-1

    tag = columns.encode_audit(audit_rows(), emit)
    spec = tag[columns.TAG]["columns"]
    if fault == "dtype":
        index = spec["bar_id"]["values"]
        arrays[index] = frozen(np.array([1, 2, 3], dtype="<i8"))
    elif fault == "shape":
        index = spec["raw_stop_numerator"]["values"]
        arrays[index] = arrays[index].reshape(-1)
    elif fault == "mask":
        index = spec["order_id"]["valid"]
        arrays[index] = frozen(np.array([0, 1, 1], dtype="uint8"))
    elif fault == "null":
        index = spec["raw_stop_numerator"]["values"]
        data = arrays[index].copy()
        data[0, 0] = 1
        arrays[index] = frozen(data)
    elif fault == "code":
        index = spec["reason"]["values"]
        arrays[index] = frozen(np.array([0, 1000, 0], dtype="<u4"))
    elif fault == "orphan":
        index = spec["reason"]["values"]
        arrays[index] = frozen(np.array([0, 0, 0], dtype="<u4"))
    else:
        spec.pop("reason")
    with pytest.raises(ValueError):
        columns.decode_audit(tag, arrays.__getitem__)


def test_audit_row_limit_is_finite_and_empty_rows_remain_lossless():
    with pytest.raises(ValueError, match="row budget"):
        columns.encode_audit([{}] * 200001, lambda _: None)
    arrays = []

    def emit(value):
        arrays.append(np.frombuffer(value.tobytes(), dtype=value.dtype).reshape(value.shape))
        return len(arrays)-1

    tag = columns.encode_audit([], emit)
    assert columns.decode_audit(tag, arrays.__getitem__) == []


def test_exception_and_no_result_are_captured_but_uncertified(tmp_path):
    root = tmp_path / "exception"
    error = ValueError("retained failure")
    error.owner_id = 7
    manifest = archive.write_output(root, None, binding={}, provenance=PROVENANCE, exception=error)
    packet = read(root, manifest)
    assert packet.result.exception["message"] == "retained failure"
    assert packet.result.exception["attributes"] == dict(owner_id=7)
    assert not manifest["complete_output"] and not manifest["capture_complete"]
    assert manifest["financial_qualification"] != "PASS"


def test_result_plus_error_preserves_whole_result_without_success(tmp_path):
    value, root = result(), tmp_path / "partial"
    manifest = write(root, value, exception=RuntimeError("partial adaptation"))
    packet = read(root, manifest)
    assert_same(value.native, packet.result.native)
    assert manifest["capture_complete"] and not manifest["complete_output"]
    assert packet.result.exception["message"] == "partial adaptation"


def test_getter_error_is_preserved_not_converted_to_empty_or_success(tmp_path):
    def broken(_):
        raise RuntimeError("getter failed")
    # Class spelling is an authored codec fixture, not observed native evidence.
    cls = type("FinancialReplayOutputCore", (), dict(__module__="_quantbt_native",
                                                    nav=property(lambda _: 20_000.), broken=property(broken)))
    value, root = result(), tmp_path / "getter-error"
    value.native = cls()
    manifest = write(root, value)
    packet = read(root, manifest)
    assert not manifest["capture_complete"] and not manifest["complete_output"]
    assert packet.result.capture_errors[0]["path"] == "native.broken"
    assert packet.result.native.broken == {"$capture_error": 0}
    assert packet.result.native.nav == 20_000.


def test_actual_provenance_requires_exact_root_not_an_origin_claim(tmp_path):
    with pytest.raises(ValueError, match="exact actual native root"):
        archive.write_output(tmp_path / "wrong", result(), binding={}, provenance=dict(kind="actual_native"))
    assert (tmp_path / "wrong" / archive.FAILURE).is_file()
    assert not (tmp_path / "wrong" / archive.COMMIT).exists()


def test_actual_provenance_rejects_missing_owner_even_with_exception(tmp_path):
    root = tmp_path / "actual-without-owner"
    with pytest.raises(ValueError, match="exact actual native root required"):
        archive.write_output(root, None, binding={}, provenance=dict(kind="actual_native"),
                             exception=ValueError("owner absent"))
    failure = store.json_object((root / archive.FAILURE).read_bytes())
    assert failure["supplied_exception"]["message"] == "owner absent"
    assert not (root / archive.COMMIT).exists()


def test_global_header_cap_includes_both_binding_copies_and_intent(tmp_path):
    root = tmp_path / "global-header"
    with pytest.raises(ValueError, match="global header/manifest/intent overflow"):
        archive.write_output(root, result(), binding=dict(padding="x" * (archive.HEADER_CAP//2)),
                             provenance=PROVENANCE)
    assert (root / archive.FAILURE_INTENT).is_file()
    assert not (root / archive.COMMIT).exists()


def test_cold_global_header_cap_counts_resigned_large_intent(tmp_path):
    root = tmp_path / "cold-global"
    write(root)
    manifest = manifest_json(root)
    manifest["binding"]["padding"] = "x" * (archive.HEADER_CAP//2)
    intent = store.json_object((root / archive.INTENT).read_bytes())
    intent["binding"] = manifest["binding"]
    raw = store.json_bytes(intent)
    replace_file(root / archive.INTENT, raw)
    manifest["intent_sha256"] = store.digest(raw)
    manifest = resign(root, manifest)
    with pytest.raises(ValueError, match="global header/manifest/intent cap"):
        read(root, manifest)


def test_binding_and_provenance_are_deep_snapshots_before_getters(tmp_path):
    root, value = tmp_path / "binding-snapshot", result()
    binding = dict(nested=dict(values=[1]))
    provenance = dict(kind="synthetic_test", nested=dict(label="before"))

    def mutate():
        binding["nested"]["values"].append(2)
        provenance["kind"] = "actual_native"
        provenance["nested"]["label"] = "after"
        return dict(kept=True)

    value.native.risk_summary = mutate
    manifest = archive.write_output(root, value, binding=binding, provenance=provenance)
    packet = read(root, manifest)
    assert binding["nested"]["values"] == [1, 2]
    assert packet.manifest["binding"] == dict(nested=dict(values=[1]))
    assert packet.manifest["provenance"] == dict(kind="synthetic_test", nested=dict(label="before"))


def test_intent_binding_does_not_equate_bool_and_integer(tmp_path):
    root = tmp_path / "strict-intent"
    manifest = archive.write_output(root, result(), binding=dict(value=1), provenance=PROVENANCE)
    intent = store.json_object((root / archive.INTENT).read_bytes())
    intent["binding"]["value"] = True
    raw = store.json_bytes(intent)
    replace_file(root / archive.INTENT, raw)
    manifest = manifest_json(root)
    manifest["intent_sha256"] = store.digest(raw)
    manifest = resign(root, manifest)
    with pytest.raises(ValueError, match="intent binding"):
        read(root, manifest)


def test_nested_getter_errors_in_error_attributes_are_all_retained(tmp_path):
    def detail_bad(_):
        raise RuntimeError("nested getter")

    detail = type("ErrorDetailCore", (), dict(__module__="_quantbt_native", bad=property(detail_bad)))()

    def primary_bad(_):
        error = ValueError("primary getter")
        error.detail = detail
        error.codes = np.array([2**64-1], dtype="<u8")
        raise error

    cls = type("FinancialReplayOutputCore", (), dict(__module__="_quantbt_native", bad=property(primary_bad)))
    root, value = tmp_path / "nested-errors", result()
    value.native = cls()
    manifest = write(root, value)
    packet = read(root, manifest)
    assert len(packet.result.capture_errors) == 2
    first, second = packet.result.capture_errors
    assert first["path"] == "native.bad"
    assert second["path"] == "capture_errors[].exception.attributes.detail.bad"
    assert first["exception"]["attributes"]["detail"].bad == {"$capture_error": 1}
    assert_same(np.array([2**64-1], dtype="<u8"), first["exception"]["attributes"]["codes"])
    assert not manifest["capture_complete"] and not manifest["complete_output"]


def test_failure_intent_blocks_surviving_commit_when_failure_receipt_cannot_write(tmp_path, monkeypatch):
    root, publish = tmp_path / "post-commit-failure", archive._publish

    def failing_publish(path, name, raw):
        if name == archive.FAILURE:
            raise OSError("failure receipt publication failed")
        publish(path, name, raw)
        if name == archive.COMMIT:
            raise OSError("post-publication fsync failed")

    monkeypatch.setattr(archive, "_publish", failing_publish)
    with pytest.raises(OSError, match="post-publication fsync failed"):
        write(root)
    assert (root / archive.COMMIT).is_file() and (root / archive.FAILURE_INTENT).is_file()
    assert not (root / archive.FAILURE).exists()
    sha = store.digest((root / archive.MANIFEST).read_bytes())
    with pytest.raises(ValueError, match="writer failure"):
        archive.read_output(root, manifest_sha256=sha)


def test_content_dedup_does_not_reuse_logical_array_or_writable_storage(tmp_path):
    root, value = tmp_path / "dedup", result()
    array = np.array([5, 6], dtype="<i8")
    value.native, value.metadata, value.observation_history = NS(first=array, second=array), {}, None
    manifest = write(root, value)
    first = store.json_object((root / archive._name(0)).read_bytes())
    second = store.json_object((root / archive._name(1)).read_bytes())
    assert first["payloads"] == second["payloads"]
    packet = read(root, manifest)
    assert_same(array, packet.result.native.first)
    assert_same(array, packet.result.native.second)
    assert not np.shares_memory(packet.result.native.first, packet.result.native.second)


@pytest.mark.parametrize("field", ["valid", "text", "offsets"])
def test_column_masks_and_string_dictionary_storage_must_be_readonly(field):
    arrays = []

    def emit(value):
        arrays.append(np.frombuffer(value.tobytes(), dtype=value.dtype).reshape(value.shape))
        return len(arrays)-1

    tag = columns.encode_audit(audit_rows(), emit)
    index = tag[columns.TAG]["columns"]["reason"][field]
    arrays[index] = arrays[index].copy()
    with pytest.raises(ValueError, match="nullable mask dtype/shape/ownership|text dictionary offsets"):
        columns.decode_audit(tag, arrays.__getitem__)


@pytest.mark.parametrize("limits", [archive.Limits(max_segments=0), archive.Limits(max_segments=1025),
    archive.Limits(chunk_bytes=0), archive.Limits(chunk_bytes=2*1024**2),
    archive.Limits(max_raw_bytes=True), archive.Limits(max_encoded_bytes=-1)])
def test_invalid_limits_do_not_create_output(tmp_path, limits):
    root = tmp_path / "invalid"
    with pytest.raises(ValueError):
        write(root, limits=limits)
    assert not root.exists()


@pytest.mark.parametrize("value", [np.array([object()], dtype=object),
    np.ma.array([1, 2], mask=[False, True]), np.array(["text"])])
def test_object_masked_and_nonnumeric_arrays_fail_closed(tmp_path, value):
    data, root = result(), tmp_path / "unsupported"
    data.native.extra = value
    with pytest.raises(ValueError, match="primitive array"):
        write(root, data)
    assert (root / archive.FAILURE).is_file()
    assert not (root / archive.COMMIT).exists()


def test_segment_overflow_retains_intent_segments_and_active_array(tmp_path):
    value, root = result(), tmp_path / "overflow"
    value.native = NS(large=np.arange(60, dtype="<i8"))
    with pytest.raises(ValueError, match="segment count overflow"):
        write(root, value, limits=archive.Limits(max_segments=2, chunk_bytes=64))
    failure = store.json_object((root / archive.FAILURE).read_bytes())
    assert failure["financial_qualification"] == "UNCERTIFIED"
    assert failure["published_segments"] and len(failure["published_segments"]) == 2
    assert failure["active_array"]["segments"] == [0, 1]
    assert (root / archive.INTENT).is_file()
    assert (root / archive._name(0)).is_file() and (root / archive._name(1)).is_file()
    assert not (root / archive.COMMIT).exists()
    with pytest.raises(ValueError, match="writer failure"):
        archive.read_output(root, manifest_sha256=SHA)


def test_raw_overflow_never_discards_prior_segment_or_marks_success(tmp_path):
    value, root = result(), tmp_path / "raw-overflow"
    value.native = NS(array=np.arange(320, dtype="<i8"))
    with pytest.raises(ValueError, match="raw byte overflow|record byte overflow"):
        write(root, value, limits=archive.Limits(max_raw_bytes=3000, chunk_bytes=512))
    failure = store.json_object((root / archive.FAILURE).read_bytes())
    assert failure["published_segments"]
    assert failure["complete_output"] is False
    assert not (root / archive.COMMIT).exists()


def test_header_overflow_retains_available_capture_and_error(tmp_path):
    value, root = result(), tmp_path / "header-overflow"
    value.metadata["oversized"] = "x" * archive.HEADER_CAP
    with pytest.raises(ValueError, match="header overflow"):
        write(root, value)
    failure = store.json_object((root / archive.FAILURE).read_bytes())
    assert failure["published_segments"]
    assert failure["partial_root_status"] == "RETAINED_IN_BOUNDED_SEGMENTS_UNCERTIFIED"
    reader = archive._Reader(root, dict(segments=failure["published_segments"],
        array_count=failure["array_count"]), archive.Limits())
    partial = store.json_object(reader.array(failure["partial_root_archive"]).tobytes())
    assert partial["metadata"]["oversized"] == value.metadata["oversized"]
    assert failure["exception"]["message"]
    assert failure["complete_output"] is False


def test_output_is_create_only_and_existing_capture_is_untouched(tmp_path):
    root = tmp_path / "once"
    manifest = write(root)
    before = (root / archive.MANIFEST).read_bytes()
    with pytest.raises(FileExistsError):
        write(root)
    assert (root / archive.MANIFEST).read_bytes() == before
    assert read(root, manifest).manifest["complete_output"]


@pytest.mark.parametrize("member", [archive.COMMIT, archive.INTENT, "segment-0000.json"])
def test_missing_required_member_is_rejected(tmp_path, member):
    root = tmp_path / "missing"
    manifest = write(root)
    (root / member).unlink()
    with pytest.raises(ValueError):
        read(root, manifest)


def test_manifest_pin_and_blob_corruption_are_rejected(tmp_path):
    root = tmp_path / "corrupt"
    manifest = write(root)
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        archive.read_output(root, manifest_sha256="b"*64)
    record = store.json_object((root / archive._name(0)).read_bytes())
    blob = root / "blobs" / (record["payloads"]["arrays"]["encoded_sha256"] + ".blob")
    raw = bytearray(blob.read_bytes())
    raw[len(raw)//2] ^= 1
    replace_file(blob, bytes(raw))
    with pytest.raises(ValueError, match="hash/length"):
        read(root, manifest)


@pytest.mark.parametrize("member", ["unexpected.json", "segment-0999.json"])
def test_orphan_members_are_rejected(tmp_path, member):
    root = tmp_path / "orphan"
    manifest = write(root)
    store.write_file(root, member, b"{}")
    with pytest.raises(ValueError, match="orphan archive member"):
        read(root, manifest)


def test_orphan_blob_is_rejected_even_when_valid_and_content_addressed(tmp_path):
    root = tmp_path / "orphan-blob"
    manifest = write(root)
    store.BlobStore(root / "blobs").put(b"unreferenced evidence")
    with pytest.raises(ValueError, match="orphan blob member"):
        read(root, manifest)


def test_reused_array_segments_are_rejected(tmp_path):
    root = tmp_path / "reused"
    write(root)

    def change(tree):
        native = tree["native"]["$object"]
        native["position_ids"] = native["balance_counts"]

    manifest = edit_tree(root, change)
    with pytest.raises(ValueError, match="reused array|reused segment"):
        read(root, manifest)


def test_reused_empty_array_identity_is_rejected(tmp_path):
    root, value = tmp_path / "empty-reuse", result()
    value.native.empties = dict(first=np.empty(0), second=np.empty(0))
    write(root, value)

    def change(tree):
        items = tree["native"]["$object"]["empties"]
        items["second"] = items["first"]

    manifest = edit_tree(root, change)
    with pytest.raises(ValueError, match="reused array"):
        read(root, manifest)


def test_missing_array_reference_is_rejected(tmp_path):
    root = tmp_path / "unknown"
    write(root)

    def change(tree):
        tree["native"]["$object"]["balance_counts"]["$joint_array"]["segments"][0] = 1024

    manifest = edit_tree(root, change)
    with pytest.raises(ValueError, match="missing/reused segment"):
        read(root, manifest)


def test_orphan_segment_from_removed_array_is_rejected(tmp_path):
    root = tmp_path / "orphan-segment"
    write(root)
    manifest = edit_tree(root, lambda tree: tree["native"]["$object"].pop("position_ids"))
    with pytest.raises(ValueError, match="orphan segment"):
        read(root, manifest)


@pytest.mark.parametrize("member", [archive.INTENT, "segment-0000.json", ".campaign164-store.lock"])
def test_symlink_members_are_never_followed(tmp_path, member):
    root = tmp_path / "symlink"
    manifest = write(root)
    path = root / "blobs" / member if member.startswith(".") else root / member
    target = tmp_path / "external"
    target.write_bytes(path.read_bytes())
    path.unlink()
    path.symlink_to(target)
    with pytest.raises(ValueError, match="unsafe"):
        read(root, manifest)


def test_unsafe_parent_and_traversal_are_rejected_without_following(tmp_path):
    actual = tmp_path / "actual"
    actual.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(actual, target_is_directory=True)
    with pytest.raises(ValueError, match="unsafe"):
        write(alias / "packet")
    with pytest.raises(ValueError, match="unsafe path"):
        write(tmp_path / "unused" / ".." / "packet")
    assert not list(actual.iterdir())


def test_forged_success_flag_on_error_is_rejected(tmp_path):
    root = tmp_path / "false-pass"
    manifest = write(root, exception=ValueError("not economic success"))
    manifest = manifest_json(root)
    manifest["complete_output"] = True
    manifest = resign(root, manifest)
    with pytest.raises(ValueError, match="capture status mismatch"):
        read(root, manifest)


def test_failed_writer_receipt_dominates_even_if_manifest_survived(tmp_path):
    root = tmp_path / "failure-dominates"
    manifest = write(root)
    store.write_file(root, archive.FAILURE, store.json_bytes(dict(complete_output=False)))
    with pytest.raises(ValueError, match="writer failure"):
        read(root, manifest)


def test_legacy_single_packet_limits_and_helpers_remain_unmodified():
    assert archive.PACKET_CAP == packets.MAX_BYTES == 4*1024**2
    assert archive.HEADER_CAP == packets.MAX_HEADER == 256*1024
    assert archive.ARRAY_CAP == packets.MAX_ARRAYS == 256
    assert archive.Limits().max_segments == 1024
    assert archive.Limits().max_raw_bytes == 128*1024**2
