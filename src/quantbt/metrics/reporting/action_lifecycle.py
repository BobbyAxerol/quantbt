"""Explicit asynchronous completion authority; never inferred from inventory."""

from dataclasses import asdict, dataclass, fields
import math

from .ledger_inputs import ActionRoster


@dataclass(frozen=True, kw_only=True)
class ActionCompletionV1:
    action_id: str
    source_identity: str
    request_identity: str
    result_identity: str
    observed_at_ns: int
    available_at_ns: int
    membership_complete: bool
    status: str
    pending_obligation_ids: tuple[str, ...] = ()
    terminal_at_ns: int | None = None
    terminal_sequence: int | None = None
    completion_witness: str | None = None
    open_unrealized_pnl: float | None = None
    valuation_witness: str | None = None
    schema: str = "quantbt.action-completion.v1"

    def __post_init__(self):
        if self.schema != "quantbt.action-completion.v1":
            raise ValueError("unsupported action completion schema")
        for name in ("action_id", "source_identity", "request_identity", "result_identity"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise ValueError("explicit action completion " + name + " required")
        for name in ("observed_at_ns", "available_at_ns", "terminal_at_ns", "terminal_sequence"):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or name == "terminal_sequence" and value < 0):
                raise ValueError("integer action completion " + name + " required")
        if self.observed_at_ns is None or self.available_at_ns is None:
            raise ValueError("action completion observation and availability required")
        if self.available_at_ns > self.observed_at_ns:
            raise ValueError("future action completion is not observable")
        if type(self.membership_complete) is not bool or self.status not in {"open", "closed"}:
            raise ValueError("explicit membership completeness and open/closed status required")
        if not isinstance(self.pending_obligation_ids, (list, tuple)):
            raise ValueError("pending obligation sequence required")
        object.__setattr__(self, "pending_obligation_ids", tuple(self.pending_obligation_ids))
        if (any(not isinstance(value, str) or not value.strip() for value in self.pending_obligation_ids)
                or len(set(self.pending_obligation_ids)) != len(self.pending_obligation_ids)):
            raise ValueError("unique pending obligation identities required")
        if self.open_unrealized_pnl is not None:
            if (type(self.open_unrealized_pnl) not in (int, float) or not math.isfinite(self.open_unrealized_pnl)
                    or not isinstance(self.valuation_witness, str) or not self.valuation_witness.strip()):
                raise ValueError("finite whole-action unrealized PnL and valuation witness required")
        elif self.valuation_witness is not None:
            raise ValueError("valuation witness requires recorded whole-action unrealized PnL")
        if self.status == "closed":
            if not self.membership_complete or self.pending_obligation_ids:
                raise ValueError("closed action requires complete membership and no pending obligations")
            if (self.terminal_at_ns is None or self.terminal_sequence is None
                    or not isinstance(self.completion_witness, str) or not self.completion_witness.strip()):
                raise ValueError("closed action requires explicit terminal boundary and completion witness")
            if self.terminal_at_ns > self.available_at_ns:
                raise ValueError("action completion precedes its economic terminal boundary")
            if self.open_unrealized_pnl is not None:
                raise ValueError("closed action cannot retain an open valuation")
        elif any(value is not None for value in (self.terminal_at_ns, self.terminal_sequence, self.completion_witness)):
            raise ValueError("open action cannot claim terminal completion")

    def to_metadata(self):
        result = asdict(self)
        result["pending_obligation_ids"] = list(self.pending_obligation_ids)
        return result

    @classmethod
    def from_metadata(cls, metadata):
        if not isinstance(metadata, dict) or set(metadata) != {field.name for field in fields(cls)}:
            raise ValueError("full versioned action completion metadata required")
        if not isinstance(metadata["pending_obligation_ids"], (list, tuple)):
            raise ValueError("pending obligation sequence required")
        return cls(**metadata)


@dataclass(frozen=True, kw_only=True)
class ActionRosterV2(ActionRoster):
    completion: ActionCompletionV1
    schema: str = "quantbt.action-roster.v2"

    def __post_init__(self):
        if not isinstance(self.outcome_ids, (list, tuple)):
            raise ValueError("action member sequence required")
        super().__post_init__()
        if not self.allocation_witness.strip() or any(not name.strip() for name in self.outcome_ids):
            raise ValueError("nonblank action members and allocation witness required")
        if self.schema != "quantbt.action-roster.v2" or type(self.completion) is not ActionCompletionV1:
            raise ValueError("versioned typed action completion required")
        if self.completion.action_id != self.action_id:
            raise ValueError("action completion belongs to a different roster")

    def validate_observation(self, records, coverage, valuation_time_ns):
        completion = self.completion
        if completion.result_identity != coverage.result_identity:
            raise ValueError("action completion belongs to a different result")
        if valuation_time_ns is None or completion.observed_at_ns != valuation_time_ns:
            raise ValueError("action completion requires the exact ledger observation cutoff")
        if completion.status == "closed":
            members = [records[name] for name in self.outcome_ids if name in records]
            if any(row.closed_at_ns is None or row.closed_at_ns > completion.terminal_at_ns for row in members):
                raise ValueError("action completion precedes an open or later-closing obligation")

    def to_metadata(self):
        result = asdict(self)
        result["outcome_ids"] = list(self.outcome_ids)
        result["completion"] = self.completion.to_metadata()
        return result

    @classmethod
    def from_metadata(cls, metadata):
        if not isinstance(metadata, dict) or set(metadata) != {field.name for field in fields(cls)}:
            raise ValueError("full versioned action roster metadata required")
        if not isinstance(metadata["outcome_ids"], (list, tuple)):
            raise ValueError("action member sequence required")
        return cls(**{**metadata, "completion": ActionCompletionV1.from_metadata(metadata["completion"])})
