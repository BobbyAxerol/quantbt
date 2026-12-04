"""Pure bounded-IO and immutable content-addressing controls."""
import gzip
import os

import pytest

from tools.q121_runtime import campaign164_store as store


def ref_for(encoded, raw=b"{}", raw_bytes=None):
    return dict(encoding="gzip", encoded_bytes=len(encoded), encoded_sha256=store.digest(encoded),
                raw_bytes=len(raw) if raw_bytes is None else raw_bytes, raw_sha256=store.digest(raw))


def test_deterministic_gzip_and_exact_existing_blob_reuse(tmp_path):
    raw = b'{"request":"unchanged bytes"}\n'
    first = store.put_blob(tmp_path, raw, "entry")
    path = tmp_path / (first["encoded_sha256"] + ".blob")
    before = path.stat()
    assert path.read_bytes() == gzip.compress(raw, mtime=0)
    assert path.read_bytes()[4:8] == b"\0\0\0\0"
    assert store.put_blob(tmp_path, raw, "entry") == first
    assert path.stat().st_ino == before.st_ino and path.stat().st_mtime_ns == before.st_mtime_ns
    assert store.get_blob(tmp_path, first, "entry") == raw


def test_digest_match_alone_cannot_reuse_different_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "digest", lambda raw: "a" * 64)
    store.put_blob(tmp_path, b"first", "header")
    with pytest.raises(ValueError, match="collision"):
        store.put_blob(tmp_path, b"other", "header")
    assert gzip.decompress((tmp_path / ("a" * 64 + ".blob")).read_bytes()) == b"first"


@pytest.mark.parametrize("kind", ["corrupt", "truncated", "trailing", "multimember", "oversized", "raw_hash"])
def test_gzip_rejection_is_bounded_and_checks_complete_stream(tmp_path, kind):
    raw = b"{}"
    encoded = gzip.compress(raw, mtime=0)
    if kind == "corrupt": encoded = encoded[:-8] + b"\0" * 8
    elif kind == "truncated": encoded = encoded[:-1]
    elif kind == "trailing": encoded += b"unexpected"
    elif kind == "multimember": encoded += gzip.compress(b"second", mtime=0)
    elif kind == "oversized": encoded = gzip.compress(b"x" * 65536, mtime=0)
    ref = ref_for(encoded, raw)
    if kind == "raw_hash": ref["raw_sha256"] = "0" * 64
    store.write_file(tmp_path, ref["encoded_sha256"] + ".blob", encoded)
    with pytest.raises(ValueError): store.get_blob(tmp_path, ref, "header")


def test_encoded_hash_checked_before_decompression(tmp_path):
    ref = store.put_blob(tmp_path, b"{}", "policy")
    target = tmp_path / (ref["encoded_sha256"] + ".blob")
    target.chmod(0o600)
    target.write_bytes(b"x" * ref["encoded_bytes"])
    with pytest.raises(ValueError, match="hash/length"): store.get_blob(tmp_path, ref, "policy")


@pytest.mark.parametrize("kind", ["root", "parent", "blob"])
def test_symlinks_never_followed_on_reads_or_reuse(tmp_path, kind):
    real = tmp_path / "real"
    ref = store.put_blob(real, b"{}", "header")
    root = real
    if kind == "root":
        root = tmp_path / "alias"
        root.symlink_to(real, target_is_directory=True)
    elif kind == "parent":
        parent = tmp_path / "parent"
        parent.symlink_to(tmp_path, target_is_directory=True)
        root = parent / "real"
    else:
        root = tmp_path / "other"
        root.mkdir()
        name = ref["encoded_sha256"] + ".blob"
        (root / name).symlink_to(real / name)
    with pytest.raises(ValueError): store.get_blob(root, ref, "header")
    with pytest.raises(ValueError): store.put_blob(root, b"{}", "header")


def test_traversal_and_non_regular_files_rejected(tmp_path):
    with pytest.raises(ValueError, match="unsafe path"):
        store.write_file(str(tmp_path) + "/../escape", "member", b"x")
    with pytest.raises(ValueError, match="unsafe member"):
        store.read_file(tmp_path, "../member", 10)
    os.mkfifo(tmp_path / "fifo")
    with pytest.raises(ValueError, match="regular-file"):
        store.read_file(tmp_path, "fifo", 10)


def test_interrupted_write_is_retained_incomplete_and_cannot_retry(tmp_path, monkeypatch):
    output, blobs = tmp_path / "run", tmp_path / "blobs"
    payloads = {role: b"{}" for role in store.ROLES}
    def interrupted(*args):
        raise OSError("injected interruption")
    monkeypatch.setattr(store.BlobStore, "put_many", interrupted)
    with pytest.raises(OSError, match="interruption"): store.seal(output, blobs, payloads, {})
    intent = (output / store.INTENT).read_bytes()
    assert not (output / store.MANIFEST).exists()
    with pytest.raises(ValueError): store.read_bundle(output)
    with pytest.raises(FileExistsError): store.seal(output, blobs, payloads, {})
    assert (output / store.INTENT).read_bytes() == intent


def test_request_custody_is_bounded_and_shareable_before_native(tmp_path):
    request = b'{"canonical":"untouched"}'
    size = len(gzip.compress(request, mtime=0))
    blobs = store.BlobStore(tmp_path, max_store_bytes=size)
    ref = blobs.put(request, encoding="gzip")
    assert blobs.get(ref) == request
    assert blobs.put(request) == ref
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError, match="store byte budget"):
        blobs.put(b"a different request")
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


def test_entire_batch_budget_is_checked_before_first_blob_publication(tmp_path):
    first, second = b"first component", b"second component"
    cap = len(gzip.compress(first, mtime=0))
    blobs = store.BlobStore(tmp_path, max_store_bytes=cap)
    with pytest.raises(ValueError, match="no new blob published"):
        blobs.put_many(dict(first=(first, "gzip"), second=(second, "gzip")))
    assert not list(tmp_path.glob("*.blob"))


def test_existing_unrelated_files_and_incomplete_blobs_count_toward_cap(tmp_path):
    raw = b"new"
    size = len(gzip.compress(raw, mtime=0))
    store.write_file(tmp_path, "failure-retained", b"x")
    store.write_file(tmp_path, "0" * 64 + ".blob", b"x")
    with pytest.raises(ValueError, match="store byte budget"):
        store.BlobStore(tmp_path, max_store_bytes=size + 1).put(raw)
    assert (tmp_path / "failure-retained").read_bytes() == b"x"
    assert len(list(tmp_path.glob("*.blob"))) == 1


@pytest.mark.parametrize("limit", [True, 0, -1, 1.5, store.MAX_ENCODED + 1])
def test_store_cap_must_be_a_bounded_positive_integer(tmp_path, limit):
    with pytest.raises(ValueError, match="budget"):
        store.BlobStore(tmp_path, max_store_bytes=limit)


@pytest.mark.parametrize("raw", [b'{"a":1,"a":2}', b'{"a":NaN}', b'[]', b'{} trailing'])
def test_strict_json_object_schema(raw):
    with pytest.raises(ValueError): store.json_object(raw)
