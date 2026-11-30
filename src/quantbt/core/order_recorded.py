"""Immutable source facts lowered to the existing native report authority.

Quantity notices never synthesize financial operations. Correction authorization
is asserted by the caller; this adapter does not authenticate an external venue.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .financial_replay import FinancialOperation
from .order_execution import _choice, _event, _integer, _I64_MAX

__all__ = ["OrderExecutionRecordedReport", "OrderExecutionRecordedRestatementV2",
           "OrderExecutionRecordedCorrectionGroupV1", "OrderExecutionRecordedCorrectionMemberV1",
           "OrderExecutionRecordedCorrectionBatchV1", "OrderExecutionRecordedCorrectionLegV1"]


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionRecordedReport:
    """One actual report with explicit clocks, identity and financial fact.

    Cumulative increases require the actual incremental operation. Identical
    logical retries retain report and operation identity. A correction
    references the prior report and an explicit correction operation.
    Native authority verifies amount, revision, terminal state and accounting.
    """

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    order_id: int
    report_id: int
    order_revision_id: int
    mode: Literal["incremental", "cumulative"]
    quantity_lots: int
    report_revision: int = 0
    fill_id: int | None = None
    price_ticks: int | None = None
    cumulative_sequence: int | None = None
    previous_report_id: int | None = None
    operation: FinancialOperation | None = None
    microstep: int = 0
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        _event(self)
        _integer(self.order_id, "order_id", high=_I64_MAX)
        for name in ("report_id", "order_revision_id"):
            _integer(getattr(self, name), name)
        _integer(self.report_revision, "report_revision", high=(1 << 32) - 1)
        _choice(self.mode, "mode", ("incremental", "cumulative"))
        _integer(self.quantity_lots, "quantity_lots", high=_I64_MAX)
        if self.operation is not None and type(self.operation) is not FinancialOperation:
            raise TypeError("operation must be an exact FinancialOperation")
        if self.mode == "incremental":
            _integer(self.fill_id, "fill_id")
            _integer(self.price_ticks, "price_ticks", 1, _I64_MAX)
            if self.cumulative_sequence is not None:
                raise ValueError("incremental report cannot contain cumulative_sequence")
            if self.report_revision == 0 and self.quantity_lots == 0:
                raise ValueError("original incremental quantity_lots must be positive")
        else:
            _integer(self.cumulative_sequence, "cumulative_sequence")
            if self.fill_id is not None or self.price_ticks is not None:
                raise ValueError("cumulative report cannot contain fill_id/price_ticks")
        if self.report_revision:
            _integer(self.previous_report_id, "previous_report_id")
            if self.operation is None or self.operation.kind != "correction":
                raise ValueError("report correction requires an explicit financial correction")
        elif self.previous_report_id is not None:
            raise ValueError("original report cannot contain previous_report_id")
        elif self.operation is not None and self.operation.kind not in ("spot_fill", "position_fill"):
            raise ValueError("original report requires an actual spot_fill or position_fill")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionRecordedRestatementV2(OrderExecutionRecordedReport):
    """Replace one cumulative fill while preserving the later actual fills.

    The source names the last committed quantity-bearing report and declares
    the new total through that report. The native owner checks the amount
    against the revised fill and keeps every earlier receipt unchanged.
    """

    through_report_id: int
    through_quantity_lots: int
    schema_version: int = field(default=2, init=False)

    def __post_init__(self) -> None:
        OrderExecutionRecordedReport.__post_init__(self)
        if self.mode != "cumulative" or self.report_revision == 0:
            raise ValueError("restatement requires an authorized cumulative correction")
        _integer(self.through_report_id, "through_report_id")
        _integer(self.through_quantity_lots, "through_quantity_lots", high=_I64_MAX)
        if self.through_report_id in (self.previous_report_id, self.report_id):
            raise ValueError("restatement requires a distinct downstream report")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionRecordedCorrectionMemberV1:
    order_id: int
    report_id: int
    order_revision_id: int
    report_revision: int
    previous_report_id: int
    economic_at: int
    cumulative_sequence: int
    quantity_lots: int
    operation: FinancialOperation

    def __post_init__(self) -> None:
        _integer(self.order_id, "order_id", high=_I64_MAX)
        for name in ("report_id", "order_revision_id", "previous_report_id", "cumulative_sequence"):
            _integer(getattr(self, name), name)
        _integer(self.report_revision, "report_revision", 1, (1 << 32) - 1)
        _integer(self.economic_at, "economic_at", -(1 << 63), _I64_MAX)
        _integer(self.quantity_lots, "quantity_lots", high=_I64_MAX)
        if type(self.operation) is not FinancialOperation or self.operation.kind != "correction":
            raise ValueError("recorded correction member requires an explicit financial correction")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionRecordedCorrectionGroupV1:
    """One source receipt for several cumulative fill corrections on one order."""

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    through_report_id: int
    through_quantity_lots: int
    members: tuple[OrderExecutionRecordedCorrectionMemberV1, ...]
    microstep: int = 0
    mode: Literal["cumulative"] = field(default="cumulative", init=False)
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        _event(self)
        _integer(self.through_report_id, "through_report_id")
        _integer(self.through_quantity_lots, "through_quantity_lots", high=_I64_MAX)
        if (type(self.members) is not tuple or not 2 <= len(self.members) <= 4096
                or any(type(row) is not OrderExecutionRecordedCorrectionMemberV1 for row in self.members)):
            raise ValueError("recorded correction group requires two or more exact immutable members")
        if (any(row.order_id != self.members[0].order_id for row in self.members)
                or any(left.cumulative_sequence >= right.cumulative_sequence
                       for left, right in zip(self.members, self.members[1:]))
                or max(row.economic_at for row in self.members) != self.economic_at):
            raise ValueError("recorded correction group requires one order and increasing cumulative sequences")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionRecordedCorrectionLegV1:
    """The authoritative corrected cumulative history of one order in a batch."""

    through_report_id: int
    through_quantity_lots: int
    members: tuple[OrderExecutionRecordedCorrectionMemberV1, ...]

    def __post_init__(self) -> None:
        _integer(self.through_report_id, "through_report_id")
        _integer(self.through_quantity_lots, "through_quantity_lots", high=_I64_MAX)
        if (type(self.members) is not tuple or not 1 <= len(self.members) <= 4096
                or any(type(row) is not OrderExecutionRecordedCorrectionMemberV1 for row in self.members)):
            raise ValueError("recorded correction leg requires exact immutable members")
        if (any(row.order_id != self.members[0].order_id for row in self.members)
                or any(left.cumulative_sequence >= right.cumulative_sequence
                       for left, right in zip(self.members, self.members[1:]))):
            raise ValueError("recorded correction leg requires one order and increasing cumulative sequences")


@dataclass(frozen=True, slots=True, kw_only=True)
class OrderExecutionRecordedCorrectionBatchV1:
    """Apply distinct order corrections under one immutable source receipt."""

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    legs: tuple[OrderExecutionRecordedCorrectionLegV1, ...]
    microstep: int = 0
    mode: Literal["cumulative"] = field(default="cumulative", init=False)
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        _event(self)
        if (type(self.legs) is not tuple or not 2 <= len(self.legs) <= 4096
                or any(type(leg) is not OrderExecutionRecordedCorrectionLegV1 for leg in self.legs)):
            raise ValueError("recorded correction batch requires two or more exact order legs")
        order_ids = [leg.members[0].order_id for leg in self.legs]
        if len(set(order_ids)) != len(order_ids) or sum(len(leg.members) for leg in self.legs) > 4096:
            raise ValueError("recorded correction batch requires distinct orders and at most 4096 members")
        if max(member.economic_at for leg in self.legs for member in leg.members) != self.economic_at:
            raise ValueError("recorded correction batch economic time must match its latest member")


def recorded_fill_rows(reports):
    for report in reports:
        if type(report) is OrderExecutionRecordedCorrectionGroupV1:
            yield from report.members
        elif type(report) is OrderExecutionRecordedCorrectionBatchV1:
            for leg in report.legs:
                yield from leg.members
        else:
            yield report
