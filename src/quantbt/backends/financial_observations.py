"""Cold native observation adaptation and immutable numeric buffer ownership.

Native observations are copied once into sealed storage. No account replay,
valuation, return calculation or scientific metric policy lives here.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from types import MappingProxyType, SimpleNamespace
from typing import cast

import numpy as np

from ..contracts._shared import canonical_json
from ..core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2

__all__ = ["FinancialObservationHistory", "lower_financial_observation_plan"]

_NATIVE_DTYPES = {
    "clocks": np.dtype("int64"),
    "identities": np.dtype("uint64"),
    "kinds": np.dtype("uint8"),
    "nav": np.dtype("float64"),
    "valid": np.dtype("bool"),
    "account_offsets": np.dtype("int64"),
    "account_ids": np.dtype("uint32"),
    "account_nav": np.dtype("float64"),
    "account_valid": np.dtype("bool"),
    "wallet_offsets": np.dtype("int64"),
    "wallet_keys": np.dtype("uint32"),
    "wallet_counts": np.dtype("int64"),
    "position_offsets": np.dtype("int64"),
    "position_keys": np.dtype("uint32"),
    "position_lots": np.dtype("int64"),
    "position_basis": np.dtype("float64"),
    "position_value": np.dtype("float64"),
    "position_valid": np.dtype("bool"),
    "price_offsets": np.dtype("int64"),
    "price_keys": np.dtype("uint32"),
    "price_clocks": np.dtype("int64"),
    "price_revisions": np.dtype("uint64"),
    "price_values": np.dtype("float64"),
    "flow_counts": np.dtype("uint64"),
}


def lower_financial_observation_plan(
    plan: FinancialObservationPlan | FinancialObservationPlanV2 | None, *, as_of: int,
) -> Mapping[str, object] | None:
    """Validate an opted-in grid against its request, without native execution.

    None leaves collection disabled and does not inspect legacy request fields.
    The returned field mapping is not a transport envelope or schema handshake.
    Opening, closing and grids provide a capacity lower bound; native execution
    must enforce the limit against every actual event and flow snapshot too.
    """
    if plan is None:
        return None
    if type(plan) not in (FinancialObservationPlan, FinancialObservationPlanV2):
        raise TypeError("observation plan must be FinancialObservationPlan, FinancialObservationPlanV2 or None")
    plan.validate_horizon(as_of)
    if type(plan) is FinancialObservationPlanV2:
        return MappingProxyType({
            "schema_version": plan.schema_version,
            "opening_at": plan.opening_at,
            "grid_times": plan.grid_times,
            "capture_events": plan.capture_events,
            "maximum_snapshots": plan.maximum_snapshots,
            "maximum_cells": plan.maximum_cells,
        })
    return MappingProxyType({
        "schema_version": plan.schema_version,
        "opening_at": plan.opening_at,
        "grid_times": plan.grid_times,
        "capture_events": plan.capture_events,
        "maximum_snapshots": plan.maximum_snapshots,
    })


def _seal_array(value: np.ndarray) -> np.ndarray:
    if not isinstance(value, np.ndarray):
        raise TypeError("observation buffers must be NumPy arrays")
    if np.ma.isMaskedArray(value) or value.dtype.kind not in "biuf":
        raise TypeError("observation arrays require boolean, integer or floating dtypes")
    array = np.asarray(value)
    # A write-disabled owned ndarray can be made writable again; bytes cannot.
    return np.frombuffer(array.tobytes(order="C"), dtype=array.dtype).reshape(array.shape)


def _named_mapping(value: object, name: str) -> Mapping:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping")
    if any(type(key) is not str or not key for key in value):
        raise TypeError(f"{name} keys must be nonempty strings")
    return value


def _freeze_header(value: object) -> object:
    if isinstance(value, np.ndarray):
        return _seal_array(value)
    if isinstance(value, Mapping):
        return MappingProxyType({
            key: _freeze_header(item)
            for key, item in _named_mapping(value, "header").items()
        })
    if type(value) in (tuple, list):
        return tuple(_freeze_header(item) for item in value)
    if type(value) in (type(None), bool, int, float, str, bytes):
        return value
    raise TypeError("header values must be immutable scalars, arrays, mappings or sequences")


def _pickle_header(value: object) -> object:
    if isinstance(value, Mapping):
        return {key: _pickle_header(item) for key, item in value.items()}
    if type(value) is tuple:
        return tuple(_pickle_header(item) for item in value)
    return value


def _native_field(native: object, name: str) -> object:
    try:
        return getattr(native, name)
    except AttributeError as error:
        raise ValueError(f"native observation history is missing {name}") from error


def _native_buffers(native: object) -> dict[str, np.ndarray]:
    buffers = {}
    for name, dtype in _NATIVE_DTYPES.items():
        value = _native_field(native, name)
        if not isinstance(value, np.ndarray) or np.ma.isMaskedArray(value):
            raise TypeError(f"{name} must be a NumPy array with dtype {dtype}")
        if value.dtype != dtype:
            raise TypeError(f"{name} must have dtype {dtype}, got {value.dtype}")
        if value.ndim != 1:
            raise ValueError(f"native {name} must be flat")
        buffers[name] = np.asarray(value)
    return buffers


def _reshape(buffers: dict[str, np.ndarray], name: str, shape: tuple[int, ...]) -> None:
    size = 1
    for dimension in shape:
        size *= dimension
    if buffers[name].size != size:
        raise ValueError(f"{name} must have shape {shape}")
    buffers[name] = buffers[name].reshape(shape)


def _offsets(value: np.ndarray, count: int, name: str) -> None:
    if value[0] != 0 or value[-1] != count:
        raise ValueError(f"{name} must start at zero and end at {count}")
    if np.any(value < 0) or np.any(value > count) or np.any(value[1:] < value[:-1]):
        raise ValueError(f"{name} must be nondecreasing offsets within [0, {count}]")


def _valid_values(values: np.ndarray, valid: np.ndarray, name: str) -> None:
    if not np.all(np.isfinite(values[valid])) or not np.all(np.isnan(values[~valid])):
        raise ValueError(f"{name} must be finite when valid and NaN when invalid")


def _clock_rows(buffers: dict[str, np.ndarray]) -> None:
    clocks = buffers["clocks"]
    sampled, economic, available, received = clocks.T
    if np.any(sampled[1:] < sampled[:-1]):
        raise ValueError("clocks sampled_at must be nondecreasing")
    if np.any(economic > available) or np.any(available > received):
        raise ValueError("clocks must satisfy economic_at <= available_at <= received_at")
    # Exchange observations may precede client receipt, but not availability.
    if np.any(available > sampled):
        raise ValueError("clocks sampled_at must not precede available_at")
    boundary = np.isin(buffers["kinds"], (0, 4, 5))
    rows = clocks[boundary]
    if np.any(rows[:, 1:] != rows[:, :1]):
        raise ValueError("opening/grid/closing clocks must equal sampled_at")
    if np.any(buffers["identities"][boundary] != 0):
        raise ValueError("opening/grid/closing identities must be zero")


def _reshape_history(buffers: dict[str, np.ndarray]) -> int:
    n = buffers["nav"].size
    _reshape(buffers, "clocks", (n, 4))
    _reshape(buffers, "identities", (n, 3))
    for name in ("kinds", "valid", "flow_counts"):
        _reshape(buffers, name, (n,))
    for name in ("account_offsets", "wallet_offsets", "position_offsets", "price_offsets"):
        _reshape(buffers, name, (n + 1,))

    accounts = buffers["account_ids"].size
    for name in ("account_nav", "account_valid"):
        _reshape(buffers, name, (accounts,))
    _offsets(buffers["account_offsets"], accounts, "account_offsets")

    wallets = buffers["wallet_keys"].size // 2
    _reshape(buffers, "wallet_keys", (wallets, 2))
    _reshape(buffers, "wallet_counts", (wallets, 7))
    _offsets(buffers["wallet_offsets"], wallets, "wallet_offsets")

    positions = buffers["position_lots"].size
    _reshape(buffers, "position_keys", (positions, 2))
    for name in ("position_basis", "position_value", "position_valid"):
        _reshape(buffers, name, (positions,))
    _offsets(buffers["position_offsets"], positions, "position_offsets")

    prices = buffers["price_revisions"].size
    _reshape(buffers, "price_keys", (prices, 2))
    _reshape(buffers, "price_clocks", (prices, 3))
    _reshape(buffers, "price_values", (prices,))
    _offsets(buffers["price_offsets"], prices, "price_offsets")
    if np.any(buffers["price_keys"][:, 0] > 1):
        raise ValueError("price_keys kind must be 0 (FX) or 1 (mark)")
    if np.any(buffers["price_clocks"][:, 2] < 0):
        raise ValueError("price_clocks maximum_age_ns must be nonnegative")
    if not np.all(np.isfinite(buffers["price_values"])):
        raise ValueError("price_values must be finite")

    if np.any(buffers["kinds"] > 5):
        raise ValueError("kinds must be in [0, 5]")
    _clock_rows(buffers)
    _valid_values(buffers["nav"], buffers["valid"], "nav")
    _valid_values(buffers["account_nav"], buffers["account_valid"], "account_nav")
    _valid_values(buffers["position_value"], buffers["position_valid"], "position_value")
    if not np.all(np.isfinite(buffers["position_basis"])):
        raise ValueError("position_basis must be finite")
    return n


def _native_issues(value: object, count: int) -> tuple[tuple[str, ...], ...]:
    if type(value) not in (tuple, list):
        raise TypeError("issues must contain one sequence of strings per snapshot")
    if len(value) != count:
        raise ValueError("issues must contain one row per snapshot")
    rows = []
    for row in value:
        if type(row) not in (tuple, list) or any(type(issue) is not str for issue in row):
            raise TypeError("issues rows must contain strings")
        rows.append(tuple(row))
    return tuple(rows)


@dataclass(frozen=True, slots=True, kw_only=True, eq=False)
class FinancialObservationHistory:
    """Owned immutable numeric buffers, optionally bound to native schema v1.

    from_native validates flat getters and reshapes their exact declared widths.
    Price witnesses retain supplied clocks/revisions, including ineligible inputs;
    missing prices remain absent and their native reasons remain in issues.
    The generic constructor preserves caller-supplied names, dtypes and shapes.
    Copies and trusted pickle roundtrips reseal buffers and nested header arrays.
    """

    buffers: Mapping[str, np.ndarray]
    header: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        buffers = _named_mapping(self.buffers, "buffers")
        header = _named_mapping(self.header, "header")
        object.__setattr__(self, "buffers", MappingProxyType({
            key: _seal_array(value) for key, value in buffers.items()
        }))
        object.__setattr__(self, "header", _freeze_header(header))

    @classmethod
    def from_native(cls, native_history: object) -> FinancialObservationHistory:
        """Adapt a native result's observation_history once on the cold path."""
        version = _native_field(native_history, "schema_version")
        if type(version) is not int or version != 1:
            raise ValueError("native observation schema_version must be 1")
        complete = _native_field(native_history, "complete")
        if type(complete) is not bool:
            raise TypeError("native observation complete must be a bool")
        buffers = _native_buffers(native_history)
        count = _reshape_history(buffers)
        issues = _native_issues(_native_field(native_history, "issues"), count)
        return cls(buffers=buffers, header={
            "schema_version": version, "complete": complete, "issues": issues,
        })

    @property
    def schema_version(self) -> int:
        return cast(int, self.header["schema_version"])

    @property
    def complete(self) -> bool:
        return cast(bool, self.header["complete"])

    @property
    def issues(self) -> tuple[tuple[str, ...], ...]:
        return cast(tuple[tuple[str, ...], ...], self.header["issues"])

    def validate_native_schema(self) -> int:
        """Validate a native V1 snapshot in place, without replay or array copies."""
        if (self.header.get("schema_version") != 1 or type(self.header.get("schema_version")) is not int
                or type(self.header.get("complete")) is not bool or "issues" not in self.header
                or set(self.buffers) != set(_NATIVE_DTYPES)):
            raise ValueError("complete native observation V1 schema required")
        flat = _native_buffers(SimpleNamespace(**{name:array.reshape(-1) for name,array in self.buffers.items()}))
        count = _reshape_history(flat)
        if any(self.buffers[name].shape != value.shape for name,value in flat.items()):
            raise ValueError("native observation buffer shapes differ from declared schema")
        _native_issues(self.header["issues"], count)
        for group, key in (("account", "account_ids"), ("wallet", "wallet_keys"),
                           ("position", "position_keys"), ("price", "price_keys")):
            offsets, values = flat[group+"_offsets"], flat[key]
            for low,high in zip(offsets[:-1], offsets[1:], strict=True):
                rows = values[int(low):int(high)]
                if len(np.unique(rows, axis=0)) != len(rows):
                    raise ValueError("duplicate native observation keys within a snapshot")
        return count

    def __reduce__(self):
        return (_restore_history, (dict(self.buffers), _pickle_header(self.header)))


def _restore_history(buffers, header):
    return FinancialObservationHistory(buffers=buffers, header=header)


def financial_observation_identity(history, execution_identity):
    """Bind the immutable history to its originating execution without copying arrays."""
    if type(history) is not FinancialObservationHistory:
        raise TypeError("exact immutable financial observation history required")
    buffers = sorted(history.buffers.items())
    descriptor = {
        "schema": "quantbt.financial.observation_binding.v1",
        "execution": execution_identity,
        "header": dict(history.header),
        "buffers": [(name, value.dtype.str, value.shape) for name, value in buffers],
    }
    digest = sha256(canonical_json(descriptor).encode("utf-8"))
    for _, value in buffers:
        digest.update(memoryview(value.reshape(-1).view(np.uint8)))
    return digest.hexdigest()
