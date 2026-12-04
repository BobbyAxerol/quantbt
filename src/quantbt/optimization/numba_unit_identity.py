"""Exact, source-only identity for a normalized Numba units request.

The caller must keep the dict, symbol sequence and all array storage quiescent
until this function returns, including storage reachable through other aliases.
Read-only arrays and contiguous views are accepted; no ownership or writeability
flags are changed. This is a content identity, not financial validation, a cache,
or authentication of a producer or compiled kernel.

V1 frames every byte string as an unsigned big-endian uint64 length followed by
its bytes. The stream contains the schema, fixed execution contract, framed
uint64 field count, then the fixed ordered field names and typed values. Arrays
contain their dtype.str, framed uint64 rank/dimensions, and framed raw C-order
bytes. Symbols contain a framed uint64 count and individually framed UTF-8
strings (surrogatepass, without Unicode normalization). Scalar floats are
big-endian binary64, booleans are one byte, and nonnegative integers use minimal
unsigned big-endian bytes. Negative integers have a distinct magnitude tag.
NumPy numeric scalars retain dtype.str and their exact bytes. None has its own
tag and no payload.
"""

from __future__ import annotations

import hashlib
import math
import struct

import numpy as np


__all__ = ["numba_unit_request_digest"]

_SCHEMA = b"quantbt.actual_work.numba_units.request.v1"
_EXECUTION_CONTRACT = (
    b"numba_units_v2;close_targets;opening_equity_only;executable_from_bar_1"
)
_CHUNK_BYTES = 1 << 20
_UINT64 = struct.Struct(">Q")
_FLOAT64 = struct.Struct(">d")
_INT64_DTYPE = np.dtype(np.int64)
_FLOAT64_DTYPE = np.dtype(np.float64)
_BOOL_DTYPE = np.dtype(np.bool_)

_FIELDS = (
    "timestamps_ns", "symbols", "highs", "lows", "closes", "target_units",
    "funding_rates", "is_funding_bar", "leverages", "fee_rates", "contract_sizes",
    "min_qtys", "min_notionals", "qty_step", "tradable", "init_capital",
    "maint_ratio", "slippage", "use_funding", "output_kind", "trading_days",
    "retain_attribution",
    "base_currency",
)
_FIELD_SET = frozenset(_FIELDS)
_MATRIX_FIELDS = ("highs", "lows", "closes", "target_units", "funding_rates")
_VECTOR_FIELDS = ("leverages", "fee_rates", "contract_sizes", "qty_step")
_OPTIONAL_VECTOR_FIELDS = ("min_qtys", "min_notionals")
_FLOAT_FIELDS = ("init_capital", "maint_ratio", "slippage")
_BOOL_FIELDS = ("use_funding", "retain_attribution")


def _require_array(value, name, dtype, shape=None):
    if type(value) is not np.ndarray:
        raise TypeError(f"{name} must be an exact numpy.ndarray")
    if value.dtype != dtype or not value.dtype.isnative or value.dtype.metadata is not None:
        raise TypeError(f"{name} must have exact native dtype {dtype.str} without metadata")
    if (shape is None and value.ndim != 1) or (shape is not None and value.shape != shape):
        expected = "one dimension" if shape is None else str(shape)
        raise ValueError(f"{name} must have shape {expected}")
    if not value.flags.c_contiguous:
        raise ValueError(f"{name} must be C-contiguous")


def _validate(inputs):
    if type(inputs) is not dict:
        raise TypeError("inputs must be an exact dict")
    if any(type(name) is not str for name in inputs):
        raise TypeError("input field names must be exact strings")
    if inputs.keys() != _FIELD_SET:
        missing = sorted(_FIELD_SET.difference(inputs))
        extra = sorted(inputs.keys() - _FIELD_SET)
        raise ValueError(f"request fields differ: missing={missing}, extra={extra}")

    symbols = inputs["symbols"]
    if type(symbols) not in (list, tuple):
        raise TypeError("symbols must be an exact ordered list or tuple")
    if not symbols:
        raise ValueError("symbols must be nonempty")
    seen = set()
    for symbol in symbols:
        if type(symbol) is not str:
            raise TypeError("each symbol must be an exact string")
        if not symbol or symbol in seen:
            raise ValueError("symbols must be nonempty and unique")
        seen.add(symbol)

    clock = inputs["timestamps_ns"]
    _require_array(clock, "timestamps_ns", _INT64_DTYPE)
    matrix_shape = (clock.shape[0], len(symbols))
    vector_shape = (len(symbols),)
    for name in _MATRIX_FIELDS:
        _require_array(inputs[name], name, _FLOAT64_DTYPE, matrix_shape)
    _require_array(inputs["is_funding_bar"], "is_funding_bar", _BOOL_DTYPE, (clock.shape[0],))
    for name in _VECTOR_FIELDS:
        _require_array(inputs[name], name, _FLOAT64_DTYPE, vector_shape)
    for name in _OPTIONAL_VECTOR_FIELDS:
        if inputs[name] is not None:
            _require_array(inputs[name], name, _FLOAT64_DTYPE, vector_shape)
    if inputs["tradable"] is not None:
        _require_array(inputs["tradable"], "tradable", _BOOL_DTYPE, matrix_shape)

    for name in _FLOAT_FIELDS:
        value = inputs[name]
        if type(value) is int:
            if not -(1 << 63) <= value < 1 << 64:
                raise ValueError(f"{name} integer is outside the 64-bit scalar domain")
        elif type(value) is float:
            if not math.isfinite(value):
                raise ValueError(f"{name} must be finite")
        elif isinstance(value, np.generic):
            dtype = value.dtype
            if (type(value) is not dtype.type or dtype.kind not in "fiu" or not dtype.isnative
                    or dtype.metadata is not None or not 0 < dtype.itemsize <= 16):
                raise TypeError(f"{name} must be an exact bounded native numeric scalar")
            if not np.isfinite(value):
                raise ValueError(f"{name} must be finite")
        else:
            raise TypeError(f"{name} must be an exact numeric scalar, not bool")
    for name in _BOOL_FIELDS:
        if type(inputs[name]) is not bool:
            raise TypeError(f"{name} must be an exact bool")
    if type(inputs["base_currency"]) is not str:
        raise TypeError("base_currency must retain its exact declared string")
    output_kind = inputs["output_kind"]
    if type(output_kind) is not str:
        raise TypeError("output_kind must be an exact string")
    if output_kind == "scalar_score":
        if type(inputs["trading_days"]) is not int:
            raise TypeError("scalar_score trading_days must be an exact int")
        if inputs["trading_days"] <= 0:
            raise ValueError("scalar_score trading_days must be positive")
    elif output_kind == "full_result":
        if inputs["trading_days"] is not None:
            raise ValueError("full_result trading_days must be None")
    else:
        raise ValueError("output_kind must be scalar_score or full_result")


def _frame(digest, payload):
    digest.update(_UINT64.pack(len(payload)))
    for offset in range(0, len(payload), _CHUNK_BYTES):
        digest.update(payload[offset:offset + _CHUNK_BYTES])


def _write_value(digest, value):
    if value is None:
        _frame(digest, b"none")
    elif type(value) is np.ndarray:
        _frame(digest, b"ndarray")
        _frame(digest, value.dtype.str.encode("ascii"))
        _frame(digest, _UINT64.pack(value.ndim))
        for dimension in value.shape:
            _frame(digest, _UINT64.pack(dimension))
        # Empty multidimensional views cannot be cast to bytes by memoryview.
        if value.nbytes == 0:
            _frame(digest, b"")
        else:
            with memoryview(value) as array_view:
                with array_view.cast("B") as raw:
                    _frame(digest, raw)
    elif type(value) in (list, tuple):
        _frame(digest, b"symbols")
        _frame(digest, _UINT64.pack(len(value)))
        for symbol in value:
            _frame(digest, symbol.encode("utf-8", "surrogatepass"))
    elif type(value) is float:
        _frame(digest, b"float64")
        _frame(digest, _FLOAT64.pack(value))
    elif isinstance(value, np.generic):
        _frame(digest, b"numpy_scalar")
        _frame(digest, value.dtype.str.encode("ascii"))
        with memoryview(value) as scalar_view:
            with scalar_view.cast("B") as raw:
                _frame(digest, raw)
    elif type(value) is bool:
        _frame(digest, b"bool")
        _frame(digest, b"\x01" if value else b"\x00")
    elif type(value) is int:
        _frame(digest, b"positive_int" if value >= 0 else b"negative_int")
        magnitude = abs(value)
        _frame(digest, magnitude.to_bytes((magnitude.bit_length() + 7) // 8, "big"))
    elif type(value) is str:
        _frame(digest, b"text")
        _frame(digest, value.encode("utf-8", "surrogatepass"))
    else:
        raise TypeError("request changed or contains an unsupported value")


def numba_unit_request_digest(inputs: dict[str, object]) -> str:
    """Return a lowercase SHA256 hex digest of the exact closed 23-field request.

    Arrays must be exact native int64/float64/bool ndarrays with the admitted
    shapes and C-contiguous storage. No casting, financial revalidation, array
    copies or full-buffer byte materialization occurs. Every hash update is at
    most 1 MiB. None minima/tradability differ from explicit vectors/masks.

    Config numbers retain finite Python int/float or bounded native NumPy
    numeric scalar representation; no actual dispatcher argument is cast.
    Flags must be exact booleans,
    symbols a nonempty list/tuple of unique nonempty exact strings. Scalar-score
    requests require positive exact-int trading_days; full results require None.
    Dict insertion order and list-versus-tuple symbol storage are not identity.
    Keep the entire request and aliased storage quiescent during this call.
    """
    _validate(inputs)
    digest = hashlib.sha256()
    _frame(digest, _SCHEMA)
    _frame(digest, _EXECUTION_CONTRACT)
    _frame(digest, _UINT64.pack(len(_FIELDS)))
    for name in _FIELDS:
        _frame(digest, name.encode("ascii"))
        _write_value(digest, inputs[name])
    return digest.hexdigest()
