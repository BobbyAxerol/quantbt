"""Bounded container readers; never extract archive paths or execute contents."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import gzip
from pathlib import PurePosixPath
import stat
import tarfile
import zipfile
from .frame_guards import classic_zip_guard


class ArchiveError(ValueError):
    pass


@dataclass
class DecodeBudget:
    limit: int
    used: int = 0

    def read(self, stream, size):
        if self.used >= self.limit:
            raise ArchiveError("DECOMPRESSION_BUDGET_EXHAUSTED")
        chunk = stream.read(min(size, self.limit - self.used))
        self.used += len(chunk)
        return chunk


class MeteredReader:
    def __init__(self, stream, budget):
        self.stream, self.budget = stream, budget

    def read(self, size):
        if size < 0:
            raise ArchiveError("UNBOUNDED_READ_FORBIDDEN")
        return self.budget.read(self.stream, size)


def safe_name(name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or ".." in path.parts or "\\" in name
            or "\x00" in name or ":" in name):
        raise ArchiveError("UNSAFE_ARCHIVE_MEMBER_PATH")


def zip_directory_guard(path):
    classic_zip_guard(path, ArchiveError)


@contextmanager
def members(path, kind, budget, *, prefix_only=False):
    """Yield serial member streams. Full consumption checks ZIP/gzip integrity."""
    if kind == "book400":
        headers_seen = [0]
        class BoundedTarInfo(tarfile.TarInfo):
            def _proc_member(self, archive):
                # Recent tarfile versions decode headers without calling the public frombuf hook.
                headers_seen[0] += 1
                if headers_seen[0] > 128:
                    raise ArchiveError("ARCHIVE_HEADER_COUNT_EXCEEDED")
                metadata = {tarfile.XHDTYPE, tarfile.XGLTYPE, tarfile.GNUTYPE_LONGNAME}
                if self.type in metadata:
                    if self.size > 16384:
                        raise ArchiveError("TAR_METADATA_SIZE_EXCEEDED")
                elif self.type not in {tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE}:
                    raise ArchiveError("NONREGULAR_TAR_MEMBER")
                return super()._proc_member(archive)
        compressed = gzip.GzipFile(filename=path, mode="rb")
        reader = MeteredReader(compressed, budget)
        try:
            archive = tarfile.open(fileobj=reader, mode="r|", bufsize=16384, tarinfo=BoundedTarInfo)
        except BaseException:
            compressed.close()
            raise
        iterator = None
        try:
            def walk():
                count = 0
                for member in archive:
                    count += 1
                    if count > 128:
                        raise ArchiveError("ARCHIVE_MEMBER_COUNT_EXCEEDED")
                    safe_name(member.name)
                    if member.isdir():
                        continue
                    if not member.isreg() or member.issparse():
                        raise ArchiveError("NONREGULAR_TAR_MEMBER")
                    if not prefix_only and member.size > budget.limit - budget.used:
                        raise ArchiveError("MEMBER_SIZE_EXCEEDS_DECOMPRESSION_BUDGET")
                    stream = archive.extractfile(member)
                    if stream is None:
                        raise ArchiveError("TAR_MEMBER_STREAM_MISSING")
                    with stream:
                        yield member.name, member.size, stream
                # Tar EOF alone does not verify the remaining gzip trailer.
                while reader.read(65536):
                    pass
            iterator = walk()
            yield iterator
        finally:
            if iterator is not None:
                iterator.close()
            archive.close(); compressed.close()
    elif kind == "trades":
        zip_directory_guard(path)
        with zipfile.ZipFile(path) as archive:
            if len(archive.infolist()) > 128:
                raise ArchiveError("ARCHIVE_MEMBER_COUNT_EXCEEDED")
            def walk():
                for info in archive.infolist():
                    safe_name(info.filename)
                    mode = info.external_attr >> 16
                    if info.is_dir():
                        continue
                    if (stat.S_IFMT(mode) not in (0, stat.S_IFREG)
                            or info.flag_bits & 1
                            or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                        raise ArchiveError("UNSUPPORTED_OR_ENCRYPTED_ZIP_MEMBER")
                    if not prefix_only and info.file_size > budget.limit - budget.used:
                        raise ArchiveError("MEMBER_SIZE_EXCEEDS_DECOMPRESSION_BUDGET")
                    with archive.open(info) as stream:
                        # Buffering is bounded; read() is always charged below.
                        yield info.filename, info.file_size, MeteredReader(stream, budget)
            iterator = walk()
            try:
                yield iterator
            finally:
                iterator.close()
    else:
        raise ArchiveError("UNREGISTERED_ARCHIVE_KIND")


def lines(stream, *, maximum=1024**2):
    """Read bounded lines without allocating an entire member or huge field."""
    pending = bytearray()
    while True:
        part = stream.read(min(65536, maximum + 1 - len(pending)))
        if not part:
            if pending:
                yield bytes(pending)
            break
        pending.extend(part)
        while True:
            offset = pending.find(b"\n")
            if offset < 0:
                break
            if offset + 1 > maximum:
                raise ArchiveError("ARCHIVE_LINE_TOO_LARGE")
            line = bytes(pending[:offset + 1]); del pending[:offset + 1]
            yield line
        if len(pending) > maximum:
            raise ArchiveError("ARCHIVE_LINE_TOO_LARGE")
