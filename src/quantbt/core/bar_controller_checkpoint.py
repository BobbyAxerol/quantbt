"""Length/digest bound outer bytes; financial parsing belongs to native QBTBS001."""
import hashlib
import hmac
import struct

from .controller_graph import MAX_BYTES as CONTROLLER_MAX_BYTES

MAGIC = b"QBTBC001"
NATIVE_MAX_BYTES = 32 * 1024 * 1024 + 4096
_HEADER = struct.Struct("<8sQQ32s32s")


def pack_controller_checkpoint(native, projection):
    if (type(native) is not bytes or type(projection) is not bytes
            or len(native) > NATIVE_MAX_BYTES or len(projection) > CONTROLLER_MAX_BYTES):
        raise ValueError("callback checkpoint exceeds its independent native/controller budgets")
    return (_HEADER.pack(MAGIC, len(native), len(projection), hashlib.sha256(native).digest(),
                         hashlib.sha256(projection).digest()) + native + projection)


def unpack_controller_checkpoint(packet, expected_sha256):
    if (type(packet) is not bytes or type(expected_sha256) is not bytes or len(expected_sha256) != 32
            or not _HEADER.size <= len(packet) <= _HEADER.size + NATIVE_MAX_BYTES + CONTROLLER_MAX_BYTES):
        raise ValueError("callback checkpoint requires bounded bytes and full32byte SHA256")
    if not hmac.compare_digest(hashlib.sha256(packet).digest(), expected_sha256):
        raise ValueError("callback checkpoint SHA256 differs")
    magic, n, p, nh, ph = _HEADER.unpack_from(packet)
    if magic != MAGIC or n > NATIVE_MAX_BYTES or p > CONTROLLER_MAX_BYTES or _HEADER.size + n + p != len(packet):
        raise ValueError("callback checkpoint version/length differs")
    native, projection = packet[_HEADER.size:_HEADER.size + n], packet[_HEADER.size + n:]
    if not (hmac.compare_digest(hashlib.sha256(native).digest(), nh)
            and hmac.compare_digest(hashlib.sha256(projection).digest(), ph)):
        raise ValueError("callback checkpoint component digest differs")
    return native, projection
