"""Authored cold V2 packets only; no retained financial inputs or execution."""
import ast
import errno
from pathlib import Path
import struct
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_packed_archive as packed
from tools.q121_runtime import carry167_transcode as cold
from tools.q121_runtime import joint166_archive as v1
from tools.q121_runtime import joint166_archive_v2 as v2
from .test_joint166_archive import PROVENANCE, assert_same, replace_file, result

CAP = 2 * 1024**2
BINDING = dict(case="AUTHORED_COLD_TRANSCODE")


@pytest.fixture(autouse=True)
def bounded_fixture(tmp_path):
    yield
    assert sum(p.stat().st_size for p in tmp_path.rglob("*") if p.is_file()) <= CAP


def source_packet(tmp_path, value=None, **kwargs):
    root = tmp_path / "source"
    manifest = v2.write_output(root, result() if value is None else value,
        binding=BINDING, provenance=PROVENANCE,
        limits=v2.Limits(max_raw_bytes=CAP, max_encoded_bytes=CAP, chunk_bytes=4096), **kwargs)
    return root, manifest


def convert(source, target, manifest):
    return cold.transcode(source, target, manifest_sha256=manifest["manifest_sha256"],
        binding=BINDING, limits=packed.Limits(max_raw_bytes=CAP, max_encoded_bytes=CAP, chunk_bytes=4096))


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_whole_capture_provenance_float_bits_and_array_layouts(tmp_path):
    value, calls = result(), []
    bits = np.array([0x7ff8000000000042, 0x8000000000000000, 0, 0x7ff0000000000000], dtype=">u8")
    value.native.layouts = dict(bits=bits.view(">f8"),
        fortran=np.asfortranarray(np.arange(12, dtype=">f4").reshape(3, 4)),
        strided=np.arange(48, dtype=">i8").reshape(6, 8)[::2, ::-2],
        scalar=np.array(-0.0), empty=np.empty((0, 3), dtype="<i2"), boolean=np.array([True, False]))
    value.native.bar_controller["audit"][1]["average_entry"] = struct.unpack("<d", bytes.fromhex("420000000000f87f"))[0]
    summary = dict(future=[True, 1, -0.0, None], values=np.array([2**64-1], dtype="<u8"))
    def risk_summary():
        calls.append("risk_summary")
        return summary
    value.native.risk_summary = risk_summary
    source, manifest = source_packet(tmp_path, value)
    before, target = snapshot(source), tmp_path / "packed"
    value.native.risk_summary = summary
    value.exception, value.capture_errors = None, []
    original = v2.read_output(source, manifest_sha256=manifest["manifest_sha256"]).result
    assert_same(value, original)
    value.native.balance_counts[:] = 0
    receipt = convert(source, target, manifest)
    restored = packed.read_output(target, manifest_sha256=receipt["packed_manifest_sha256"])
    assert_same(original, restored.result)
    assert type(restored.result.native) is NS and calls == ["risk_summary"]
    assert restored.manifest["native_class"] == "types.SimpleNamespace"
    assert restored.manifest["provenance"] == dict(kind="retained_packet", source_root=str(source),
        source_schema=v2.SCHEMA, source_manifest_sha256=manifest["manifest_sha256"],
        source_native_class=manifest["native_class"])
    assert restored.result.native.layouts["fortran"].flags.f_contiguous
    assert receipt["before"] == receipt["after"] == cold.tree_identity(original)
    assert receipt["status"] == "PASS_FULL_CAPTURE_TREE_EQUAL" and receipt["original_provenance"] == PROVENANCE
    assert receipt["new_native_accounts"] == receipt["new_optimizer_proposals"] == 0
    assert receipt["financial_qualification"] == "NOT_PERFORMED_BY_TRANSCODE"
    assert set(receipt["phases"]) == {"source_read_seconds", "packed_write_seconds", "packed_read_seconds", "comparison_seconds"}
    assert all(type(t) is float and t >= 0 for t in receipt["phases"].values())
    assert receipt["source_storage"] == cold.footprint(source) and receipt["packed_storage"] == cold.footprint(target)
    assert store.json_object((tmp_path / "packed-comparison.json").read_bytes()) == receipt
    assert snapshot(source) == before
    for reader in (v1, v2):
        with pytest.raises(ValueError, match="^joint archive: manifest schema/state$"):
            reader.read_output(target, manifest_sha256=receipt["packed_manifest_sha256"])


@pytest.mark.parametrize("fault,reason", [
    ("class", "joint archive: complete retained V2 source metadata required"),
    ("schema", "joint archive: complete retained V2 source metadata required"),
    ("hash", "joint archive: retained source manifest hash"),
    ("pin", "joint archive: retained source manifest pin"),
    ("root", "joint archive: retained source manifest hash"),
    ("relative", "joint archive: canonical retained source root required"),
    ("missing", "unsafe or missing directory"),
    ("fields", "joint archive: retained provenance schema"),
    ("owner", "joint archive: retained owner must be a cold namespace, not a new native owner")])
def test_retained_provenance_rejected_before_any_target_write(tmp_path, fault, reason):
    source, manifest = source_packet(tmp_path)
    value = v2.read_output(source, manifest_sha256=manifest["manifest_sha256"]).result
    provenance = dict(kind="retained_packet", source_root=str(source), source_schema=v2.SCHEMA,
        source_manifest_sha256=manifest["manifest_sha256"], source_native_class=manifest["native_class"])
    if fault == "class": provenance["source_native_class"] = "builtins.dict"
    elif fault == "schema": provenance["source_schema"] = v1.SCHEMA
    elif fault == "hash": provenance["source_manifest_sha256"] = "0" * 64
    elif fault == "pin": provenance["source_manifest_sha256"] = "not-a-pin"
    elif fault == "relative": provenance["source_root"] = "source"
    elif fault == "missing": provenance["source_root"] = str(tmp_path / "absent")
    elif fault == "fields": provenance["extra"] = True
    elif fault == "owner": value.native = {}
    else:
        other = result()
        other.metadata["different_source"] = True
        provenance["source_root"] = str(source_packet(tmp_path / "other", other)[0])
    before, target = snapshot(tmp_path), tmp_path / "uncreated" / "packed"
    with pytest.raises(ValueError, match="^" + reason + "$"):
        packed.write_output(target, value, binding=BINDING, provenance=provenance)
    assert not target.parent.exists() and snapshot(tmp_path) == before


@pytest.mark.parametrize("fault,reason", [("blob", "encoded payload hash/length mismatch"),
    ("segment", "joint archive: segment manifest hash/length"),
    ("manifest", "joint archive: retained source manifest hash")])
def test_derived_read_revalidates_original_source_custody(tmp_path, fault, reason):
    source, manifest = source_packet(tmp_path)
    target = tmp_path / "packed"
    receipt = convert(source, target, manifest)
    path = source / (v1.MANIFEST if fault == "manifest" else v1._name(0))
    if fault == "blob":
        record = store.json_object(path.read_bytes())
        path = source / "blobs" / (record["payloads"]["arrays"]["encoded_sha256"] + ".blob")
    raw = path.read_bytes()
    replace_file(path, raw[:-1] + bytes([raw[-1] ^ 1]))
    source_reason = "joint archive: manifest hash mismatch" if fault == "manifest" else reason
    with pytest.raises(ValueError, match="^" + source_reason + "$"):
        v2.read_output(source, manifest_sha256=manifest["manifest_sha256"])
    with pytest.raises(ValueError, match="^" + reason + "$"):
        packed.read_output(target, manifest_sha256=receipt["packed_manifest_sha256"])


@pytest.mark.parametrize("fault", ["exception", "no-native", "getter"])
def test_incomplete_source_is_rejected_without_publication(tmp_path, fault):
    value = result()
    def broken(): raise RuntimeError("authored getter failure")
    if fault == "no-native": value.native = None
    if fault == "getter": value.native.risk_summary = broken
    source, manifest = source_packet(tmp_path, value,
        exception=RuntimeError("authored source failure") if fault == "exception" else None)
    before = snapshot(tmp_path)
    with pytest.raises(ValueError, match="^joint archive: only complete retained packets admitted$"):
        convert(source, tmp_path / "packed", manifest)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("codec", [v1, packed])
def test_cross_dialect_source_is_not_reinterpreted(tmp_path, codec):
    source, target = tmp_path / "source", tmp_path / "packed"
    manifest = codec.write_output(source, result(), binding=BINDING, provenance=PROVENANCE)
    before = snapshot(tmp_path)
    with pytest.raises(ValueError, match="^joint archive: manifest schema/state$"):
        convert(source, target, manifest)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("relation", ["same", "child", "parent"])
def test_source_and_target_must_be_distinct_and_nonnested(tmp_path, relation):
    source, manifest = source_packet(tmp_path)
    target = {"same": source, "child": source / "packed", "parent": tmp_path}[relation]
    before = snapshot(tmp_path)
    with pytest.raises(ValueError, match="^joint archive: distinct nonnested cold source and target required$"):
        convert(source, target, manifest)
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("fault,reason", [("writable", "immutable primitive cold array required"),
    ("owning", "sealed byte-backed cold array required"), ("buffer", "sealed byte-backed cold array required"),
    ("base", "mutable cold array base")])
def test_tree_identity_rejects_mutable_or_unsealed_array_ownership(fault, reason):
    owner = np.arange(4, dtype="<i8") if fault in {"writable", "owning"} else np.frombuffer(bytearray(32), dtype="<i8")
    value = owner.view() if fault == "base" else owner
    if fault != "writable": value.setflags(write=False)
    with pytest.raises(ValueError, match="^joint archive: " + reason + "$"):
        cold.tree_identity(NS(array=value))


def test_mismatch_sidecar_and_packet_are_published_before_equality_failure(tmp_path, monkeypatch):
    source, manifest = source_packet(tmp_path)
    target, read = tmp_path / "packed", packed.read_output
    def mismatch(*args, **kwargs):
        packet = read(*args, **kwargs)
        packet.result.metadata["injected_mismatch"] = True
        return packet
    monkeypatch.setattr(packed, "read_output", mismatch)
    with pytest.raises(ValueError, match="^joint archive: retained transcode field/bit/ownership mismatch$"):
        convert(source, target, manifest)
    receipt = store.json_object((tmp_path / "packed-comparison.json").read_bytes())
    assert receipt["status"] == "FAIL_RETAINED_TREE_MISMATCH" and receipt["before"] != receipt["after"]
    assert (target / v1.COMMIT).is_file()
    assert_same(v2.read_output(source, manifest_sha256=manifest["manifest_sha256"]).result,
        read(target, manifest_sha256=receipt["packed_manifest_sha256"]).result)


def test_existing_target_and_sidecar_cannot_be_overwritten(tmp_path):
    source, manifest = source_packet(tmp_path)
    target = tmp_path / "packed"
    convert(source, target, manifest)
    before = snapshot(tmp_path)
    with pytest.raises(FileExistsError) as caught:
        convert(source, target, manifest)
    assert caught.value.errno == errno.EEXIST and snapshot(tmp_path) == before


@pytest.mark.parametrize("module", [cold, packed])
def test_source_guard_has_no_engine_native_optimizer_or_process_dependency(module):
    allowed = {"dataclasses", "hashlib", "io", "math", "re", "json", "pathlib", "struct", "time", "types",
        "numpy", "campaign164_store", "joint166_archive", "joint166_archive_v2", "carry167_packed_archive"}
    for node in ast.walk(ast.parse(Path(module.__file__).read_text())):
        if isinstance(node, ast.Import):
            assert {alias.name for alias in node.names} <= allowed
        elif isinstance(node, ast.ImportFrom):
            assert ({node.module} if node.module else {alias.name for alias in node.names}) <= allowed
        elif isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            assert name not in {"__import__", "import_module", "exec", "eval", "system", "popen", "Popen",
                "run", "spawn", "from_financial_request", "optimize", "simulate", "backtest"}
