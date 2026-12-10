"""Project delivered native observations onto one bound alpha's instruments."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

import numpy as np

from ..contracts._shared import ContractError

if TYPE_CHECKING:
    from ._session import AccountFrontier, AccountSession


# The native request lowers each declared decision by input index in
# order_request/mod.rs. Feedback has a distinct generated event namespace.
_EXPLICIT_DECISION_BASE = 1 << 56
_GENERATED_EVENT_BASE = 1 << 57

_ORDER_ROWS = tuple(f"received_report_{suffix}" for suffix in (
    "ids", "ids_valid", "keys", "keys_valid", "times", "quantities", "quantities_valid",
    "fill_delta_lots", "fill_price_ticks", "fill_price_valid", "codes", "codes_valid",
    "sides", "sides_valid",
))
_ORDER_FEES = tuple(f"received_report_fee_{suffix}" for suffix in ("report_ids", "currencies", "counts"))
_ACCOUNT_ROWS = ("received_account_report_ids", "received_account_report_times")
_ACCOUNT_CSR = ("received_account_operation_ptr", "received_account_operation_ids")
_POSITION_ROWS = ("known_position_keys", "known_position_lots", "known_position_valid")
_SIDE_ROWS = ("known_position_side_keys", "known_position_side_lots", "known_position_side_valid")
_LIQUIDITY_ROWS = ("known_liquidity_keys", "known_liquidity_sides", "known_liquidity_values", "known_liquidity_valid")
_BALANCE_ROWS = ("known_balance_keys", "known_balance_counts", "known_balance_valid")
_ARRAY_NAMES = frozenset(
    _ORDER_ROWS + _ORDER_FEES + _ACCOUNT_ROWS + _ACCOUNT_CSR
    + _POSITION_ROWS + _SIDE_ROWS + _LIQUIDITY_ROWS + _BALANCE_ROWS
)


def scheduled_decision_index(frontier: AccountFrontier, decision_times: tuple[int, ...]) -> int | None:
    """Bind a native scheduled frontier to its exact declared decision slot."""
    event_id = frontier.event_id
    if not _EXPLICIT_DECISION_BASE < event_id < _GENERATED_EVENT_BASE:
        return None
    index = event_id - _EXPLICIT_DECISION_BASE - 1
    if (
        frontier.decision_id != event_id or index >= len(decision_times)
        or frontier.received_at != decision_times[index]
    ):
        raise ContractError("DECISION_BINDING", "clock", "native explicit decision does not match its declared slot")
    return index


@dataclass(frozen=True, slots=True)
class OwnerReceiptCursor:
    """A checkpointable prefix of this alpha's two delivered receipt streams."""

    alpha: str
    order_count: int
    funding_count: int
    last_order_report_id: int | None
    last_funding_report_id: int | None


@dataclass(frozen=True, slots=True)
class OwnerObservation:
    """Detached, cumulative received facts and an alpha-local decision sequence.

    Physical balances are unavailable because the quote wallet is shared.
    Each buffer has immutable bytes behind a fresh read-only ndarray view.
    """

    schema_version: int
    received_at: int
    decision_id: int
    receipt_cursor: OwnerReceiptCursor
    _account: int = field(repr=False)
    _instruments: frozenset[int] = field(repr=False)
    _schema: tuple[tuple[str, str, int, tuple[str, ...]], ...] = field(repr=False)
    _enums: tuple[tuple[str, tuple[tuple[int, str], ...]], ...] = field(repr=False)
    _buffers: Mapping[str, bytes] = field(repr=False)
    _reasons: tuple[str | None, ...] = field(repr=False)

    @property
    def array_schema(self):
        return [(name, dtype, width, list(columns)) for name, dtype, width, columns in self._schema]

    @property
    def enum_schema(self):
        return [(name, list(codes)) for name, codes in self._enums]

    @property
    def received_report_reasons(self):
        return list(self._reasons)

    @property
    def received_report_count(self) -> int:
        return self.receipt_cursor.order_count

    @property
    def delivered_financial_reports(self) -> int:
        return self.receipt_cursor.order_count + self.receipt_cursor.funding_count

    def __getattr__(self, name: str) -> np.ndarray:
        if name not in _ARRAY_NAMES:
            raise AttributeError(name)
        _, dtype, _, _ = next(row for row in self._schema if row[0] == name)
        return np.frombuffer(self._buffers[name], dtype=dtype)

    def has_new_receipts(self, previous: OwnerReceiptCursor | None = None) -> bool:
        """Compare exact scoped prefixes, including receipt IDs above 2**53."""
        if previous is None:
            return bool(self.delivered_financial_reports)
        current = self.receipt_cursor
        if type(previous) is not OwnerReceiptCursor or previous.alpha != current.alpha:
            raise ContractError("RECEIPT_CURSOR_BINDING", "observations", "cursor must belong to this alpha")
        for count, report_id, limit, ids, width in (
            (previous.order_count, previous.last_order_report_id, current.order_count, self.received_report_ids, 6),
            (previous.funding_count, previous.last_funding_report_id, current.funding_count,
             self.received_account_report_ids, 2),
        ):
            if (
                type(count) is not int or not 0 <= count <= limit
                or (count and (type(report_id) is not int or int(ids[(count - 1) * width]) != report_id))
                or (not count and report_id is not None)
            ):
                raise ContractError("RECEIPT_CURSOR_BINDING", "observations", "cursor is outside the delivered prefix")
        return current != previous

    def known_balance_count(self, account: int, currency: int, bucket: int = 0) -> int:
        raise ContractError("SHARED_BALANCE_UNAVAILABLE", "observations", "use the alpha's eligible capital view")

    def _position(self, key: tuple[int, ...], names: tuple[str, ...]) -> int | None:
        account, instrument = key[:2]
        if (
            type(account) is not int or type(instrument) is not int
            or account != self._account or instrument not in self._instruments
        ):
            raise ContractError("POSITION_OWNERSHIP", "observations", "position is outside this alpha's instruments")
        ids, lots, valid = (getattr(self, name) for name in names)
        for index, row in enumerate(ids.reshape(-1, len(key))):
            if tuple(row) == key:
                return int(lots[index]) if valid[index] else None
        return 0

    def known_position_count(self, account: int, instrument: int) -> int | None:
        return self._position((account, instrument), _POSITION_ROWS)

    def known_position_count_by_side(self, account: int, instrument: int, position_side: str) -> int | None:
        sides = {name: code for code, name in dict(self._enums)["position_side"]}
        if type(position_side) is not str or position_side not in sides:
            raise ValueError("position_side must be net, long or short")
        return self._position((account, instrument, sides[position_side]), _SIDE_ROWS)


def _order_mask(view, owned_orders, symbols, account, cutoff):
    ids = view.received_report_ids.reshape(-1, 6)
    valid = view.received_report_ids_valid.reshape(-1, 6)
    mask = valid[:, 0] & valid[:, 1] & np.isin(ids[:, 1], owned_orders)
    keys = view.received_report_keys.reshape(-1, 2)[mask]
    known_keys = view.received_report_keys_valid.reshape(-1, 2)[mask]
    if np.any(known_keys[:, 0] & ~np.isin(keys[:, 0], symbols)) or np.any(
        known_keys[:, 1] & (keys[:, 1] != account)
    ):
        raise ContractError("ORDER_OWNERSHIP", "observations", "delivered order keys conflict with bound ownership")
    clocks = view.received_report_times.reshape(-1, 3)[mask]
    if np.any(clocks[:, 0] > clocks[:, 1]) or np.any(clocks[:, 1] > clocks[:, 2]) or np.any(clocks[:, 2] > cutoff):
        raise ContractError("INVALID_NATIVE_RECEIPT", "observations", "order report is outside the delivered frontier")
    return mask, ids[mask, 0]


def _funding_source(events, source):
    event = events.get(source)
    if event is None or event.kind not in ("funding_payment", "funding_correction"):
        return None
    payment = event if event.kind == "funding_payment" else events.get(event.payload[0])
    fixing = events.get(payment.payload[0]) if payment is not None and payment.kind == "funding_payment" else None
    if fixing is None or fixing.kind != "funding_entitlement":
        raise ContractError("FUNDING_OWNERSHIP", "observations", "delivered funding requires its bound net fixing")
    return event, fixing.payload[:2]


def _funding_rows(view, events, account, instruments, cutoff):
    ids = view.received_account_report_ids.reshape(-1, 2)
    times = view.received_account_report_times.reshape(-1, 3)
    offsets = view.received_account_operation_ptr
    operations = view.received_account_operation_ids
    selected, owned_offsets, owned_operations = [], [0], []
    for index, ((_, source), clocks) in enumerate(zip(ids, times, strict=True)):
        funding = _funding_source(events, int(source))
        if funding is None:
            continue
        event, (physical, instrument) = funding
        if physical != account or instrument not in instruments:
            continue
        received = event.available_at if event.received_at is None else event.received_at
        start, end = int(offsets[index]), int(offsets[index + 1])
        if tuple(clocks) != (event.economic_at, event.available_at, received) or received > cutoff or not (
            0 <= start < end <= len(operations)
        ):
            raise ContractError("INVALID_NATIVE_RECEIPT", "observations", "funding report does not bind the delivered posting")
        selected.append(index)
        owned_operations.extend(operations[start:end])
        owned_offsets.append(len(owned_operations))
    return np.asarray(selected, dtype=np.intp), owned_offsets, owned_operations


def owner_observation(
    session: AccountSession, frontier: AccountFrontier, alpha: str, *, decision_sequence: int,
) -> OwnerObservation:
    """Detach an alpha's view while its native decision remains pending."""
    if frontier is not session.pending or frontier is None:
        raise ContractError("STALE_DECISION", "frontier", "observations require this session's current decision")
    if type(decision_sequence) is not int or decision_sequence < 1:
        raise ContractError("DECISION_BINDING", "clock", "alpha decision sequence must be an exact positive integer")
    symbols = session._symbols.get(alpha)
    if symbols is None:
        raise ContractError("UNKNOWN_ALPHA", "observations", "alpha is outside this portfolio binding")
    request = session.bound.market.request.financial
    account = session.bound.physical_account
    instruments = frozenset(row.instrument for row in request.order_bundle.instruments if row.symbol in symbols)
    view = frontier.observations
    schema = tuple((name, dtype, width, tuple(columns)) for name, dtype, width, columns in view.array_schema)
    layout = {name: (dtype, width) for name, dtype, width, _ in schema}
    if layout.keys() != _ARRAY_NAMES:
        raise ContractError("OBSERVATION_SCHEMA", "observations", "unsupported native decision array schema")
    buffers = {}

    def capture(names, mask):
        for name in names:
            _, width = layout[name]
            values = getattr(view, name).reshape(-1, width)
            buffers[name] = values[mask].tobytes()

    symbol_ids = np.asarray(sorted(symbols), dtype=np.uint32)
    owned_orders = np.asarray([key for key, owner in session._orders.items() if owner == alpha], dtype=np.uint64)
    order_mask, report_ids = _order_mask(view, owned_orders, symbol_ids, account, frontier.received_at)
    capture(_ORDER_ROWS, order_mask)
    capture(_ORDER_FEES, np.isin(view.received_report_fee_report_ids, report_ids))
    reasons = tuple(reason for reason, keep in zip(view.received_report_reasons, order_mask, strict=True) if keep)

    events = {row.event_id: row for row in request.carry_bundle.events}
    selected, offsets, operations = _funding_rows(view, events, account, instruments, frontier.received_at)
    capture(_ACCOUNT_ROWS, selected)
    for name, values in zip(_ACCOUNT_CSR, (offsets, operations), strict=True):
        buffers[name] = np.asarray(values, dtype=layout[name][0]).tobytes()

    instrument_ids = np.asarray(sorted(instruments), dtype=np.uint32)
    for names in (_POSITION_ROWS, _SIDE_ROWS):
        keys = getattr(view, names[0]).reshape(-1, layout[names[0]][1])
        capture(names, (keys[:, 0] == account) & np.isin(keys[:, 1], instrument_ids))
    liquidity = view.known_liquidity_keys.reshape(-1, 3)
    capture(_LIQUIDITY_ROWS, np.isin(liquidity[:, 0], symbol_ids))
    buffers.update(dict.fromkeys(_BALANCE_ROWS, b""))

    funding_ids = np.frombuffer(buffers[_ACCOUNT_ROWS[0]], dtype=np.uint64)
    cursor = OwnerReceiptCursor(
        alpha, len(report_ids), len(selected), int(report_ids[-1]) if report_ids.size else None,
        int(funding_ids[-2]) if funding_ids.size else None,
    )
    enums = tuple((name, tuple(tuple(row) for row in codes)) for name, codes in view.enum_schema)
    return OwnerObservation(
        view.schema_version, frontier.received_at, decision_sequence, cursor,
        account, instruments, schema, enums, MappingProxyType(buffers), reasons,
    )
