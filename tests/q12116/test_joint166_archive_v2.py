"""Authored lossless storage controls; no financial execution or native import."""
import gc
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import joint166_archive as v1
from tools.q121_runtime import joint166_archive_v2 as v2
from .test_joint166_archive import PROVENANCE, assert_same, result


def write(root, value=None, **kwargs):
    return v2.write_output(root, result() if value is None else value,
                           binding=dict(case="AUTHORED"), provenance=PROVENANCE, **kwargs)


def read(root, manifest):
    return v2.read_output(root, manifest_sha256=manifest["manifest_sha256"])


def rewrite_root(root, manifest, change):
    index = manifest["root_segment"]
    path = root/v1._name(index)
    record = store.json_object(path.read_bytes())
    tree = store.json_object(store.get_blob(root/"blobs", record["payloads"]["header"], "header"))
    change(tree)
    record["payloads"]["header"] = store.BlobStore(root/"blobs").put(store.json_bytes(tree))
    raw = store.json_bytes(record)
    path.chmod(0o644)
    path.write_bytes(raw)
    manifest = dict(manifest)
    manifest.pop("manifest_sha256")
    manifest["segments"][index] = dict(sha256=store.digest(raw), bytes=len(raw))
    raw = store.json_bytes(manifest)
    sha = store.digest(raw)
    for name, payload in ((v1.MANIFEST, raw), (v1.COMMIT,
            store.json_bytes(dict(schema=v2.SCHEMA+".commit", manifest_sha256=sha)))):
        path = root/name
        path.chmod(0o644)
        path.write_bytes(payload)
    return dict(manifest, manifest_sha256=sha)


def test_v1_v2_whole_result_parity_and_array_layouts(tmp_path):
    value = result()
    value.native.layouts = dict(strided=np.arange(48, dtype=">i8").reshape(6, 8)[::2, ::-2],
        fortran=np.asfortranarray(np.arange(12, dtype="<f8").reshape(3, 4)),
        scalar=np.array(-0.0), empty=np.empty((0, 3), dtype="<i2"),
        nan_bits=np.array([0x7ff8000000000042], dtype="<u8").view("<f8"))
    legacy = v1.write_output(tmp_path/"v1", value, binding={}, provenance=PROVENANCE)
    current = write(tmp_path/"v2", value)
    a = v1.read_output(tmp_path/"v1", manifest_sha256=legacy["manifest_sha256"]).result
    b = read(tmp_path/"v2", current).result
    assert_same(a, b)
    assert current["complete_output"] and current["financial_qualification"] == "NOT_PERFORMED"
    assert current["schema"] == v2.SCHEMA


def test_growing_issues_and_reasons_are_retained_not_a_large_header(tmp_path):
    value = result()
    rows = [[] for _ in range(10000)]
    value.native.observation_history.issues = rows
    value.observation_history.header["issues"] = rows
    value.native.order_reasons = ["accepted", "missing-FX-\u03a9", None]*4000
    with pytest.raises(ValueError, match="header.*overflow"):
        v1.write_output(tmp_path/"v1", value, binding={}, provenance=PROVENANCE)
    assert not (tmp_path/"v1"/v1.COMMIT).exists()
    manifest = write(tmp_path/"v2", value)
    cold = read(tmp_path/"v2", manifest).result
    assert_same(value.native, cold.native)
    assert_same(value.observation_history, cold.observation_history)
    raw = (tmp_path/"v2"/v1.MANIFEST).read_bytes()
    intent = (tmp_path/"v2"/v1.INTENT).read_bytes()
    commit = (tmp_path/"v2"/v1.COMMIT).read_bytes()
    root = store.json_object((tmp_path/"v2"/v1._name(manifest["root_segment"])).read_bytes())
    assert root["payloads"]["header"]["raw_bytes"] + len(raw)+len(intent)+len(commit) < v1.HEADER_CAP
    assert len(cold.native.observation_history.issues) == 10000
    assert len(cold.native.order_reasons) == 12000


def test_explicit_aggregate_above_old_store_ceiling_full_readback(tmp_path):
    root = tmp_path/"aggregate"
    source = np.zeros(64*1024**2//8, dtype="<u8")
    value = NS(native=NS(first=source, second=source, third=source), metadata={}, observation_history=None)
    manifest = write(root, value, limits=v2.Limits(max_raw_bytes=256*1024**2))
    assert store.MAX_DECODED < manifest["raw_bytes"] < 256*1024**2
    del source, value
    gc.collect()
    cold = read(root, manifest)
    arrays = [cold.result.native.first, cold.result.native.second, cold.result.native.third]
    assert all(a.shape == (64*1024**2//8,) and a.dtype.str == "<u8"
               and not a.flags.writeable and np.all(a == 0) for a in arrays)
    assert not np.shares_memory(arrays[0], arrays[1])
    with pytest.raises(ValueError, match="max_raw_bytes finite limit"):
        v1.Limits(max_raw_bytes=256*1024**2).validate()
    assert store.MAX_DECODED == 192*1024**2 and store.MAX_ENCODED == 128*1024**2


@pytest.mark.parametrize("writer,reader", [(v1, v2), (v2, v1)])
def test_reader_never_silently_upgrades_or_downgrades(tmp_path, writer, reader):
    manifest = writer.write_output(tmp_path/"packet", result(), binding={}, provenance=PROVENANCE)
    with pytest.raises(ValueError, match="manifest schema/state"):
        reader.read_output(tmp_path/"packet", manifest_sha256=manifest["manifest_sha256"])


@pytest.mark.parametrize("limits", [v2.Limits(max_metadata_bytes=0), v2.Limits(max_metadata_bytes=True),
    v2.Limits(max_metadata_bytes=64*1024**2+1), v2.Limits(max_raw_bytes=512*1024**2+1),
    v2.Limits(max_encoded_bytes=128*1024**2+1), v2.Limits(chunk_bytes=1024**2+1),
    v2.Limits(max_segments=1025), v2.Limits(max_raw_bytes=True)])
def test_invalid_limits_rejected_before_publication(tmp_path, limits):
    with pytest.raises(ValueError, match="finite V2 limit"):
        write(tmp_path/"bad", limits=limits)
    assert not (tmp_path/"bad").exists()


@pytest.mark.parametrize("writer,limits", [(v1, v2.Limits()), (v2, v1.Limits())])
def test_limit_types_do_not_cross_schemas(tmp_path, writer, limits):
    with pytest.raises(ValueError, match="typed limits required"):
        writer.write_output(tmp_path/"bad", result(), binding={}, provenance=PROVENANCE, limits=limits)
    assert not (tmp_path/"bad").exists()


@pytest.mark.parametrize("change,reason", [
    (lambda t:t.update(encoding="pickle"), "schema/encoding"),
    (lambda t:t.update(metadata_bytes=True), "decoded byte limit"),
    (lambda t:t.update(metadata_bytes=64*1024**2+1), "decoded byte limit"),
    (lambda t:t["tree"]["$joint_array"].update(dtype="|i1"), "dtype/shape/size/order"),
    (lambda t:t["tree"]["$joint_array"].update(shape=[1, 1]), "dtype/shape/size/order"),
    (lambda t:t["tree"]["$joint_array"].update(fortran_order=True), "dtype/shape/size/order"),
    (lambda t:t["tree"]["$joint_array"]["segments"].append(t["tree"]["$joint_array"]["segments"][0]),
     "missing/reused segment reference"),
])
def test_resigned_bad_metadata_descriptor_fails_cold(tmp_path, change, reason):
    root = tmp_path/"bad-descriptor"
    manifest = rewrite_root(root, write(root), change)
    with pytest.raises(ValueError, match=reason):
        read(root, manifest)


@pytest.mark.parametrize("raw,reason", [(b'{"x":1,"x":2}', "duplicate JSON key"),
    (b'{"x":NaN}', "nonfinite JSON constant"), (b'[]', "JSON object required"),
    (b'{"x":1}', "canonical metadata JSON required"), (b'\xff', "utf-8")])
def test_metadata_json_is_strict_not_pickle_or_permissive_json(raw, reason):
    tag = {"$joint_array":dict(dtype="|u1", shape=[len(raw)], raw_bytes=len(raw), fortran_order=False)}
    reader = NS(limits=v2.Limits(), array=lambda _:np.frombuffer(raw, dtype="uint8"))
    with pytest.raises((ValueError, UnicodeDecodeError), match=reason):
        v2._decode_tree(reader, dict(schema=v2.SCHEMA+".metadata", encoding=v2.ENCODING,
                                   metadata_bytes=len(raw), tree=tag))


def test_metadata_overflow_retains_failure_owner_requirement(tmp_path):
    root, value = tmp_path/"overflow", result()
    with pytest.raises(ValueError, match="metadata byte overflow"):
        write(root, value, limits=v2.Limits(max_metadata_bytes=1))
    failure = store.json_object((root/v1.FAILURE).read_bytes())
    assert failure["financial_qualification"] == "UNCERTIFIED"
    assert failure["custody_status"] == "PARTIAL_CAPTURE_OWNER_REQUIRED"
    assert (root/v1.FAILURE_INTENT).exists() and not (root/v1.COMMIT).exists()


def test_exception_getter_error_and_original_owner_fields_remain_uncertified(tmp_path):
    def broken(_):
        raise RuntimeError("full getter error")
    cls = type("FinancialReplayOutputCore", (), dict(__module__="_quantbt_native",
        nav=property(lambda _:20000.), bad=property(broken)))
    value = result()
    value.native = cls()
    error = RuntimeError("full supplied exception")
    error.owner_id = 17
    root = tmp_path/"error"
    manifest = write(root, value, exception=error)
    cold = read(root, manifest)
    assert not manifest["complete_output"] and not manifest["capture_complete"]
    assert cold.result.native.bad == {"$capture_error":0}
    assert cold.result.capture_errors[0]["exception"]["message"] == "full getter error"
    assert cold.result.exception["attributes"] == dict(owner_id=17)
    assert cold.result.exception["message"] == "full supplied exception"


def test_create_only_and_missing_commit_or_orphan_fail_closed(tmp_path):
    root = tmp_path/"packet"
    manifest = write(root)
    with pytest.raises(FileExistsError):
        write(root)
    store.write_file(root, "orphan.json", b"{}")
    with pytest.raises(ValueError, match="orphan archive member"):
        read(root, manifest)


def test_v2_does_not_relax_global_binding_header_budget(tmp_path):
    root = tmp_path/"global"
    with pytest.raises(ValueError, match="global header/manifest/intent overflow"):
        v2.write_output(root, result(), binding=dict(padding="x"*(v1.HEADER_CAP//2)), provenance=PROVENANCE)
    assert not (root/v1.COMMIT).exists() and (root/v1.FAILURE).exists()


@pytest.mark.parametrize("lane,case", [("01", "BUDGET_V1"), ("01", "BUDGET_V2"),
                                     ("01", "BASE_WEEK"), ("03", "BLEND_WEEK")])
def test_saved_actual_v1_packet_repacked_without_account_rerun(tmp_path, lane, case):
    root = Path(__file__).resolve().parents[2]
    original = root/".maturin/q121-16-6/attempt-001"/f"joint-pilot-runtime-{lane}"/"cases"/case
    captured = json.loads((original/"capture.json").read_bytes())
    old = v1.read_output(original/"packet", manifest_sha256=captured["manifest_sha256"])
    assert old.manifest["provenance"]["kind"] == "actual_native" and old.manifest["complete_output"]
    # Cold reconstructed namespaces are not newly observed native owners.
    manifest = v2.write_output(tmp_path/"v2", old.result, binding=old.manifest["binding"],
        provenance=dict(kind="synthetic_test", fixture="SAVED_ACTUAL_V1_REPACK",
                        source_manifest_sha256=captured["manifest_sha256"]))
    current = read(tmp_path/"v2", manifest)
    assert_same(old.result, current.result)
    assert current.manifest["financial_qualification"] == "NOT_PERFORMED"
    assert current.manifest["provenance"]["source_manifest_sha256"] == old.manifest_sha256


@pytest.mark.parametrize("codec,count,allowed", [(v1, 256, True), (v1, 257, False),
                                               (v2, 511, True), (v2, 512, False)])
def test_empty_logical_arrays_cannot_commit_an_unreadable_count(tmp_path, codec, count, allowed):
    value = NS(native=NS(values=[np.empty(0, dtype="uint8")]*count), metadata={}, observation_history=None)
    root = tmp_path/"cardinality"
    limits = codec.Limits(max_segments=2 if codec is v2 else 1)
    if not allowed:
        with pytest.raises(ValueError, match="array logical count budget"):
            codec.write_output(root, value, binding={}, provenance=PROVENANCE, limits=limits)
        assert not (root/v1.COMMIT).exists() and (root/v1.FAILURE_INTENT).exists()
        return
    manifest = codec.write_output(root, value, binding={}, provenance=PROVENANCE, limits=limits)
    packet = codec.read_output(root, manifest_sha256=manifest["manifest_sha256"])
    assert len(packet.result.native.values) == count
    assert manifest["array_count"] == count+(codec is v2)
    assert len(manifest["segments"]) == (2 if codec is v2 else 1)
    assert all(a.dtype.str == "|u1" and a.shape == (0,) and not a.flags.writeable
               for a in packet.result.native.values)


@pytest.mark.parametrize("codec,count", [(v1, 257), (v2, 512)])
def test_existing_reader_budget_is_not_narrowed_to_emitted_segments(tmp_path, codec, count):
    value = NS(native=NS(values=[np.empty(0, dtype="uint8")]*count), metadata={}, observation_history=None)
    root = tmp_path/"valid-default-count"
    manifest = codec.write_output(root, value, binding={}, provenance=PROVENANCE)
    assert manifest["array_count"] > v1.ARRAY_CAP*len(manifest["segments"])
    assert manifest["array_count"] < v1.ARRAY_CAP*manifest["limits"]["max_segments"]
    packet = codec.read_output(root, manifest_sha256=manifest["manifest_sha256"])
    assert len(packet.result.native.values) == count


def test_array_count_has_an_early_absolute_guard_even_for_empty_data(tmp_path):
    value = NS(native=NS(values=[np.empty(0, dtype="uint8")]*257), metadata={}, observation_history=None)
    root = tmp_path/"absolute-count"
    with pytest.raises(ValueError, match="array logical count budget"):
        v1.write_output(root, value, binding={}, provenance=PROVENANCE, limits=v1.Limits(max_segments=1))
    assert not (root/v1.COMMIT).exists() and (root/v1.FAILURE).exists()
