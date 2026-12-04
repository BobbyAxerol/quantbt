"""Cold blob admission and exact existing segment format; no finance/native."""
import gzip
import io

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import joint166_archive as archive


@pytest.mark.parametrize("use_admit", [False, True])
def test_each_payload_is_prepared_once_and_default_bytes_are_identical(tmp_path, monkeypatch, use_admit):
    calls, admitted = [], []
    prepare = store._prepare
    def counted(raw, encoding):
        calls.append((raw, encoding))
        return prepare(raw, encoding)
    monkeypatch.setattr(store, "_prepare", counted)
    payloads = {"a": (b"first literal", "gzip"), "b": (b"second literal", "gzip")}
    refs = store.BlobStore(tmp_path).put_many(payloads, admit=admitted.append if use_admit else None)
    assert calls == list(payloads.values())
    assert len(admitted) == int(use_admit)
    if use_admit: assert admitted[0] == refs
    for key, (raw, _) in payloads.items():
        encoded = gzip.compress(raw, mtime=0)
        assert (tmp_path / (store.digest(encoded) + ".blob")).read_bytes() == encoded
        assert store.get_blob(tmp_path, refs[key], "header") == raw


def test_admission_mutation_cannot_change_internal_references_or_payload(tmp_path):
    root = tmp_path / "not-created"
    def admit(refs):
        assert not root.exists()
        refs["a"]["raw_sha256"] = "0" * 64
        refs["a"]["encoded_bytes"] = 1
        refs.clear()
    refs = store.BlobStore(root).put_many({"a": (b"untouched", "gzip")}, admit=admit)
    assert refs["a"]["raw_sha256"] == store.digest(b"untouched")
    assert store.get_blob(root, refs["a"], "header") == b"untouched"


@pytest.mark.parametrize("existing", [False, True])
def test_rejected_admission_preserves_original_error_and_publishes_nothing(tmp_path, existing):
    root, failure = tmp_path / "store", ArithmeticError("literal writer admission")
    if existing: store.BlobStore(root).put(b"protected old blob")
    before = {p.name: p.read_bytes() for p in root.iterdir()} if existing else None
    def reject(refs): raise failure
    with pytest.raises(ArithmeticError) as caught:
        store.BlobStore(root).put_many({"a": (b"not published", "gzip")}, admit=reject)
    assert caught.value is failure
    if existing: assert before == {p.name: p.read_bytes() for p in root.iterdir()}
    else: assert not root.exists()


@pytest.mark.parametrize("admit", [False, 1, "not callable", object()])
def test_invalid_admission_is_rejected_before_preparation(tmp_path, monkeypatch, admit):
    def forbidden(*args): pytest.fail("invalid admission reached compression")
    monkeypatch.setattr(store, "_prepare", forbidden)
    with pytest.raises(ValueError, match="callable blob admission required"):
        store.BlobStore(tmp_path / "new").put_many({"a": (b"raw", "gzip")}, admit=admit)
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize("kind", ["packet", "store"])
def test_admission_does_not_relax_encoded_or_store_budget(tmp_path, monkeypatch, kind):
    calls, root = [], tmp_path / "store"
    if kind == "packet": monkeypatch.setattr(store, "MAX_ENCODED", 30)
    blobs = store.BlobStore(root, max_store_bytes=30 if kind == "packet" else 1)
    with pytest.raises(ValueError, match="encoded budget|size budget|store byte budget"):
        blobs.put_many({"a": (bytes(range(64)), "gzip")}, admit=calls.append)
    assert len(calls) == int(kind == "store")
    assert not list(root.glob("*.blob"))


@pytest.mark.parametrize("array", [None, np.arange(16, dtype=">i8")])
def test_segment_compresses_once_and_keeps_exact_prior_wire_format(tmp_path, monkeypatch, array):
    header = {"schema": "literal", "offset": 0}
    header_raw = store.json_bytes(header)
    payloads = {"header": (header_raw, "gzip")}
    specs = {}
    if array is not None:
        specs = {"native__chunk": dict(dtype=array.dtype.str, shape=list(array.shape), fortran_order=False)}
        with io.BytesIO() as stream:
            np.savez_compressed(stream, native__chunk=array)
            payloads["arrays"] = (stream.getvalue(), "gzip+npz")
    expected_refs = {key: store._prepare(*value)[0] for key, value in payloads.items()}
    expected = store.json_bytes(dict(schema=archive.SCHEMA + ".segment", index=0,
        arrays=specs, payloads=expected_refs, previous_sha256=None))
    calls, prepare = [], store._prepare
    def counted(*args):
        calls.append(args)
        return prepare(*args)
    monkeypatch.setattr(store, "_prepare", counted)
    writer = archive._Writer(tmp_path / "archive", archive.Limits())
    assert writer.segment(header, array) == 0
    assert len(calls) == len(payloads)
    assert (writer.root / archive._name(0)).read_bytes() == expected
    assert writer.refs == [dict(sha256=store.digest(expected), bytes=len(expected))]
    for key, ref in expected_refs.items():
        assert store.get_blob(writer.root / "blobs", ref, key) == payloads[key][0]


def test_segment_extra_admission_still_precedes_blob_publication(tmp_path):
    writer = archive._Writer(tmp_path / "archive", archive.Limits(max_encoded_bytes=1))
    with pytest.raises(ValueError, match="aggregate encoded byte overflow"):
        writer.segment({"literal": "preserved"})
    assert not writer.root.exists() and not writer.refs
    assert writer.raw_bytes == writer.encoded_bytes == 0
