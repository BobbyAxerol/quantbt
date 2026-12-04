"""V2 metadata-wrapper integrity, using only authored or already cold data."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import joint166_archive as v1
from tools.q121_runtime import joint166_archive_v2 as v2
from .test_joint166_archive import PROVENANCE, assert_same, result
from .test_joint166_archive_v2 import read, rewrite_root, write


def metadata_descriptor(root, manifest):
    record = store.json_object((root/v1._name(manifest["root_segment"])).read_bytes())
    return store.json_object(store.get_blob(root/"blobs", record["payloads"]["header"], "header"))


def multichunk(root):
    value = result()
    value.metadata["full_notes"] = "observed-\u03a9-"*4000
    manifest = write(root, value, limits=v2.Limits(chunk_bytes=4096))
    assert len(metadata_descriptor(root, manifest)["tree"]["$joint_array"]["segments"]) > 2
    return value, manifest


def test_metadata_spans_many_chunks_without_losing_fields(tmp_path):
    value, manifest = multichunk(tmp_path/"positive")
    cold = read(tmp_path/"positive", manifest)
    assert_same(value.native, cold.result.native)
    assert_same(value.metadata, cold.result.metadata)
    assert_same(value.observation_history, cold.result.observation_history)


@pytest.mark.parametrize("fault,reason", [("remove", "array bytes/shape/hash mismatch"),
    ("reorder", "array segment continuity"), ("reuse", "missing/reused segment reference"),
    ("corrupt", "encoded payload hash/length mismatch")])
def test_later_metadata_chunk_failures_are_not_partial_success(tmp_path, fault, reason):
    root = tmp_path/"bad-chunk"
    _, manifest = multichunk(root)
    if fault == "corrupt":
        index = metadata_descriptor(root, manifest)["tree"]["$joint_array"]["segments"][-1]
        segment = store.json_object((root/v1._name(index)).read_bytes())
        path = root/"blobs"/(segment["payloads"]["arrays"]["encoded_sha256"]+".blob")
        raw = path.read_bytes()
        path.chmod(0o644)
        path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    else:
        def change(tree):
            indexes = tree["tree"]["$joint_array"]["segments"]
            if fault == "remove":
                indexes.pop()
            elif fault == "reorder":
                indexes[-1], indexes[-2] = indexes[-2], indexes[-1]
            else:
                indexes[-1] = indexes[0]
        manifest = rewrite_root(root, manifest, change)
    with pytest.raises(ValueError, match=reason):
        read(root, manifest)


@pytest.mark.parametrize("fault,reason", [("array-id", "unknown/reused array reference"),
                                        ("self-segment", "missing/reused segment reference")])
def test_metadata_cannot_alias_ordinary_identity_or_its_root_segment(tmp_path, fault, reason):
    root = tmp_path/"alias"
    manifest = write(root)
    def change(tree):
        descriptor = tree["tree"]["$joint_array"]
        if fault == "array-id":
            descriptor["array_id"] = 0
        else:
            descriptor["segments"][0] = manifest["root_segment"]
    manifest = rewrite_root(root, manifest, change)
    with pytest.raises(ValueError, match=reason):
        read(root, manifest)


def test_removed_original_array_descriptor_does_not_hide_orphan_data(tmp_path, monkeypatch):
    original = v2._encode_tree
    def remove(writer, raw):
        tree = store.json_object(raw)
        tree["native"]["$object"].pop("balance_counts")
        return original(writer, store.json_bytes(tree))
    monkeypatch.setattr(v2, "_encode_tree", remove)
    root = tmp_path/"orphan-array"
    manifest = write(root)
    with pytest.raises(ValueError, match="orphan segment/aggregate mismatch"):
        read(root, manifest)


def test_missing_v2_commit_is_not_successful_custody(tmp_path):
    root = tmp_path/"no-commit"
    manifest = write(root)
    (root/v1.COMMIT).unlink()
    with pytest.raises(ValueError, match="unsafe or missing payload: COMMIT"):
        read(root, manifest)


def test_post_publication_failure_marker_dominates_v2_commit(tmp_path, monkeypatch):
    publish = v1._publish
    def stop(root, name, raw):
        publish(root, name, raw)
        if name == v1.COMMIT:
            raise OSError("authored V2 post-COMMIT failure")
    monkeypatch.setattr(v1, "_publish", stop)
    root = tmp_path/"post-commit"
    with pytest.raises(OSError, match="authored V2 post-COMMIT failure"):
        write(root)
    assert (root/v1.COMMIT).exists() and (root/v1.FAILURE_INTENT).exists()
    failure = store.json_object((root/v1.FAILURE).read_bytes())
    assert failure["schema"] == v2.SCHEMA+".failure_intent"
    with pytest.raises(ValueError, match="writer failure prevents qualification"):
        v2.read_output(root, manifest_sha256=store.digest((root/v1.MANIFEST).read_bytes()))


def test_interrupted_metadata_capture_preserves_completed_chunks_and_failure(tmp_path, monkeypatch):
    encode = v2._encode_tree
    def interrupted(writer, raw):
        segment, calls = writer.segment, []
        def fail_second(header, arrays=None):
            calls.append(header)
            if len(calls) == 2:
                raise OSError("authored metadata second-chunk failure")
            return segment(header, arrays)
        writer.segment = fail_second
        return encode(writer, raw)
    monkeypatch.setattr(v2, "_encode_tree", interrupted)
    root = tmp_path/"interrupted"
    with pytest.raises(OSError, match="authored metadata second-chunk failure"):
        multichunk(root)
    failure = store.json_object((root/v1.FAILURE).read_bytes())
    assert failure["published_segments"] and failure["active_array"]["segments"]
    assert failure["custody_status"] == "PARTIAL_CAPTURE_OWNER_REQUIRED"
    assert failure["financial_qualification"] == "UNCERTIFIED"
    assert (root/v1.FAILURE_INTENT).exists() and not (root/v1.COMMIT).exists()


@pytest.mark.parametrize("value", [None, NS(native=NS(nav=20000.), metadata={}, observation_history=None)])
def test_v2_actual_provenance_requires_real_root_even_on_error(tmp_path, value):
    root = tmp_path/"wrong-owner"
    with pytest.raises(ValueError, match="exact actual native root required"):
        v2.write_output(root, value, binding={}, provenance=dict(kind="actual_native"),
                        exception=RuntimeError("owner missing"))
    failure = store.json_object((root/v1.FAILURE).read_bytes())
    assert failure["supplied_exception"]["message"] == "owner missing"
    assert not (root/v1.COMMIT).exists()


def test_nested_getter_error_arrays_and_causal_path_survive_v2_metadata(tmp_path):
    def nested_bad(_):
        raise RuntimeError("nested detail")
    detail = type("ErrorDetailCore", (), dict(__module__="_quantbt_native", bad=property(nested_bad)))()
    def bad(_):
        error = ValueError("primary detail")
        error.detail = detail
        error.codes = np.array([2**64-1], dtype="<u8")
        raise error
    cls = type("FinancialReplayOutputCore", (), dict(__module__="_quantbt_native", bad=property(bad)))
    value, root = result(), tmp_path/"nested"
    value.native = cls()
    manifest = write(root, value)
    cold = read(root, manifest)
    assert not manifest["complete_output"] and len(cold.result.capture_errors) == 2
    first, second = cold.result.capture_errors
    assert first["path"] == "native.bad"
    assert second["path"] == "capture_errors[].exception.attributes.detail.bad"
    assert first["exception"]["attributes"]["detail"].bad == {"$capture_error":1}
    assert_same(np.array([2**64-1], dtype="<u8"), first["exception"]["attributes"]["codes"])
