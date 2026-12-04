"""Small deterministic primitives for immutable boundary specifications."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from decimal import Decimal
from enum import Enum
from hashlib import sha256
import json
from numbers import Integral, Real
import re
from typing import Mapping

import pandas as pd


class ContractError(ValueError):
    """Actionable contract failure before financial execution begins."""

    def __init__(self, code: str, field: str, message: str, *, details=None,
                 action: str = "Correct the declared inputs or request a supported contract"):
        self.code, self.field, self.action = str(code), str(field), str(action)
        self.details = dict(details or {})
        super().__init__(f"{self.code}: {self.field}: {message}; {self.action}")


def require_identifier(value: str, field: str) -> str:
    if (not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 512 or any(ord(char) < 32 for char in value)):
        raise ContractError("INVALID_IDENTITY", field, "expected a nonempty bounded identifier without control characters")
    return value


def require_digest(value: str, field: str = "sha256") -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", value):
        raise ContractError("INVALID_DIGEST", field, "expected a SHA-256 hex digest")
    return value.lower()


def timestamp_ns(value, field: str = "timestamp", *, naive_timezone: str | None = None) -> int:
    if isinstance(value, bool) or (isinstance(value, Real) and not isinstance(value, Integral)):
        raise ContractError("INVALID_TIMESTAMP", field, "expected an exact UTC-ns integer or timezone-aware instant, not a rounded number")
    if isinstance(value, Integral):
        result = int(value)
    else:
        try:
            stamp = pd.Timestamp(value)
            if pd.isna(stamp):
                raise ValueError("NaT")
            if stamp.tz is None:
                if naive_timezone is None:
                    raise ValueError("timezone-naive timestamp requires explicit source timezone")
                stamp = stamp.tz_localize(naive_timezone)
            result = int(stamp.tz_convert("UTC").as_unit("ns").value)
        except (ValueError, TypeError, OverflowError, KeyError) as error:
            raise ContractError("INVALID_TIMESTAMP", field, str(error)) from error
    if not -(2**63) < result < 2**63:
        raise ContractError("TIMESTAMP_OVERFLOW", field, "instant is outside valid int64 UTC-ns range")
    return result


def _json_value(value):
    if is_dataclass(value) and not isinstance(value, type):
        return _json_value(asdict(value))
    if isinstance(value, Enum):
        return _json_value(value.value)
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("non-finite decimal is not contract data")
        return format(value, "f")
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise TypeError("contract JSON keys must be strings")
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return value


def canonical_json(value) -> str:
    return json.dumps(_json_value(value), sort_keys=True, separators=(",", ":"), allow_nan=False)


def content_digest(value) -> str:
    return sha256(canonical_json(value).encode("utf-8")).hexdigest()


def strict_json(text: str):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError(f"non-finite JSON constant: {value}")
    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid)
