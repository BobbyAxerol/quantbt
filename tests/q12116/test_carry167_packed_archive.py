"""Portable authored output-codec tests; score supplements are separate work."""
from copy import deepcopy
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_packed_archive as packed
from tools.q121_runtime import joint166_archive as v1
from tools.q121_runtime import joint166_archive_v2 as v2
from .test_joint166_archive import PROVENANCE, assert_same, replace_file, result


def write(root, value=None, **kwargs):
    return packed.write_output(root, result() if value is None else value,
        binding=dict(case="AUTHORED_PACKED"), provenance=PROVENANCE, **kwargs)


def read(root, manifest):
    return packed.read_output(root, manifest_sha256=manifest["manifest_sha256"])


def packet(root, values, limits=packed.Limits()):
    root.mkdir()
    writer = packed._Writer(root, limits)
    tags = [writer.array(value) for value in values]
    writer.flush()
    manifest = dict(segments=writer.refs, array_count=writer.array_count)
    return writer, tags, packed._Reader(root, manifest, limits)


def test_full_getters_metadata_history_and_bit_exact_layouts(tmp_path):
    value, root, calls = result(), tmp_path/"roundtrip", []
    shared = np.array([0x7ff8000000000042, 0x8000000000000000, 0, 0x7ff0000000000000], dtype=">u8").view(">f8")
    value.native.layouts = dict(bits=shared, independent=shared,
        strided=np.arange(48, dtype=">i8").reshape(6, 8)[::2, ::-2],
        fortran=np.asfortranarray(np.arange(12, dtype="<f4").reshape(3, 4)),
        scalar=np.array(-0.0), empty=np.empty((0, 3), dtype="<i2"),
        boolean=np.array([True, False], dtype="bool"))
    summary = dict(future=dict(values=np.array([2**64-1], dtype="<u8")))
    def risk_summary():
        calls.append("risk_summary")
        return summary
    value.native.risk_summary = risk_summary
    value.metadata["notes"] = "observed-\u03a9-"*1000
    value.native.bar_controller["audit"][1]["average_entry"] = shared[0].item()
    value.native.bar_controller["audit"][2]["reason"] = ""
    value.observation_history.header["issues"] = [[], ["missing-\u03a9"], None]
    manifest = write(root, value, limits=packed.Limits(chunk_bytes=4096))
    value.native.risk_summary = summary
    cold = read(root, manifest).result
    for name in ("native", "metadata", "observation_history"):
        assert_same(getattr(value, name), getattr(cold, name))
    assert calls == ["risk_summary"] and cold.capture_errors == [] and cold.exception is None
    assert cold.native.layouts["fortran"].flags.f_contiguous
    assert not np.shares_memory(cold.native.layouts["bits"], cold.native.layouts["independent"])
    assert manifest["schema"] == packed.SCHEMA and manifest["complete_output"] is True
    assert manifest["capture_complete"] is True and manifest["financial_qualification"] == "NOT_PERFORMED"
    reader = packed._Reader(root, manifest, packed.Limits(**manifest["limits"]))
    envelope, arrays, _ = reader.segment(manifest["root_segment"])
    assert not arrays and set(envelope) == {"schema", "encoding", "metadata_bytes", "tree"}
    assert envelope["schema"] == packed.SCHEMA+".metadata" and envelope["encoding"] == v2.ENCODING
    assert len(envelope["tree"]["$joint_array"]["segments"]) > 1
    tree = packed._decode_tree(reader, envelope)
    assert tree["native"]["$object"]["layouts"]["empty"]["$joint_array"]["segments"] == []


def test_many_logical_arrays_share_actual_bounded_packets_and_release_them(tmp_path):
    value = np.arange(4, dtype="<i8")
    writer, tags, reader = packet(tmp_path/"many", [value]*257)
    assert len(writer.refs) == 2 and len({tag["$joint_array"]["array_id"] for tag in tags}) == 257
    pieces = [tag["$joint_array"]["segments"][0] for tag in tags]
    assert {p["segment"] for p in pieces[:256]} == {0} and pieces[-1]["segment"] == 1
    assert len({p["field"] for p in pieces[:256]}) == 256
    census = packed._Reader(reader.root, reader.manifest, writer.limits)
    for index, count in enumerate((256, 1)):
        raw_before, encoded_before = census.raw_bytes, census.encoded_bytes
        header, arrays, header_bytes = census.segment(index)
        assert len(arrays) == count and set(header["chunks"]) == set(arrays)
        assert sum(a.nbytes for a in arrays.values()) <= packed.PACKED_BYTES == 2*1024**2
        assert census.raw_bytes-raw_before <= v1.PACKET_CAP == 4*1024**2
        assert census.encoded_bytes-encoded_before <= v1.PACKET_CAP
        assert header_bytes+writer.refs[index]["bytes"] <= v1.HEADER_CAP == 256*1024
    outputs = [reader.array(tag) for tag in tags]
    for output in outputs:
        assert_same(value, output)
    assert not np.shares_memory(outputs[0], outputs[1])
    assert not reader.pending_packets and len(reader.consumed) == 257
    reader.finish()


def test_snapshot_is_frozen_before_later_getter_mutates_the_same_owner(tmp_path):
    owner, calls = np.arange(8, dtype="<i8"), []
    before = owner.copy()
    def first(_):
        calls.append("first")
        return owner
    def later(_):
        calls.append("later")
        owner[:] = -9
        return owner
    cls = type("FinancialReplayOutputCore", (), dict(__module__="_quantbt_native",
        a_first=property(first), z_later=property(later)))
    value, root = result(), tmp_path/"freeze"
    value.native = cls()
    manifest = write(root, value)
    owner[:] = 17
    cold = read(root, manifest).result.native
    assert calls == ["first", "later"]
    assert_same(before, cold.a_first)
    assert_same(np.full(8, -9, dtype="<i8"), cold.z_later)


def test_consumption_uses_private_registry_without_mutating_decoder_mapping(tmp_path, monkeypatch):
    from types import MappingProxyType
    _, tags, reader = packet(tmp_path/"immutable-registry", [np.arange(3, dtype="<i8")])
    segment, observed = reader.segment, []
    def observe(index):
        header, arrays, size = segment(index)
        assert type(arrays) is MappingProxyType
        observed.append((arrays, tuple(arrays)))
        return header, arrays, size
    monkeypatch.setattr(reader, "segment", observe)
    output = reader.array(tags[0])
    assert_same(np.arange(3, dtype="<i8"), output)
    assert observed and tuple(observed[0][0]) == observed[0][1]
    assert all(not array.flags.writeable for array in observed[0][0].values())
    assert not reader.pending_packets
    reader.finish()


@pytest.mark.parametrize("writer,reader", [(packed, v1), (packed, v2), (v1, packed), (v2, packed)])
def test_cross_version_readers_reject_without_schema_reinterpretation(tmp_path, writer, reader):
    manifest = writer.write_output(tmp_path/"version", result(), binding={}, provenance=PROVENANCE)
    with pytest.raises(ValueError, match="manifest schema/state"):
        reader.read_output(tmp_path/"version", manifest_sha256=manifest["manifest_sha256"])


def test_big_array_has_contiguous_element_offsets_across_shared_packets(tmp_path):
    value = np.arange(2*1024**2//8+3, dtype=">i8")
    writer, tags, reader = packet(tmp_path/"big", [value])
    pieces = tags[0]["$joint_array"]["segments"]
    assert [p["offset"] for p in pieces] == [0, 1024**2//8, 2*1024**2//8]
    assert [p["segment"] for p in pieces] == [0, 0, 1] and len(writer.refs) == 2
    assert all(set(p) == {"segment", "field", "offset"} for p in pieces)
    assert_same(value, reader.array(tags[0]))
    assert not reader.pending_packets
    reader.finish()


@pytest.mark.parametrize("fault,reason", [("missing", "array bytes/shape/hash mismatch"),
    ("reorder", "packed array segment continuity"), ("duplicate", "duplicate/invalid packed chunk"),
    ("offset", "packed array segment continuity"), ("field", "unknown packed field"),
    ("alias", "packed chunk identity/hash"), ("hash", "array bytes/shape/hash mismatch"),
    ("raw", "array raw cap"), ("dtype", "array dtype/shape/order"),
    ("chunk", "array chunk dtype/size")])
def test_exact_reader_rejects_malformed_descriptors(tmp_path, fault, reason):
    _, tags, reader = packet(tmp_path/"descriptor", [np.arange(6, dtype="<i8")]*2,
        packed.Limits(chunk_bytes=16))
    tag = deepcopy(tags[0])
    spec, pieces = tag["$joint_array"], tag["$joint_array"]["segments"]
    if fault == "missing": pieces.pop()
    elif fault == "reorder": pieces.reverse()
    elif fault == "duplicate": pieces[1] = dict(pieces[0], offset=2)
    elif fault == "offset": pieces[0]["offset"] = 1
    elif fault == "field": pieces[0]["field"] = "native__absent"
    elif fault == "alias": spec["array_id"] = 1
    elif fault == "hash": spec["sha256"] = "0"*64
    elif fault == "raw": spec["raw_bytes"] += 1
    elif fault == "dtype": spec["dtype"] = "|O"
    else: reader.limits = packed.Limits(chunk_bytes=8)
    with pytest.raises(ValueError, match=reason):
        reader.array(tag)


def test_duplicate_logical_and_physical_references_and_orphan_fields(tmp_path, monkeypatch):
    _, tags, reader = packet(tmp_path/"references", [np.arange(2, dtype="<i8")]*2)
    reader.array(tags[0])
    with pytest.raises(ValueError, match="unknown/reused array reference"):
        reader.array(tags[0])
    with pytest.raises(ValueError, match="orphan packed array field"):
        reader.finish()
    alias = deepcopy(tags[1])
    alias["$joint_array"]["segments"] = tags[0]["$joint_array"]["segments"]
    with pytest.raises(ValueError, match="duplicate/invalid packed chunk"):
        reader.array(alias)
    encode = packed._encode_tree
    def omit(writer, raw):
        tree = store.json_object(raw)
        tree["native"]["$object"].pop("balance_counts")
        return encode(writer, store.json_bytes(tree))
    monkeypatch.setattr(packed, "_encode_tree", omit)
    root = tmp_path/"cold-orphan"
    manifest = write(root)
    with pytest.raises(ValueError, match="orphan packed array field"):
        read(root, manifest)


@pytest.mark.parametrize("fault,reason", [("census", "packed header/array census"),
    ("identity", "packed chunk identity schema"), ("hash", "packed chunk identity/hash"),
    ("budget", "packed raw buffer budget")])
def test_exact_chunk_reader_checks_packet_header_and_raw_budget(tmp_path, monkeypatch, fault, reason):
    _, tags, reader = packet(tmp_path/"header", [np.arange(2, dtype="<i8")])
    header, arrays, size = reader.segment(0)
    field = tags[0]["$joint_array"]["segments"][0]["field"]
    if fault == "census": header["chunks"]["native__orphan"] = dict(header["chunks"][field])
    elif fault == "identity": header["chunks"][field]["array_id"] = True
    elif fault == "hash": header["chunks"][field]["raw_sha256"] = "0"*64
    else:
        arrays = dict(arrays)
        arrays[field] = np.zeros(packed.PACKED_BYTES+1, dtype="uint8")
    monkeypatch.setattr(reader, "segment", lambda _: (header, arrays, size))
    with pytest.raises(ValueError, match=reason):
        reader.chunk(0, field, 0, 0)


@pytest.mark.parametrize("fault,reason", [("blob", "encoded payload hash/length mismatch"),
    ("record", "segment manifest hash/length"), ("chain", "segment chain/schema"),
    ("aggregate", "aggregate byte cap")])
def test_real_packet_corruption_and_aggregate_limits_fail_closed(tmp_path, fault, reason):
    root = tmp_path/"corrupt"
    _, tags, reader = packet(root, [np.arange(4, dtype="<i8")])
    path = root/v1._name(0)
    record = store.json_object(path.read_bytes())
    if fault == "blob":
        path = root/"blobs"/(record["payloads"]["arrays"]["encoded_sha256"]+".blob")
        raw = path.read_bytes()
        replace_file(path, raw[:-1]+bytes([raw[-1]^1]))
    elif fault == "record":
        raw = path.read_bytes()
        replace_file(path, raw[:-1]+bytes([raw[-1]^1]))
    elif fault == "chain":
        record["previous_sha256"] = "a"*64
        raw = store.json_bytes(record)
        replace_file(path, raw)
        reader.manifest["segments"][0] = dict(sha256=store.digest(raw), bytes=len(raw))
    else: reader.limits = packed.Limits(max_raw_bytes=64)
    with pytest.raises(ValueError, match=reason):
        reader.array(tags[0])


@pytest.mark.parametrize("limits,reason", [(packed.Limits(max_raw_bytes=64), "raw byte overflow"),
    (packed.Limits(max_encoded_bytes=1), "encoded byte overflow"),
    (packed.Limits(max_segments=1), "segment count overflow")])
def test_failed_budget_publication_cannot_retry(tmp_path, limits, reason):
    root = tmp_path/"budget"
    root.mkdir()
    writer = packed._Writer(root, limits)
    writer.array(np.arange(4, dtype="<i8"))
    if limits.max_segments == 1:
        writer.flush()
        writer.array(np.arange(4, dtype="<i8"))
    with pytest.raises(ValueError, match=reason): writer.flush()
    custody = writer.pending_custody()
    assert custody["publication_failed"] is True and custody["original_owner_required"] is True
    with pytest.raises(ValueError, match="failed packed publication cannot retry"): writer.flush()
    assert writer.pending_custody() == custody


@pytest.mark.parametrize("target", ["packet", "root"])
def test_failed_packet_or_root_publication_blocks_array_and_segment_reuse(tmp_path, monkeypatch, target):
    root, calls = tmp_path/"reuse", []
    root.mkdir()
    writer = packed._Writer(root, packed.Limits())
    if target == "packet": writer.array(np.arange(2, dtype="<i8"))
    def fail(*args, **kwargs):
        calls.append(target)
        raise OSError("authored publication failure")
    monkeypatch.setattr(writer, "_segment_payload", fail)
    with pytest.raises(OSError, match="authored publication failure"):
        writer.flush() if target == "packet" else writer.segment(dict(schema="authored-root"))
    custody = writer.pending_custody()
    assert custody["publication_failed"] is True
    assert custody["original_owner_required"] is (target == "packet")
    state = (writer.array_count, deepcopy(writer.active_array), deepcopy(writer.refs))
    for retry in (lambda: writer.array(np.zeros(1, dtype="uint8")), lambda: writer.segment({})):
        with pytest.raises(ValueError, match="failed packed publication cannot retry"): retry()
        assert writer.pending_custody() == custody
        assert (writer.array_count, writer.active_array, writer.refs) == state
    assert calls == [target]


@pytest.mark.parametrize("mode", ["metadata", "publication"])
def test_failure_preserves_exact_pending_custody_and_never_overwrites(tmp_path, monkeypatch, mode):
    root, owners = tmp_path/"failure", []
    custody, publish = packed._Writer.pending_custody, packed._Writer._segment_payload
    def observe(self):
        owners.append(self)
        return custody(self)
    def fail_second(self, *args, **kwargs):
        if len(self.refs) == 1: raise OSError("authored second publication failure")
        return publish(self, *args, **kwargs)
    monkeypatch.setattr(packed._Writer, "pending_custody", observe)
    if mode == "publication": monkeypatch.setattr(packed._Writer, "_segment_payload", fail_second)
    value = result() if mode == "metadata" else NS(native=NS(large=np.arange(2*1024**2//8+3, dtype="<i8")),
        metadata={}, observation_history=None)
    limits = packed.Limits(max_metadata_bytes=1) if mode == "metadata" else packed.Limits()
    with pytest.raises((ValueError, OSError), match="metadata byte overflow|authored second publication failure"):
        write(root, value, limits=limits)
    writer = owners[0]
    expected = dict(original_owner_required=True, raw_bytes=sum(a.nbytes for a, _ in writer.pending.values()),
        chunks=[dict(field=field, **item) for field, (_, item) in writer.pending.items()],
        publication_failed=mode == "publication")
    assert 0 < expected["raw_bytes"] <= packed.PACKED_BYTES and len(expected["chunks"]) <= v1.ARRAY_CAP
    for name in (v1.FAILURE_INTENT, v1.FAILURE):
        failure = store.json_object((root/name).read_bytes())
        assert failure["pending_custody"] == expected and failure["complete_output"] is False
        assert failure["custody_status"] == "PARTIAL_CAPTURE_OWNER_REQUIRED"
        assert failure["financial_qualification"] == "UNCERTIFIED"
        assert failure["published_segment_count"] == (1 if mode == "publication" else 0)
    assert failure["published_segments"] == writer.refs
    assert (root/v1.INTENT).exists() and not (root/v1.COMMIT).exists()
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError): write(root, value)
    if mode == "publication":
        with pytest.raises(ValueError, match="failed packed publication cannot retry"): writer.flush()
    assert {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()} == before
    with pytest.raises(ValueError, match="writer failure prevents qualification"):
        packed.read_output(root, manifest_sha256="a"*64)


def test_getter_and_supplied_errors_are_retained_without_complete_output(tmp_path):
    def broken(_): raise RuntimeError("authored getter failure")
    cls = type("FinancialReplayOutputCore", (), dict(__module__="_quantbt_native",
        bad=property(broken), nav=property(lambda _: -0.0)))
    value, root = result(), tmp_path/"incomplete"
    value.native = cls()
    error = ValueError("authored supplied failure")
    error.codes = np.array([2**64-1], dtype="<u8")
    manifest = write(root, value, exception=error)
    cold = read(root, manifest).result
    assert manifest["capture_complete"] is False and manifest["complete_output"] is False
    assert manifest["financial_qualification"] == "NOT_PERFORMED"
    assert cold.native.bad == {"$capture_error": 0} and np.signbit(cold.native.nav)
    assert cold.capture_errors[0]["path"] == "native.bad"
    assert cold.capture_errors[0]["exception"]["message"] == "authored getter failure"
    assert cold.exception["message"] == "authored supplied failure"
    assert_same(error.codes, cold.exception["attributes"]["codes"])
