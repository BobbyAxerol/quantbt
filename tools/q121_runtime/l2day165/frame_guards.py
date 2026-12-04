"""Strict framing and classic-ZIP admission before a body or directory read."""
from __future__ import annotations

import struct


def framing_error(headers):
    transfer = headers.get("Transfer-Encoding")
    length = headers.get("Content-Length")
    if transfer is not None and length is not None:
        return "CONFLICTING_HTTP_BODY_FRAMING"
    if transfer is not None and transfer.strip().lower() != "chunked":
        return "UNSUPPORTED_HTTP_TRANSFER_ENCODING"
    return None


def classic_zip_guard(path, error_type=ValueError):
    with path.open("rb") as stream:
        size = path.stat().st_size
        stream.seek(max(0, size - 65577))
        tail = stream.read(65577)
    candidates = []
    offset = 0
    while True:
        index = tail.find(b"PK\x05\x06", offset)
        if index < 0:
            break
        offset = index + 1
        if len(tail) - index >= 22:
            fields = struct.unpack("<4s4H2LH", tail[index:index + 22])
            if index + 22 + fields[7] == len(tail):
                candidates.append((index, fields))
    if len(candidates) != 1:
        raise error_type("ZIP_END_RECORD_MISSING_OR_AMBIGUOUS")
    index, fields = candidates[0]
    if index >= 20 and tail[index - 20:index - 16] == b"PK\x06\x07":
        raise error_type("ZIP64_END_RECORD_UNSUPPORTED")
    _, disk, start_disk, disk_count, count, directory_size, directory_offset, _ = fields
    absolute_end = size - len(tail) + index
    if (disk or start_disk or disk_count != count or count > 128
            or directory_size > 1024**2 or directory_offset + directory_size != absolute_end
            or count == 65535 or directory_offset == 0xffffffff):
        raise error_type("ZIP_DIRECTORY_BUDGET_OR_LAYOUT_UNSUPPORTED")
