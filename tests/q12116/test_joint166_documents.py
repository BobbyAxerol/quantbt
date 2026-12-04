"""Derived report custody controls only; never account or native execution."""
import json

import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import joint166_documents as codec


def write(root, value=None, binding=None):
    return codec.write_document(root, dict(rows=[dict(value=-0.0, missing=None, reason="\u03a9")])
                                if value is None else value, binding=dict(case="AUTHORED") if binding is None else binding)


def read(root, manifest, binding=None):
    return codec.read_document(root, manifest_sha256=manifest["manifest_sha256"],
                               binding=dict(case="AUTHORED") if binding is None else binding)


def test_full_multichunk_document_preserves_all_rows_and_nullable_values(tmp_path):
    root = tmp_path/"document"
    value = dict(rows=[dict(index=i, value=-0.0, reason="kept-\u03a9", missing=None) for i in range(15000)])
    manifest = write(root, value)
    assert manifest["raw_bytes"] > codec.CHUNK
    assert store.json_bytes(read(root, manifest)) == store.json_bytes(value)
    stored = store.json_object((root/codec.MANIFEST).read_bytes())
    assert len(stored["chunks"]) > 1 and stored["custody"] == "NOT_FINANCIAL_QUALIFICATION"


def test_document_is_create_only(tmp_path):
    root = tmp_path/"document"
    manifest = write(root)
    with pytest.raises(FileExistsError):
        write(root)
    assert read(root, manifest)["rows"][0]["missing"] is None


@pytest.mark.parametrize("binding", [dict(case="OTHER"), dict(case=True)])
def test_wrong_binding_is_not_accepted(tmp_path, binding):
    root = tmp_path/"binding"
    manifest = write(root)
    with pytest.raises(ValueError, match="binding mismatch"):
        read(root, manifest, binding=binding)


def test_bool_and_integer_bindings_are_distinct(tmp_path):
    root = tmp_path/"strict"
    manifest = write(root, binding=dict(value=1))
    with pytest.raises(ValueError, match="binding mismatch"):
        read(root, manifest, binding=dict(value=True))


@pytest.mark.parametrize("fault", ["COMMIT", "manifest", "chunk", "blob", "orphan", "orphan-blob"])
def test_missing_tampered_and_orphan_members_fail_closed(tmp_path, fault):
    root = tmp_path/"bad"
    manifest = write(root)
    if fault == "COMMIT":
        (root/codec.COMMIT).unlink()
    elif fault in {"manifest", "chunk"}:
        path = root/(codec.MANIFEST if fault == "manifest" else codec._name(0))
        path.chmod(0o644)
        path.write_bytes(path.read_bytes()+b" ")
    elif fault == "blob":
        path = next((root/"blobs").glob("*.blob"))
        path.chmod(0o644)
        path.write_bytes(path.read_bytes()+b" ")
    elif fault == "orphan":
        store.write_file(root, "orphan.json", b"{}")
    else:
        store.BlobStore(root/"blobs").put(b"unreferenced")
    with pytest.raises(ValueError):
        read(root, manifest)


def test_failure_marker_dominates_commit(tmp_path):
    root = tmp_path/"failure"
    manifest = write(root)
    store.write_file(root, codec.FAILURE, b"{}")
    with pytest.raises(ValueError, match="failure prevents complete readback"):
        read(root, manifest)


def test_invalid_json_values_retain_failure_and_no_commit(tmp_path):
    root = tmp_path/"nan"
    with pytest.raises(ValueError):
        write(root, dict(value=float("nan")))
    assert (root/codec.INTENT).exists() and (root/codec.FAILURE).exists()
    assert not (root/codec.COMMIT).exists()


@pytest.mark.parametrize("fault", ["binding", "payload"])
def test_oversize_declarations_are_not_truncated(tmp_path, monkeypatch, fault):
    root = tmp_path/"oversize"
    if fault == "binding":
        with pytest.raises(ValueError, match="intent header cap"):
            write(root, binding=dict(large="x"*codec.HEADER))
    else:
        monkeypatch.setattr(codec, "CAP", 4096)
        with pytest.raises(ValueError, match="document decoded cap"):
            write(root, dict(large="x"*4096))
    assert (root/codec.FAILURE).exists() and not (root/codec.COMMIT).exists()


def test_unsafe_parent_symlink_is_not_followed(tmp_path):
    actual = tmp_path/"actual"
    actual.mkdir()
    link = tmp_path/"link"
    link.symlink_to(actual, target_is_directory=True)
    with pytest.raises(ValueError, match="unsafe or missing directory"):
        write(link/"document")
    assert not (actual/"document").exists()
