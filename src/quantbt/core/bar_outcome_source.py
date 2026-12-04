"""Immutable full-result binding for Python/reference/Numba committed facts."""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import math

import numpy as np

from .event_outcome_source import event_calendar, event_fills_identity
from .intrabar_outcome_source import fill_identity
from .outcome_source import OutcomeInvalid, OutcomeUnavailable, completed_paths_identity


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def bar_fills_identity(result, family):
    return event_fills_identity(result) if family == "event" else fill_identity(result.metadata["fills_report"])


def bar_closes_identity(result):
    if (tuple(result.closes.columns) != tuple("Close_" + s for s in result.symbols)
            or not result.closes.index.equals(result.equity.index)):
        raise OutcomeInvalid("bar closes calendar/symbol mismatch")
    values = np.ascontiguousarray(result.closes.to_numpy(dtype=float), dtype="<f8")
    if not np.isfinite(values).all() or (values <= 0).any():
        raise OutcomeInvalid("positive finite full bar closes required")
    return hashlib.sha256(values.tobytes()).hexdigest()


@dataclass(frozen=True, slots=True, kw_only=True)
class BarOutcomeSourceV1:
    family: str
    backend: str
    currency: str
    symbols: tuple
    calendar_ns: tuple
    multipliers: tuple
    rows: tuple
    dropped_rows: int
    fill_count: int
    initial_equity: float
    terminal_equity: float
    paths_identity: str
    fills_identity: str
    closes_identity: str
    policy_identity: str
    terminal_unrealized: tuple
    liquidated: bool
    producer: str = "committed_bar_accounting_v1"
    schema: str = "quantbt.bar-executed-outcomes.source.v1"
    result_identity: str = field(init=False)

    def __post_init__(self):
        ordinary=(self.producer=="committed_bar_accounting_v1" and (self.family,self.backend) in
            {("event", "python"), ("event", "nautilus"), ("intrabar", "reference"), ("intrabar", "numba")})
        actual_native=(self.producer in ('native_fullsession_closeout_v1','native_fullsession_capacity_closeout_v2')
                       and (self.family,self.backend)==('event','rust'))
        if (not (ordinary or actual_native) or self.schema != "quantbt.bar-executed-outcomes.source.v1"):
            raise OutcomeInvalid("unsupported committed bar source contract")
        if (type(self.symbols) is not tuple or not self.symbols or len(set(self.symbols)) != len(self.symbols)
                or any(type(s) is not str or not s for s in self.symbols) or type(self.currency) is not str or not self.currency):
            raise OutcomeInvalid("immutable bar symbols and explicit currency required")
        if (type(self.calendar_ns) is not tuple or not self.calendar_ns or any(type(v) is not int for v in self.calendar_ns)
                or any(a >= b for a, b in zip(self.calendar_ns, self.calendar_ns[1:]))):
            raise OutcomeInvalid("full strictly increasing bar calendar required")
        for name in ("multipliers", "terminal_unrealized"):
            values = getattr(self, name)
            if type(values) is not tuple or len(values) != len(self.symbols) or any(type(v) not in (float, int) or not math.isfinite(v) for v in values):
                raise OutcomeInvalid("finite immutable per-symbol bar " + name + " required")
        if (any(v <= 0 for v in self.multipliers) or type(self.liquidated) is not bool
                or type(self.fill_count) is not int or self.fill_count < 0 or type(self.dropped_rows) is not int or self.dropped_rows < 0):
            raise OutcomeInvalid("invalid bar amounts or coverage counters")
        if (type(self.rows) is not tuple or len(self.rows) > 16384 or any(type(row) is not tuple or len(row) != 13 for row in self.rows)):
            raise OutcomeInvalid("bounded immutable complete bar facts required")
        for row in self.rows:
            bar, kind, symbol, *amounts, index, reason = row
            if (type(bar) is not int or not 0 <= bar < self.bar_count or type(symbol) is not int
                    or kind not in ("fill", "funding", "adjustment", "termination") or type(index) is not int
                    or type(reason) is not str or any(type(v) not in (float, int) or not math.isfinite(v) for v in amounts)):
                raise OutcomeInvalid("exact finite bar fact fields required")
        for name in ("paths_identity", "fills_identity", "closes_identity", "policy_identity"):
            value = getattr(self, name)
            if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise OutcomeInvalid("exact bar SHA256 " + name + " required")
        if type(self.initial_equity) not in (int, float) or not math.isfinite(self.initial_equity) or self.initial_equity <= 0:
            raise OutcomeInvalid("positive finite observed bar opening equity required")
        if type(self.terminal_equity) not in (int, float) or not math.isfinite(self.terminal_equity):
            raise OutcomeInvalid("finite observed terminal bar equity required")
        object.__setattr__(self, "result_identity", digest(self._payload()))

    @property
    def bar_count(self):
        return len(self.calendar_ns)

    @property
    def opening_ns(self):
        return self.calendar_ns[0]

    @property
    def closing_ns(self):
        return self.calendar_ns[-1]

    def _payload(self):
        return {name: getattr(self, name) for name in self.__dataclass_fields__ if name != "result_identity"}

    def to_metadata(self):
        self.validate()
        data = asdict(self)
        data.pop("rows")
        data.pop("calendar_ns")
        data.update(fact_rows=len(self.rows), facts_sha256=digest(self.rows), calendar_sha256=digest(self.calendar_ns),
                    cost_basis="linear_weighted_average_committed_fills_v1")
        return data

    def validate(self):
        if type(self) is not BarOutcomeSourceV1 or self.result_identity != digest(self._payload()):
            raise OutcomeInvalid("committed bar source identity mismatch")


def bind_bar_outcome_source(result, *, journal, family, backend, currency, policy, observed_terminal_unrealized=None,
                            producer='committed_bar_accounting_v1'):
    if journal.dropped_rows:
        result.metadata["executed_outcome_unavailable_reason"] = "committed bar outcome journal is truncated"
    source = BarOutcomeSourceV1(family=family, backend=backend, currency=currency,producer=producer,
        symbols=tuple(result.symbols), calendar_ns=event_calendar(result), multipliers=journal.multipliers,
        rows=tuple(journal.rows), dropped_rows=journal.dropped_rows, fill_count=journal.fill_count,
        initial_equity=float(result.initial_capital), terminal_equity=float(result.equity.iloc[-1]),
        paths_identity=completed_paths_identity(result, tuple(result.symbols)), fills_identity=bar_fills_identity(result, family),
        closes_identity=bar_closes_identity(result), policy_identity=digest(policy),
        terminal_unrealized=journal.unrealized(result.closes.iloc[-1].to_numpy()) if observed_terminal_unrealized is None
            else tuple(observed_terminal_unrealized), liquidated=bool(result.liquidated))
    result.metadata.update(executed_outcome_source_v1=source, bar_outcome_policy_v1=policy,
        committed_bar_outcomes_v1=source.to_metadata())
    return source
