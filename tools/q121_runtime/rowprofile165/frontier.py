"""Trade display facts at modeled cutoffs; no join order or liquidity side effect."""
from __future__ import annotations

from dataclasses import dataclass

from .types import BookRow, SourceRef, decimal, integer
from .gate import View


class TimestampGroups:
    """Buffer across chunks; a later timestamp closes, but does not enter, a group."""

    def __init__(self):
        self._pending = ()
        self._closed_before_ms = None
        self._poisoned = False

    def push(self, row: BookRow):
        if self._poisoned:
            raise ValueError("INCOMPLETE_GROUP_POISONED")
        if type(row) is not BookRow:
            raise ValueError("TYPED_BOOK_ROW_REQUIRED")
        if self._closed_before_ms is not None and row.event_ms < self._closed_before_ms:
            raise ValueError("TIMESTAMP_GROUP_ALREADY_CLOSED")
        if self._pending and row.event_ms < self._pending[0].event_ms:
            raise ValueError("SOURCE_TIME_REGRESSION")
        if self._pending and row.event_ms > self._pending[0].event_ms:
            closed = self._pending
            self._pending = (row,)
            self._closed_before_ms = row.event_ms
            return closed
        if len(self._pending) >= 4096:
            self._poisoned = True
            raise ValueError("CLOSED_GROUP_BUDGET_EXCEEDED")
        self._pending += (row,)
        return ()

    def close_before(self, closing_witness_ms: int):
        if self._poisoned:
            raise ValueError("INCOMPLETE_GROUP_POISONED")
        integer(closing_witness_ms, "CLOSING_BOUNDARY_REQUIRED")
        if not self._pending or self._pending[0].event_ms >= closing_witness_ms:
            raise ValueError("GROUP_CLOSURE_NOT_ESTABLISHED")
        closed, self._pending = self._pending, ()
        self._closed_before_ms = closing_witness_ms
        return closed


@dataclass(frozen=True)
class PublicTrade:
    ref: SourceRef
    event_ms: int
    trade_id: int
    price: str
    size: str
    native_side: str
    native_source: str

    def __post_init__(self):
        if type(self.ref) is not SourceRef or self.native_side not in {"buy", "sell"} or not isinstance(self.native_source, str):
            raise ValueError("PUBLIC_TRADE_SCHEMA")
        integer(self.event_ms, "TRADE_EPOCH_MS_REQUIRED")
        integer(self.trade_id, "TRADE_ID_REQUIRED", minimum=1)
        decimal(self.price, positive=True); decimal(self.size, positive=True)


def display_frontier(trades: tuple[PublicTrade, ...], cutoff_ms: int):
    integer(cutoff_ms, "DISPLAY_CUTOFF_REQUIRED")
    if type(trades) is not tuple or len(trades) > 20000 or any(type(x) is not PublicTrade for x in trades):
        raise ValueError("IMMUTABLE_BOUNDED_TRADES_REQUIRED")
    # Validate only the permitted prefix: future changes must not change this view.
    prefix = []
    for row in trades:
        if row.event_ms > cutoff_ms:
            break
        prefix.append(row)
    eligible = tuple(prefix)
    for previous, current in zip(eligible, eligible[1:]):
        if current.event_ms < previous.event_ms or current.trade_id <= previous.trade_id:
            raise ValueError("PERMITTED_TRADE_PREFIX_ORDER")
    return {"cutoff_ms": cutoff_ms, "trades": eligible, "joint_book_trade_order": "UNRESOLVED",
            "availability": "MODELED_EVENT_TIME_NO_RECEIVE_V1", "historical_received_ms": None,
            "aggressor_mapping": "UNVERIFIED", "own_fills": None, "book_mutations": 0}


def joint_frontier(book: View, trades: tuple[PublicTrade, ...], *,
                   book_closed_through_ms: int, trades_closed_through_ms: int):
    if type(book) is not View:
        raise ValueError("TYPED_BOOK_VIEW_REQUIRED")
    for closed in (book_closed_through_ms, trades_closed_through_ms):
        integer(closed, "EXPLICIT_STREAM_CLOSURE_REQUIRED")
        if closed < book.decision_ms:
            raise ValueError("CROSS_STREAM_FRONTIER_NOT_CLOSED")
    return {"book": book, "public_trades": display_frontier(trades, book.decision_ms),
            "both_streams_closed": True, "joint_order": "UNRESOLVED_NOT_A_MATCHING_PROFILE"}
