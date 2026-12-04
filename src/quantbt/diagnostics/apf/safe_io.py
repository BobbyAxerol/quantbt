"""Bounded JSON reads through directory descriptors, never path-based fallbacks."""

from contextlib import contextmanager
from hashlib import sha256
import json
import math
import os
import stat

from .errors import ArchiveSecurityError, EvidenceError, ResourceLimit


def relative_parts(path):
    """Archive member names use strict relative POSIX paths on every platform."""
    if (type(path) is not str or not path or path.startswith("/")
            or any(character in path for character in ("\\", ":", "\x00"))):
        raise ArchiveSecurityError("archive members require relative paths, not URIs")
    parts = tuple(path.split("/"))
    if any(part in {"", ".", ".."} for part in parts):
        raise ArchiveSecurityError("empty, dot and parent archive components are forbidden")
    return parts


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError("duplicate JSON field: " + key)
        result[key] = value
    return result


def _constant(value):
    raise EvidenceError("nonfinite JSON number: " + value)


def _float(value):
    number = float(value)
    if not math.isfinite(number):
        raise EvidenceError("nonfinite JSON number")
    return number


def decode_json(payload):
    """Reject duplicate keys and overflow, including JSON's finite-looking 1e999."""
    try:
        return json.loads(payload.decode("utf-8"), object_pairs_hook=_object,
                          parse_constant=_constant, parse_float=_float)
    except EvidenceError:
        raise
    except (UnicodeError, ValueError, OverflowError, RecursionError) as error:
        raise EvidenceError("bounded UTF-8 JSON required") from error


def strict_json(payload):
    if type(payload) is not bytes:
        raise EvidenceError("strict JSON input must be bytes")
    return decode_json(payload)


def decode_table(payload, *, rows, columns, max_rows):
    """Decode array elements individually so a false row count cannot grow a list."""
    try:
        value = payload.decode("utf-8")
        decoder = json.JSONDecoder(object_pairs_hook=_object, parse_constant=_constant,
                                   parse_float=_float)

        def whitespace(index):
            while index < len(value) and value[index] in " \t\r\n":
                index += 1
            return index

        index = whitespace(0)
        if index == len(value) or value[index] != "[":
            raise EvidenceError("JSON table must be an array of objects")
        index = whitespace(index + 1)
        result = []
        if index < len(value) and value[index] == "]":
            index += 1
        else:
            while True:
                if len(result) >= max_rows:
                    raise ResourceLimit("actual table row budget exceeded; nothing truncated")
                if len(result) >= rows:
                    raise EvidenceError("actual table exceeds committed row count")
                row, index = decoder.raw_decode(value, index)
                if type(row) is not dict or set(row) != set(columns):
                    raise EvidenceError("table columns differ from the committed descriptor")
                result.append(row)
                index = whitespace(index)
                if index < len(value) and value[index] == "]":
                    index += 1
                    break
                if index == len(value) or value[index] != ",":
                    raise EvidenceError("complete JSON table array required")
                index = whitespace(index + 1)
                if index == len(value) or value[index] == "]":
                    raise EvidenceError("complete JSON table row required after comma")
        if whitespace(index) != len(value) or len(result) != rows:
            raise EvidenceError("table length differs from the committed descriptor")
        return result
    except EvidenceError:
        raise
    except (UnicodeError, ValueError, OverflowError, RecursionError) as error:
        raise EvidenceError("bounded UTF-8 JSON table required") from error


class ByteBudget:
    def __init__(self, maximum):
        self.maximum = maximum
        self.used = 0

    def take(self, count):
        if type(count) is not int or count < 0:
            raise EvidenceError("exact nonnegative byte count required")
        if count > self.maximum - self.used:
            raise ResourceLimit("total source byte budget exceeded; nothing truncated")
        self.used += count


def _flags(*, directory=False):
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ArchiveSecurityError("descriptor-relative no-follow reads are unavailable")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
    return flags | os.O_DIRECTORY if directory else flags


def _open(parent, name, *, directory=False):
    try:
        return os.open(name, _flags(directory=directory), dir_fd=parent)
    except OSError as error:
        raise ArchiveSecurityError("archive component is missing, linked or inaccessible") from error


class SafeDirectory:
    """An owned directory capability; all descendant opens are no-follow."""

    def __init__(self, descriptor):
        self._descriptor = descriptor

    @property
    def identity(self):
        value = os.fstat(self._descriptor)
        return value.st_dev, value.st_ino

    @contextmanager
    def directory(self, path):
        parts = relative_parts(path)
        descriptor = os.dup(self._descriptor)
        try:
            for part in parts:
                following = _open(descriptor, part, directory=True)
                os.close(descriptor)
                descriptor = following
            yield SafeDirectory(descriptor)
        finally:
            os.close(descriptor)

    def entries(self, remaining):
        """Count every encountered entry, not only manifest-bearing directories."""
        result = []
        try:
            with os.scandir(self._descriptor) as entries:
                for entry in entries:
                    if len(result) >= remaining:
                        raise ResourceLimit("archive scan entry budget exceeded; nothing truncated")
                    relative_parts(entry.name)
                    value = os.stat(entry.name, dir_fd=self._descriptor, follow_symlinks=False)
                    if stat.S_ISLNK(value.st_mode):
                        raise ArchiveSecurityError("symlinks are forbidden during archive discovery")
                    if not stat.S_ISREG(value.st_mode) and not stat.S_ISDIR(value.st_mode):
                        raise ArchiveSecurityError("only regular files and directories may be scanned")
                    result.append((entry.name, stat.S_ISDIR(value.st_mode)))
        except OSError as error:
            raise ArchiveSecurityError("archive changed during bounded discovery") from error
        return tuple(sorted(result))

    def read_bytes(self, path, *, max_bytes, budget, expected_bytes=None,
                   expected_sha256=None, prefix=False):
        return self._read_member(path, max_bytes=max_bytes, budget=budget, expected_bytes=expected_bytes,
                                 expected_sha256=expected_sha256, prefix=prefix, retain=True)

    def verify_bytes(self, path, *, max_bytes, budget, expected_bytes, expected_sha256):
        """Verify an entire committed member without retaining its payload."""
        self._read_member(path, max_bytes=max_bytes, budget=budget, expected_bytes=expected_bytes,
                          expected_sha256=expected_sha256, prefix=False, retain=False)

    def _read_member(self, path, *, max_bytes, budget, expected_bytes, expected_sha256, prefix, retain):
        parts = relative_parts(path)
        if type(prefix) is not bool:
            raise EvidenceError("explicit prefix policy required")
        if expected_bytes is not None and (type(expected_bytes) is not int or expected_bytes < 0):
            raise EvidenceError("exact nonnegative artifact length required")
        if prefix and expected_bytes is None:
            raise EvidenceError("sealed prefixes require an exact byte count")
        if expected_bytes is not None and expected_bytes > max_bytes:
            raise ResourceLimit("artifact byte budget exceeded; nothing truncated")
        parent = os.dup(self._descriptor)
        descriptor = None
        try:
            for part in parts[:-1]:
                following = _open(parent, part, directory=True)
                os.close(parent)
                parent = following
            descriptor = _open(parent, parts[-1])
            before = os.fstat(descriptor)
            if not stat.S_ISREG(before.st_mode):
                raise ArchiveSecurityError("archive payload must be a regular file")
            count = before.st_size if expected_bytes is None else expected_bytes
            if count > max_bytes:
                raise ResourceLimit("artifact byte budget exceeded; nothing truncated")
            if before.st_size < count or (not prefix and before.st_size != count):
                raise EvidenceError("artifact length differs from committed byte count")
            budget.take(count)
            chunks = [] if retain else None
            remaining = count
            digest = sha256()
            while remaining:
                chunk = os.read(descriptor, min(remaining, 64 * 1024))
                if not chunk:
                    raise EvidenceError("artifact was shortened during read")
                if chunks is not None:
                    chunks.append(chunk)
                digest.update(chunk)
                remaining -= len(chunk)
            after = os.fstat(descriptor)
            if prefix:
                if after.st_size < count:
                    raise EvidenceError("sealed prefix was shortened during read")
            elif ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                  != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
                raise EvidenceError("committed artifact changed during read")
            if expected_sha256 is not None and digest.hexdigest() != expected_sha256:
                raise EvidenceError("artifact SHA256 differs from committed content")
            if chunks is not None:
                return b"".join(chunks)
        except OSError as error:
            raise ArchiveSecurityError("archive payload cannot be safely read") from error
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)


def root_path(root):
    """Validate without resolving links or interpreting an address as a URI."""
    try:
        path = os.fspath(root)
    except TypeError as error:
        raise ArchiveSecurityError("explicit local archive root required") from error
    if (type(path) is not str or not path
            or any(character in path for character in ("\\", ":", "\x00"))):
        raise ArchiveSecurityError("local archive root required, not a URI")
    if path == "/":
        raise ArchiveSecurityError("filesystem-wide archive discovery is forbidden")
    if path.endswith("/"):
        path = path[:-1]
    if not path.startswith("/"):
        relative_parts(path)
        path = os.getcwd() + "/" + path
    relative_parts(path[1:])
    return path


@contextmanager
def open_root(root):
    """Only the caller-authorized root may be absolute; no parent is followed."""
    parts = relative_parts(root_path(root)[1:])
    descriptor = _open(None, "/", directory=True)
    try:
        for part in parts:
            following = _open(descriptor, part, directory=True)
            os.close(descriptor)
            descriptor = following
        yield SafeDirectory(descriptor)
    finally:
        os.close(descriptor)
