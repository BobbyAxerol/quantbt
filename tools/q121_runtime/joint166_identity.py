"""Byte-identical canonical JSON identity without a recursive dataclass copy."""
from dataclasses import fields, is_dataclass
import hashlib
import json


class _Encoder(json.JSONEncoder):
    def default(self, value):
        if is_dataclass(value) and not isinstance(value, type):
            return {field.name:getattr(value, field.name) for field in fields(value)}
        return super().default(value)


def canonical_identity(value):
    """Use the existing request JSON recipe; never omit fields or round numbers."""
    encoder = _Encoder(sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest, size = hashlib.sha256(), 0
    for part in encoder.iterencode(value, _one_shot=True):
        raw = part.encode("utf-8")
        digest.update(raw)
        size += len(raw)
    return dict(sha256=digest.hexdigest(), canonical_bytes=size)
