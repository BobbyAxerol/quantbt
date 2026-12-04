"""Create-only, bounded content-addressed storage for cold campaign packets."""
from contextlib import contextmanager
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import zlib

MAX_ENCODED = 128 * 1024**2
MAX_DECODED = 192 * 1024**2
MAX_MANIFEST = 256 * 1024
FORMAT = "q121-campaign164-packet"
VERSION = 1
MANIFEST = "packet-manifest.json"
INTENT = "packet-intent.json"
_LOCK = ".campaign164-store.lock"
ROLES = {"arrays", "header", "request", "entry", "policy"}
_REF_KEYS = {"encoding", "encoded_bytes", "encoded_sha256", "raw_bytes", "raw_sha256"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def json_object(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("nonfinite JSON constant: " + value)

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)
    require(type(value) is dict, "JSON object required")
    return value


def absolute(path):
    path = os.fspath(path)
    require(type(path) is str and path and "\x00" not in path
            and ".." not in path.split("/"), "unsafe path")
    return Path(os.path.abspath(path))


@contextmanager
def directory(path, *, create=False):
    """Walk by directory descriptors: no followed symlinks, including parents."""
    path = absolute(path)
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:]:
            if create:
                try:
                    os.mkdir(part, dir_fd=fd)
                except FileExistsError:
                    pass
            try:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            except OSError as error:
                raise ValueError("unsafe or missing directory") from error
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _name(name):
    require(type(name) is str and name not in (".", "..")
            and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", name), "unsafe member path")


def read_file(root, name, limit):
    _name(name)
    with directory(root) as parent:
        return _read_at(parent, name, limit)


def _read_at(parent, name, limit):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    except OSError as error:
        raise ValueError("unsafe or missing payload: " + name) from error
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 <= info.st_size <= limit,
                "payload size budget or regular-file check failed")
        raw = stream.read(limit + 1)
        require(len(raw) == info.st_size and len(raw) <= limit, "payload changed or size budget exceeded")
        return raw


def write_file(root, name, raw):
    _name(name)
    with directory(root, create=True) as parent:
        _write_at(parent, name, raw)


def _write_at(parent, name, raw):
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o444, dir_fd=parent)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.fsync(parent)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _length(value, limit):
    require(type(value) is int and 0 < value <= limit, "payload size budget exceeded")


def validate_ref(ref, role):
    require(type(ref) is dict and set(ref) == _REF_KEYS, "invalid blob reference schema")
    require(ref["encoding"] == ("gzip+npz" if role == "arrays" else "gzip"), "unknown encoding")
    for key in ("encoded_sha256", "raw_sha256"):
        require(type(ref[key]) is str and re.fullmatch(r"[0-9a-f]{64}", ref[key]), "invalid digest")
    _length(ref["encoded_bytes"], MAX_ENCODED)
    _length(ref["raw_bytes"], MAX_DECODED)


def _prepare(raw, encoding):
    require(type(raw) is bytes and encoding in ("gzip", "gzip+npz"), "bytes and registered encoding required")
    _length(len(raw), MAX_DECODED)
    encoded = gzip.compress(raw, mtime=0)
    _length(len(encoded), MAX_ENCODED)
    ref = dict(encoding=encoding,
               encoded_bytes=len(encoded), encoded_sha256=digest(encoded),
               raw_bytes=len(raw), raw_sha256=digest(raw))
    return ref, encoded


class BlobStore:
    """Pre-native request custody and atomic-budget admission of packet blobs.

    The cap counts logical sizes of every existing file plus new unique gzip
    blobs. An exclusive store lock spans admission and create-only publication.
    """
    def __init__(self, store_dir, *, max_store_bytes=None):
        self.root = absolute(store_dir)
        self.max_store_bytes = MAX_ENCODED if max_store_bytes is None else max_store_bytes
        _length(self.max_store_bytes, MAX_ENCODED)

    def put(self, raw: bytes, *, encoding="gzip") -> dict:
        return self.put_many({"blob": (raw, encoding)})["blob"]

    def get(self, ref: dict) -> bytes:
        require(type(ref) is dict, "invalid blob reference schema")
        return get_blob(self.root, ref, "arrays" if ref.get("encoding") == "gzip+npz" else "request")

    def put_many(self, payloads, *, admit=None):
        require(admit is None or callable(admit), "callable blob admission required")
        require(sum(len(raw) for raw, _ in payloads.values()) <= MAX_DECODED, "packet decoded budget exceeded")
        prepared = {key: _prepare(*value) for key, value in payloads.items()}
        require(sum(ref["encoded_bytes"] for ref, _ in prepared.values()) <= MAX_ENCODED,
                "packet encoded budget exceeded")
        if admit is not None:
            # Admission sees detached metadata, never the publication references.
            admit({key: dict(ref) for key, (ref, _) in prepared.items()})
        planned = {}
        for ref, encoded in prepared.values():
            name = ref["encoded_sha256"] + ".blob"
            require(name not in planned or planned[name] == encoded, "digest blob byte collision")
            planned[name] = encoded
        with directory(self.root, create=True) as parent:
            try:
                lock = os.open(_LOCK, os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o444, dir_fd=parent)
            except OSError as error:
                raise ValueError("unsafe store lock") from error
            try:
                require(stat.S_ISREG(os.fstat(lock).st_mode) and os.fstat(lock).st_size == 0, "unsafe store lock")
                fcntl.flock(lock, fcntl.LOCK_EX)
                used, existing = 0, set()
                with os.scandir(parent) as entries:
                    for entry in entries:
                        info = entry.stat(follow_symlinks=False)
                        require(stat.S_ISREG(info.st_mode), "unsafe store member")
                        used += info.st_size
                        existing.add(entry.name)
                for name in existing & planned.keys():
                    prior = _read_at(parent, name, MAX_ENCODED)
                    require(len(prior) == len(planned[name]) and digest(prior) == name[:-5]
                            and prior == planned[name], "digest blob byte collision or corruption")
                require(used + sum(len(raw) for name, raw in planned.items() if name not in existing)
                        <= self.max_store_bytes, "store byte budget exceeded; no new blob published")
                for name, encoded in planned.items():
                    if name not in existing:
                        _write_at(parent, name, encoded)
            finally:
                os.close(lock)
        return {key: ref for key, (ref, _) in prepared.items()}


def put_blob(root, raw, role):
    require(role in ROLES, "unknown payload role")
    return BlobStore(root).put(raw, encoding="gzip+npz" if role == "arrays" else "gzip")


def get_blob(root, ref, role):
    validate_ref(ref, role)
    encoded = read_file(root, ref["encoded_sha256"] + ".blob", ref["encoded_bytes"])
    require(len(encoded) == ref["encoded_bytes"] and digest(encoded) == ref["encoded_sha256"],
            "encoded payload hash/length mismatch")
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        raw = decoder.decompress(encoded, ref["raw_bytes"] + 1)
    except zlib.error as error:
        raise ValueError("corrupt gzip payload") from error
    require(len(raw) == ref["raw_bytes"] and decoder.eof and not decoder.unused_data
            and not decoder.unconsumed_tail, "truncated, trailing or oversized gzip payload")
    require(digest(raw) == ref["raw_sha256"], "raw payload hash mismatch")
    return raw


def seal(output_dir, store_dir, payloads, arrays, *, max_store_bytes=None):
    require(set(payloads) == ROLES, "missing or unknown payload role")
    require(sum(map(len, payloads.values())) <= MAX_DECODED, "packet decoded budget exceeded")
    output_dir, store_dir = absolute(output_dir), absolute(store_dir)
    write_file(output_dir, INTENT, json_bytes(dict(format=FORMAT, version=VERSION, state="STARTED")))
    refs = BlobStore(store_dir, max_store_bytes=max_store_bytes).put_many({
        role: (payloads[role], "gzip+npz" if role == "arrays" else "gzip") for role in sorted(ROLES)})
    manifest = dict(format=FORMAT, version=VERSION, state="SEALED", store=str(store_dir),
                    blobs=refs, arrays=arrays)
    raw = json_bytes(manifest)
    require(len(raw) <= MAX_MANIFEST, "manifest size budget exceeded")
    write_file(output_dir, MANIFEST, raw)


def read_bundle(output_dir):
    manifest = json_object(read_file(output_dir, MANIFEST, MAX_MANIFEST))
    require(set(manifest) == {"format", "version", "state", "store", "blobs", "arrays"},
            "invalid manifest schema")
    require(manifest["format"] == FORMAT and type(manifest["version"]) is int
            and manifest["version"] == VERSION and manifest["state"] == "SEALED", "unsupported packet version/state")
    root = manifest["store"]
    require(type(root) is str and root.startswith("/") and str(absolute(root)) == root, "unsafe store path")
    refs = manifest["blobs"]
    require(type(refs) is dict and set(refs) == ROLES, "missing or unknown payload role")
    for role, ref in refs.items():
        validate_ref(ref, role)
    require(sum(ref["encoded_bytes"] for ref in refs.values()) <= MAX_ENCODED
            and sum(ref["raw_bytes"] for ref in refs.values()) <= MAX_DECODED, "packet byte budget exceeded")
    return manifest, {role: get_blob(root, refs[role], role) for role in sorted(ROLES)}
