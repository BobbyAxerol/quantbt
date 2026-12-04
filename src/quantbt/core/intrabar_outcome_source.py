"""Immutable native intrabar facts; no reconstructed fills or mutable headers."""
from dataclasses import dataclass, field
import hashlib
import json
import math
from types import SimpleNamespace

import numpy as np

from .outcome_source import OutcomeInvalid, completed_paths_identity


def fill_identity(frame):
    names = ("bar_index", "sequence", "side", "qty", "price", "fee", "reason",
             "ambiguity_flag", "same_bar_policy_id", "campaign_id", "target_index")
    values = {name: frame[name].tolist() for name in names if name in frame}
    if len(frame) and not set(names[:7]) <= set(values):
        raise OutcomeInvalid("intrabar executed fill columns are incomplete")
    return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True, slots=True, kw_only=True)
class IntrabarOutcomeSourceV1:
    currency: str
    symbols: tuple[str, ...]
    opening_ns: int
    closing_ns: int
    bar_count: int
    initial_equity: float
    terminal_equity: float
    terminal_position: float
    terminal_unrealized: float
    total_realized: float
    total_fee: float
    total_funding: float
    total_account_adjustment: float
    fill_count: int
    event_count: int
    retained_rows: int
    dropped_rows: int
    invalid: bool
    integer_data: bytes
    financial_data: bytes
    paths_identity: str
    fills_identity: str
    market_signature: str
    request_fingerprint: str
    terminal_fingerprint: str
    clock_policy: str
    liquidated: bool
    producer: str = "native_intrabar_v1"
    version: str = "quantbt.intrabar.executed_outcomes.v1"
    result_identity: str = field(init=False)

    def __post_init__(self):
        if self.version != "quantbt.intrabar.executed_outcomes.v1" or self.producer != "native_intrabar_v1":
            raise OutcomeInvalid("unsupported intrabar executed-outcome source")
        if (type(self.symbols) is not tuple or len(self.symbols) != 1 or
                not isinstance(self.symbols[0], str) or not self.symbols[0]):
            raise OutcomeInvalid("one immutable intrabar executed symbol required")
        for name in ("currency", "paths_identity", "fills_identity", "market_signature", "request_fingerprint", "terminal_fingerprint", "clock_policy"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise OutcomeInvalid("explicit intrabar source " + name + " required")
        for name in ("opening_ns", "closing_ns", "bar_count", "fill_count", "event_count", "retained_rows", "dropped_rows"):
            value = getattr(self, name)
            if type(value) is not int or (name not in {"opening_ns", "closing_ns"} and value < 0):
                raise OutcomeInvalid("exact intrabar source integer required: " + name)
        if self.bar_count < 1 or self.closing_ns < self.opening_ns or self.retained_rows+self.dropped_rows != self.event_count:
            raise OutcomeInvalid("intrabar source horizon or row coverage mismatch")
        for name in ("initial_equity", "terminal_equity", "terminal_position", "terminal_unrealized",
                     "total_realized", "total_fee", "total_funding", "total_account_adjustment"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
                raise OutcomeInvalid("finite intrabar source amount required: " + name)
        if self.initial_equity <= 0 or type(self.invalid) is not bool or type(self.liquidated) is not bool:
            raise OutcomeInvalid("invalid intrabar source opening/disposition")
        if (type(self.integer_data) is not bytes or type(self.financial_data) is not bytes or
                len(self.integer_data) != self.retained_rows*4*8 or len(self.financial_data) != self.retained_rows*6*8):
            raise OutcomeInvalid("exact immutable intrabar fact buffers required")
        if not np.isfinite(self.financial_rows()).all():
            raise OutcomeInvalid("intrabar native facts contain nonfinite observations")
        descriptor = self.to_metadata()
        object.__setattr__(self, "result_identity", hashlib.sha256(json.dumps(
            descriptor, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest())

    def integer_rows(self):
        return np.frombuffer(self.integer_data, dtype="<i8").reshape(self.retained_rows, 4)

    def financial_rows(self):
        return np.frombuffer(self.financial_data, dtype="<f8").reshape(self.retained_rows, 6)

    def to_metadata(self):
        descriptor = {name: getattr(self, name) for name in self.__dataclass_fields__
            if name not in {"integer_data", "financial_data", "result_identity"}}
        descriptor["symbols"] = list(self.symbols)
        descriptor["integer_data_sha256"] = hashlib.sha256(self.integer_data).hexdigest()
        descriptor["financial_data_sha256"] = hashlib.sha256(self.financial_data).hexdigest()
        descriptor["fact_bytes"] = len(self.integer_data)+len(self.financial_data)
        if hasattr(self, "result_identity"):
            descriptor["result_identity"] = self.result_identity
        return descriptor


def build_intrabar_outcome_source(*, payload, result, tape, account):
    header = payload.get("executed_outcome_facts_v1")
    if header is None:
        return None
    fields = {"schema", "initial_equity", "terminal_equity", "terminal_position", "terminal_unrealized",
        "total_realized", "total_fee", "total_funding", "total_account_adjustment", "fill_count",
        "event_count", "retained_rows", "dropped_rows", "invalid"}
    if not isinstance(header, dict) or set(header) != fields or header["schema"] != "quantbt.intrabar.executed_outcomes.v1":
        raise OutcomeInvalid("exact native intrabar fact header required")
    if payload.get("output_profile") != "audit":
        raise OutcomeInvalid("intrabar outcome facts require audit output")
    integer = np.asarray(payload["executed_outcome_i64"])
    financial = np.asarray(payload["executed_outcome_f64"])
    rows = header["retained_rows"]
    if (integer.dtype != np.dtype("int64") or financial.dtype != np.dtype("float64") or
            integer.shape != (rows, 4) or financial.shape != (rows, 6)):
        raise OutcomeInvalid("native intrabar fact dtype/shape mismatch; no implicit casting")
    view = SimpleNamespace(equity=result.equity, positions=result.position.to_frame(), fees=result.fees, funding=result.funding)
    return IntrabarOutcomeSourceV1(currency=account.base_currency, symbols=tuple(tape.symbols),
        opening_ns=int(tape.timestamps_ns[0]), closing_ns=int(tape.timestamps_ns[-1]), bar_count=tape.n_bars,
        **{key: value for key, value in header.items() if key != "schema"},
        integer_data=np.ascontiguousarray(integer, dtype="<i8").tobytes(),
        financial_data=np.ascontiguousarray(financial, dtype="<f8").tobytes(),
        paths_identity=completed_paths_identity(view, tuple(tape.symbols)),
        fills_identity=fill_identity(result.fills_report), market_signature=tape.signature,
        request_fingerprint=payload["request_fingerprint"], terminal_fingerprint=payload["terminal_fingerprint"],
        clock_policy=("chronological_path_v1:" if payload.get("risk_order_policy") == "chronological_path_v1" else "")
            +"modeled_bar_label_"+tape.bar_timestamp_semantics, liquidated=bool(payload["liquidated"]))
