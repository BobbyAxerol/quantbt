"""Explicit bounded audit inputs, not capture, execution or outcome production."""
from __future__ import annotations

from dataclasses import dataclass, field, fields

from .financial_replay import FinancialReplayRequest

__all__ = ["FinancialAuditPlanV1", "FinancialAuditedReplayRequestV2", "CAPABILITY"]

CAPABILITY = "financial_outcome_audit_v1"
_I64_MIN, _I64_MAX = -(1 << 63), (1 << 63) - 1
_U64_MAX = (1 << 64) - 1
_ROW_CAPS = (
    "maximum_operations", "maximum_cash_postings", "maximum_position_postings",
    "maximum_state_cells", "maximum_auxiliary_rows",
)


def _integer(value: object, name: str, minimum: int, maximum: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an exact Python int")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be in [{minimum}, {maximum}]")


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialAuditPlanV1:
    """Positive capture caps and bounded pages; excess is failure, not truncation.

    Operation rows include recursive correction replacements. State cells use
    the account audit budget's posting/resource accounting. Auxiliary rows bound
    carry dependencies and execution-report links separately. These are caller
    budgets, not source estimates or evidence of complete native capture.
    """

    opening_at: int
    maximum_operations: int
    maximum_cash_postings: int
    maximum_position_postings: int
    maximum_state_cells: int
    maximum_auxiliary_rows: int
    page_rows: int = 64
    maximum_page_cells: int = 4096
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        """Recheck exact types, bounds and version after construction or transport."""
        if type(self) is not FinancialAuditPlanV1:
            raise TypeError("audit_plan must be exact FinancialAuditPlanV1")
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("audit plan schema_version must be 1")
        _integer(self.opening_at, "opening_at", _I64_MIN, _I64_MAX)
        for name in _ROW_CAPS:
            _integer(getattr(self, name), name, 1, _U64_MAX)
        _integer(self.page_rows, "page_rows", 1, 64)
        _integer(self.maximum_page_cells, "maximum_page_cells", 1, 4096)

    def validate_horizon(self, as_of: int) -> None:
        self.validate()
        _integer(as_of, "as_of", _I64_MIN, _I64_MAX)
        if self.opening_at > as_of:
            raise ValueError("opening_at must not exceed request.as_of")

    def __reduce__(self):
        self.validate()
        return (_restore_plan, ({item.name: getattr(self, item.name)
                                 for item in fields(self) if item.init},))


@dataclass(frozen=True, slots=True, kw_only=True, init=False)
class FinancialAuditedReplayRequestV2(FinancialReplayRequest):
    """Opt-in complete retained-fact audit, keeping the legacy V1 shape intact.

    Callers must explicitly select audit retention. This request does not imply
    account success, a complete request horizon or completed economic actions.
    Old native readers must reject it through the required audit capability.
    """

    audit_plan: FinancialAuditPlanV1
    schema_version: int = field(default=2, init=False)

    def __init__(self, *, audit_plan: FinancialAuditPlanV1, **financial: object) -> None:
        # A generated subclass init would keep the legacy positional arguments.
        FinancialReplayRequest.__init__(self, **financial)
        object.__setattr__(self, "audit_plan", audit_plan)
        object.__setattr__(self, "schema_version", 2)
        self.validate()

    def validate(self) -> None:
        if type(self) is not FinancialAuditedReplayRequestV2:
            raise TypeError("audit request must be exact FinancialAuditedReplayRequestV2")
        if type(self.schema_version) is not int or self.schema_version != 2:
            raise ValueError("audited request schema_version must be 2")
        if type(self.audit_plan) is not FinancialAuditPlanV1:
            raise TypeError("audit_plan must be exact FinancialAuditPlanV1")
        self.audit_plan.validate_horizon(self.as_of)
        if type(self.retention) is not str or self.retention != "audit":
            raise ValueError("explicit complete audit requires retention='audit'")

    @classmethod
    def from_financial(cls, financial: FinancialReplayRequest, *,
                       audit_plan: FinancialAuditPlanV1) -> FinancialAuditedReplayRequestV2:
        """Reuse immutable components by reference; never upgrade score retention."""
        if cls is not FinancialAuditedReplayRequestV2:
            raise TypeError("audit request subclasses are unsupported")
        if type(financial) is not FinancialReplayRequest:
            raise TypeError("from_financial requires exact FinancialReplayRequest")
        if type(financial.schema_version) is not int or financial.schema_version != 1:
            raise ValueError("from_financial requires legacy schema_version=1")
        values = {item.name: getattr(financial, item.name)
                  for item in fields(FinancialReplayRequest) if item.init}
        return cls(**values, audit_plan=audit_plan)

    def __reduce__(self):
        self.validate()
        return (_restore_request, ({item.name: getattr(self, item.name)
                                    for item in fields(self) if item.init},))


def _restore_plan(values):
    return FinancialAuditPlanV1(**values)


def _restore_request(values):
    return FinancialAuditedReplayRequestV2(**values)


def required_capabilities(request: FinancialReplayRequest) -> tuple[str, ...]:
    """Validate explicit V2 ingress before loading native or mutating an owner."""
    if not isinstance(request, FinancialAuditedReplayRequestV2):
        if hasattr(request, "audit_plan"):
            raise TypeError("reserved audit_plan requires exact FinancialAuditedReplayRequestV2")
        return ()
    from .financial_transport import _component_contracts, _root, _validate_tree

    _root(request, FinancialAuditedReplayRequestV2, "financial")
    _validate_tree(request, FinancialAuditedReplayRequestV2, "financial",
                   _component_contracts(), set(), set())
    request.validate()
    return (CAPABILITY,)
