"""Immutable binding to already committed linear-account facts, not fills to match."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math
import struct

import numpy as np

from ..verification.canonical_trace_v2 import (
    CanonicalTraceV2, TraceFieldToleranceV2, TraceTolerancePolicyV2,
)


class OutcomeUnavailable(LookupError):
    """The requested population is not supported by retained authority."""


class OutcomeInvalid(ValueError):
    """Retained source facts conflict with their admitted result binding."""


_EXACT = TraceFieldToleranceV2("exact")
_EXACT_TRACE = TraceTolerancePolicyV2("executed-outcome-source-exact-v1", _EXACT, _EXACT, _EXACT, _EXACT)


def exact_trace_identity(trace):
    if type(trace) is not CanonicalTraceV2:
        raise OutcomeInvalid("executed outcomes require exact CanonicalTraceV2")
    return hashlib.sha256(trace.canonical_bytes(_EXACT_TRACE)).hexdigest()


def completed_paths_identity(result, symbols):
    index = result.equity.index
    if getattr(index, "tz", None) is None or len(index) == 0:
        raise OutcomeInvalid("executed-outcome account needs a nonempty timezone-aware calendar")
    clock = np.ascontiguousarray(index.as_unit("ns").asi8, dtype="<i8")
    columns = tuple("Position_" + symbol for symbol in symbols)
    if tuple(result.positions.columns) != columns:
        raise OutcomeInvalid("completed position columns differ from executed symbols")
    digest = hashlib.sha256(b"quantbt.executed-outcome-paths.v1")
    digest.update(struct.pack("<QQ", len(index), len(symbols)))
    digest.update(clock.tobytes())
    for values in (result.equity, result.positions, result.fees, result.funding):
        if not values.index.equals(index):
            raise OutcomeInvalid("completed financial paths use different calendars")
        array = np.ascontiguousarray(values.to_numpy(dtype=np.float64), dtype="<f8")
        if not np.isfinite(array).all():
            raise OutcomeInvalid("completed executed-outcome paths must be finite")
        digest.update(array.tobytes())
    return digest.hexdigest()


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutedOutcomeSourceV1:
    currency: str
    symbols: tuple[str, ...]
    opening_ns: int
    closing_ns: int
    bar_count: int
    initial_cash: float
    terminal_cash: float
    terminal_equity: float
    terminal_realized_pnl: float
    total_fee: float
    total_funding: float
    terminal_positions: tuple[float, ...]
    accepted_fill_count: int
    accepted_funding_count: int
    liquidation_fill_count: int
    trace_rows: int
    trace_exact_identity: str
    trace_fingerprint: str
    account_fingerprint: str
    paths_identity: str
    market_signature: str
    profile: str = "audit"
    producer: str = "native_fill_replay_v2"
    version: str = "quantbt.executed-outcomes.source.v1"
    # Optional for historical archives. Required to resolve interleaved
    # account-level rounding on new multi-symbol FillReplay recordings.
    linear_contract_sizes: tuple[float, ...] = ()
    result_identity: str = field(init=False)

    def __post_init__(self):
        if (self.version, self.producer, self.profile) != (
                "quantbt.executed-outcomes.source.v1", "native_fill_replay_v2", "audit"):
            raise OutcomeInvalid("unsupported executed-outcome source/version/profile")
        for name in ("currency", "trace_exact_identity", "trace_fingerprint", "account_fingerprint", "paths_identity", "market_signature"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise OutcomeInvalid("explicit source " + name + " required")
        if (not isinstance(self.symbols, tuple) or not self.symbols or len(set(self.symbols)) != len(self.symbols)
                or any(not isinstance(symbol, str) or not symbol for symbol in self.symbols)):
            raise OutcomeInvalid("unique immutable executed symbols required")
        for name in ("opening_ns", "closing_ns", "bar_count", "accepted_fill_count", "accepted_funding_count", "liquidation_fill_count", "trace_rows"):
            value = getattr(self, name)
            if type(value) is not int or (name not in {"opening_ns", "closing_ns"} and value < 0):
                raise OutcomeInvalid("exact source integer " + name + " required")
        if self.bar_count < 1 or self.closing_ns < self.opening_ns:
            raise OutcomeInvalid("invalid executed-outcome horizon")
        for name in ("initial_cash", "terminal_cash", "terminal_equity", "terminal_realized_pnl", "total_fee", "total_funding"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise OutcomeInvalid("finite source " + name + " required")
        if self.initial_cash <= 0:
            raise OutcomeInvalid("positive executed opening cash required")
        if (not isinstance(self.terminal_positions, tuple) or len(self.terminal_positions) != len(self.symbols)
                or any(isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) for value in self.terminal_positions)):
            raise OutcomeInvalid("finite immutable terminal inventory required")
        if not isinstance(self.linear_contract_sizes, tuple) or (self.linear_contract_sizes and (
                len(self.linear_contract_sizes) != len(self.symbols) or
                any(type(x) is not float or not math.isfinite(x) or x <= 0 for x in self.linear_contract_sizes))):
            raise OutcomeInvalid("positive contract sizes for the complete symbol axis required")
        data = {name: getattr(self, name) for name in self.__dataclass_fields__ if name != "result_identity"}
        if not self.linear_contract_sizes:
            del data["linear_contract_sizes"]
        object.__setattr__(self, "result_identity", hashlib.sha256(
            json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest())

    def to_metadata(self):
        metadata = asdict(self)
        metadata["symbols"] = list(self.symbols)
        metadata["terminal_positions"] = list(self.terminal_positions)
        if self.linear_contract_sizes:
            metadata["linear_contract_sizes"] = list(self.linear_contract_sizes)
        else:
            del metadata["linear_contract_sizes"]
        return metadata

    @classmethod
    def from_metadata(cls, metadata):
        expected = set(cls.__dataclass_fields__)
        if not isinstance(metadata, dict) or set(metadata) not in (expected, expected - {"linear_contract_sizes"}):
            raise OutcomeInvalid("executed-outcome metadata must preserve every field and reject unknowns")
        values = dict(metadata)
        identity = values.pop("result_identity")
        for name in ("symbols", "terminal_positions"):
            if not isinstance(values[name], list):
                raise OutcomeInvalid("executed-outcome JSON arrays required")
            values[name] = tuple(values[name])
        if "linear_contract_sizes" in values:
            sizes = values["linear_contract_sizes"]
            if not isinstance(sizes, list) or not sizes:
                raise OutcomeInvalid("contract sizes must be a nonempty JSON array")
            values["linear_contract_sizes"] = tuple(sizes)
        source = cls(**values)
        if source.result_identity != identity:
            raise OutcomeInvalid("executed-outcome source identity mismatch")
        return source


def build_fill_replay_outcome_source(*, result, tape, account, sizes=()):
    """Bind the actual native result; compact/score do not manufacture a ledger."""
    if result.profile != "audit" or result.canonical_trace is None:
        return None
    score = result.score
    for name in ("accepted_fill_count", "accepted_funding_count"):
        if type(score[name]) is not int:
            raise OutcomeInvalid("native executed-outcome counter is not an exact integer: " + name)
    return ExecutedOutcomeSourceV1(currency=account.base_currency, symbols=tuple(tape.symbols),
        linear_contract_sizes=sizes,
        opening_ns=int(tape.timestamps_ns[0]), closing_ns=int(tape.timestamps_ns[-1]), bar_count=tape.n_bars,
        initial_cash=float(account.initial_capital), terminal_cash=float(score["final_cash"]),
        terminal_equity=float(score["final_equity"]), terminal_realized_pnl=float(score["total_realized_pnl"]),
        total_fee=float(score["total_fees"]), total_funding=float(score["total_funding"]),
        terminal_positions=tuple(map(float, result.positions.iloc[-1].to_numpy())),
        accepted_fill_count=score["accepted_fill_count"], accepted_funding_count=score["accepted_funding_count"],
        liquidation_fill_count=sum(row.event_kind.value == 17 for row in result.canonical_trace.rows),
        trace_rows=len(result.canonical_trace.rows), trace_exact_identity=exact_trace_identity(result.canonical_trace),
        trace_fingerprint=str(score["trace_fingerprint"]), account_fingerprint=str(score["account_fingerprint"]),
        paths_identity=completed_paths_identity(result, tuple(tape.symbols)), market_signature=tape.signature)
