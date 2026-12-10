"""Translate native decision evidence into the capital controller's units."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import isfinite

from ..contracts._shared import ContractError
from ..contracts.numeric import DecimalQuantumV1, RoundingMode

from ._capital import CapitalResources, ExternalCapitalReceipt, OrderCapitalReceipt


_RESOURCE_SCHEMA = "quantbt.mac.capital_resources.v1"
_STATUS = {"Accepted": "accepted", "Canceled": "canceled", "Expired": "expired"}


@dataclass(frozen=True, slots=True)
class CommittedCapital:
    resources: CapitalResources
    received_policy: CapitalResources | None
    nav_count: int | None
    balances: tuple[int, ...]
    positions: tuple[tuple[int, int, float, int], ...]
    working_orders: tuple[tuple[int, int, int, int, bool, int | None, int], ...]
    account_generation: int
    microstep: int
    last_committed_operation: int | None
    last_available_at: int | None


def _amount_count(quantum, value, rounding):
    if value is None:
        return None
    if type(value) is not float or not isfinite(value):
        raise ContractError("INVALID_NATIVE_CAPITAL", "resources", "native valuation must be finite")
    return quantum.count(Decimal(str(value)), rounding)


def committed_capital(bound, frontier, payload, owners, expected_working, *, include_received=False):
    account = bound.physical_account
    schema = "quantbt.mac.capital_resources.v2" if include_received else _RESOURCE_SCHEMA
    if (payload["schema"], payload["decision_id"], payload["event_id"],
            payload["received_at"], payload["account"], payload["currency"]) != (
            schema, frontier.decision_id, frontier.event_id, frontier.received_at, account, 0):
        raise ContractError("STALE_CAPITAL_RESOURCES", "frontier", "native snapshot must bind this decision")
    request = bound.market.request.financial
    quantum = DecimalQuantumV1(request.currencies[0].quantum)
    symbols = {symbol: alpha for alpha, items in bound.ownership for symbol in items}
    instrument_owners = {row.instrument: symbols[row.symbol] for row in request.order_bundle.instruments}
    positions = tuple(payload["positions"])
    active = {instrument_owners[instrument] for instrument, lots, _, _ in positions if lots}
    position_lots = {instrument: lots for instrument, lots, _, _ in positions}
    working = tuple(payload["working_orders"])
    pending = {
        alpha for instrument, alpha in instrument_owners.items()
        if frontier.observations.known_position_count(account, instrument) not in (
            position_lots.get(instrument, 0), None,
        )
    }
    actual_working = {}
    for order_id, _, symbol, lots, _, _, _ in working:
        owner = owners.get(order_id)
        if owner is None or owner != symbols[symbol]:
            raise ContractError("ORDER_OWNERSHIP", "resources", "working order must bind its native instrument owner")
        actual_working[order_id] = lots
    pending.update(owners[order_id] for order_id, known in expected_working.items()
                   if actual_working.get(order_id, 0) != known)
    margin_rows = ()
    headroom = None
    if payload["risk_status"] == "QUALIFIED":
        headroom = _amount_count(quantum, payload["completion_headroom"], RoundingMode.FLOOR)
        margin = _amount_count(quantum, max(payload["initial_margin"], payload["maintenance_margin"]),
                               RoundingMode.CEILING)
        # Until the native owner emits per-book risk, an exposed book is
        # charged the whole committed account margin when releasing capital.
        margin_rows = tuple((alpha, margin if alpha in active else 0) for alpha, _ in bound.ownership)
    balances = tuple(payload["balances"])
    if len(balances) != 7 or payload["risk_status"] not in ("QUALIFIED", "UNAVAILABLE"):
        raise ContractError("INVALID_NATIVE_CAPITAL", "resources", "unexpected committed resource shape")
    known_available = frontier.observations.known_balance_count(account, 0, 0)
    available = 0 if known_available is None else max(0, min(balances[0], known_available))
    frontier_id = f"decision-{frontier.decision_id}"
    delivered = None
    if include_received:
        received = payload["received_policy"]
        exposed = {instrument_owners[instrument] for instrument in received["exposed_instruments"]}
        acknowledged_margin = _amount_count(quantum, received["margin"], RoundingMode.CEILING)
        known_headroom = _amount_count(quantum, received["headroom"], RoundingMode.FLOOR)
        known_margins = (() if acknowledged_margin is None else
                         tuple((alpha, acknowledged_margin if alpha in exposed else 0)
                               for alpha, _ in bound.ownership))
        waiting = {owners[order] for order in received["unacknowledged_orders"]}
        delivered = CapitalResources(frontier_id, max(0, known_available or 0), known_headroom,
                                     known_margins, tuple(sorted(waiting)))
    return CommittedCapital(
        CapitalResources(frontier_id, available, headroom, margin_rows, tuple(sorted(pending))),
        delivered,
        _amount_count(quantum, payload["nav"], RoundingMode.HALF_EVEN),
        balances, positions, working, payload["account_generation"], payload["microstep"],
        payload["last_committed_operation"], payload["last_available_at"],
    )


@dataclass(frozen=True, slots=True)
class SubmittedCapitalBudget:
    """Frozen per-lot control hold attached to an actual native place command."""

    alpha: str
    command_id: int
    lots: int
    per_lot_count: int


def _receipt_time(times, frontier):
    economic, available, received = map(int, times)
    if not economic <= available <= received <= frontier.received_at:
        raise ContractError("INVALID_NATIVE_RECEIPT", "frontier", "receipt is outside the delivered frontier")
    return received


def order_capital_receipts(frontier, budgets):
    """Apply declared control holds using native absolute quantities only."""
    if not budgets:
        return ()
    view = frontier.observations
    names = dict(next(values for field, values in view.enum_schema if field == "report_kind"))
    result = []
    for ids, codes, quantities, valid, times in zip(
        view.received_report_ids.reshape(-1, 6),
        view.received_report_codes.reshape(-1, 2),
        view.received_report_quantities.reshape(-1, 5),
        view.received_report_quantities_valid.reshape(-1, 5),
        view.received_report_times.reshape(-1, 3), strict=True,
    ):
        receipt_id, order_id, _, command_id, _, _ = map(int, ids)
        budget = budgets.get(order_id)
        if budget is None:
            continue
        received = _receipt_time(times, frontier)
        kind = names[int(codes[0])]
        if kind == "Rejected" and command_id == budget.command_id:
            status, filled, working = "rejected", 0, 0
        elif kind in (*_STATUS, "Filled", "Amended"):
            if not valid[1] or not valid[2]:
                raise ContractError("INVALID_NATIVE_RECEIPT", "order", "missing held quantities")
            filled, working = int(quantities[1]), int(quantities[2])
            status = ("partial" if working else "filled") if kind == "Filled" else _STATUS.get(kind, "working")
        else:
            continue
        if filled < 0 or working < 0 or filled + working > budget.lots:
            raise ContractError("INVALID_NATIVE_RECEIPT", "order", "receipt exceeds the held lots")
        result.append((received, OrderCapitalReceipt(
            f"order-{receipt_id}", budget.alpha, order_id, status,
            working * budget.per_lot_count, filled * budget.per_lot_count,
        )))
    return tuple(result)


def external_capital_receipts(frontier, operations, physical_account):
    if not operations:
        return ()
    view = frontier.observations
    ptr = view.received_account_operation_ptr
    ids = view.received_account_operation_ids
    source_operations = {row.operation_id: row for row in operations}
    result = []
    for ix, ((receipt_id, source), times) in enumerate(zip(
        view.received_account_report_ids.reshape(-1, 2),
        view.received_account_report_times.reshape(-1, 3), strict=True,
    )):
        received = _receipt_time(times, frontier)
        for operation in ids[int(ptr[ix]):int(ptr[ix + 1])]:
            row = source_operations.get(int(operation))
            if row is None:
                continue
            # Direct financial events use the operation ID as the agenda
            # cause. The original source event ID remains in the journal.
            if (int(source), int(times[0]), int(times[1])) != (row.operation_id, row.economic_at, row.available_at):
                raise ContractError("INVALID_NATIVE_RECEIPT", "capital_events", "source operation or posting clock mismatch")
            signed_count = row.payload[3] * (1 if row.payload[1] == physical_account else -1)
            result.append((received, ExternalCapitalReceipt(
                f"capital-{int(receipt_id)}-{row.operation_id}", row.source_event_id, signed_count,
            )))
    return tuple(result)
