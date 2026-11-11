"""Conditional source frontiers, never financial execution or liquidity accounting."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from .types import BookRow, DerivedBootstrap, Model, SourceRef, Window, decimal, integer


@dataclass(frozen=True)
class View:
    status: str
    decision_ms: int
    last_event_ms: int | None
    modeled_available_ms: int | None
    received_ms: None
    bids: tuple
    asks: tuple
    invalidations: tuple
    unavailable_opening_ms: int | None
    source_sequence: str = "NOT_PROVIDED"
    historical_rules: str = "UNQUALIFIED"
    scope: str = "DECLARED_ARCHIVE_MODEL_NOT_NATIVE_ADMISSION"


class RowOrderGate:
    """One scenario owns its mutable source state; output snapshots are immutable."""

    def __init__(self, model: Model, window: Window, first: SourceRef,
                 bootstrap: DerivedBootstrap | None = None):
        if type(model) is not Model or type(window) is not Window or type(first) is not SourceRef:
            raise ValueError("TYPED_PROFILE_WINDOW_SOURCE_REQUIRED")
        self.model, self.window, self.first = model, window, first
        self._bids, self._asks = {}, {}
        self._next_row, self._last = first.row, None
        self._valid, self._opening, self._issues = False, None, ()
        if bootstrap is not None:
            if (type(bootstrap) is not DerivedBootstrap or bootstrap.cutoff_ms != window.start_ms
                    or bootstrap.tail.archive_sha256 != first.archive_sha256
                    or bootstrap.tail.member != first.member or bootstrap.tail.row + 1 != first.row):
                raise ValueError("BOOTSTRAP_WINDOW_OR_CURSOR_MISMATCH")
            self._bids = self._replace(bootstrap.bids)
            self._asks = self._replace(bootstrap.asks)
            self._last, self._valid, self._opening = bootstrap.last_ms, True, window.start_ms

    @staticmethod
    def _replace(entries):
        return {decimal(level[0], positive=True): level for level in entries if decimal(level[1])}

    def observe(self, rows: tuple[BookRow, ...]):
        if type(rows) is not tuple or not 0 < len(rows) <= 4096 or any(type(x) is not BookRow for x in rows):
            raise ValueError("BOUNDED_CLOSED_TIMESTAMP_GROUP_REQUIRED")
        stamp = rows[0].event_ms
        if any(row.event_ms != stamp for row in rows):
            raise ValueError("ONE_CLOSED_TIMESTAMP_GROUP_REQUIRED")
        if not self.window.start_ms <= stamp < self.window.end_ms:
            raise ValueError("EVENT_OUTSIDE_HALF_OPEN_WINDOW")
        if self._last is not None and stamp <= self._last:
            raise ValueError("TIMESTAMP_REGRESSION_OR_GROUP_ALREADY_CLOSED")
        expected = self._next_row
        for index, row in enumerate(rows):
            if (row.ref.archive_sha256 != self.first.archive_sha256 or row.ref.member != self.first.member):
                raise ValueError("SOURCE_REVISION_OR_MEMBER_MISMATCH")
            if row.ref.row < expected:
                raise ValueError("SOURCE_CURSOR_REPLAY_OR_REGRESSION")
            if index and row.ref.row != expected:
                raise ValueError("INCOMPLETE_INTERNAL_TIMESTAMP_GROUP")
            expected = row.ref.row + 1
        # Validate the whole group before any state mutation, including bounded depth.
        bids, asks, valid = dict(self._bids), dict(self._asks), self._valid
        issues, opening = self._issues, self._opening
        if self._last is not None and stamp - self._last > self.model.max_gap_ms:
            valid = False
            issues += (("INTERVAL_EXCEEDS_DECLARED_LIMIT_NOT_PROOF_OF_OUTAGE", self._last, stamp),)
        expected = self._next_row
        for row in rows:
            if row.ref.row != expected:
                valid = False
                issues += (("LOCAL_ROW_GAP_NOT_EXCHANGE_SEQUENCE", stamp, expected, row.ref.row),)
            expected = row.ref.row + 1
            if row.action == "snapshot":
                bids, asks = {}, {}
                valid = True
                if opening is None:
                    opening = stamp
                issues += (("SNAPSHOT_STARTS_CONDITIONAL_SEGMENT", stamp, row.ref.row),)
            if valid:
                for side, entries in ((bids, row.bids), (asks, row.asks)):
                    for level in entries:
                        price = decimal(level[0], positive=True)
                        if decimal(level[1]):
                            side[price] = level
                        else:
                            side.pop(price, None)
                    if len(side) > 20000:
                        raise ValueError("KNOWN_LEVEL_BUDGET_EXCEEDED")
        self._bids, self._asks, self._valid = bids, asks, valid
        self._last, self._next_row = stamp, expected
        self._issues, self._opening = issues, opening

    def invalidate(self, reason: str):
        if not isinstance(reason, str) or not reason or len(reason) > 256:
            raise ValueError("EXPLICIT_INVALIDATION_REASON_REQUIRED")
        self._valid = False
        self._issues += (("DECLARED_INVALID_SEGMENT", self._last, reason),)

    def view(self, decision_ms: int) -> View:
        integer(decision_ms, "DECISION_CLOCK_REQUIRED")
        if not self.window.start_ms <= decision_ms < self.window.end_ms:
            raise ValueError("DECISION_OUTSIDE_HALF_OPEN_WINDOW")
        if self._last is not None and self._last > decision_ms:
            raise ValueError("FUTURE_SOURCE_STATE_FORBIDDEN")
        status = "CONDITIONAL_KNOWN_BOOK"
        if self._opening is None:
            status = "WAIT_FOR_SNAPSHOT"
        elif not self._valid:
            status = "INVALID_SEGMENT_WAIT_FOR_SNAPSHOT"
        elif self._last is None or decision_ms - self._last > self.model.max_age_ms:
            status = "STALE_BOOK"
        elif not self._bids or not self._asks:
            status = "INSUFFICIENT_DEPTH_EVIDENCE"
        elif max(self._bids) >= min(self._asks):
            status = "CROSSED_OR_LOCKED_BOOK"
        visible = status == "CONDITIONAL_KNOWN_BOOK"
        return View(status, decision_ms, self._last, self._last, None,
                    tuple(self._bids[key] for key in sorted(self._bids, reverse=True)) if visible else (),
                    tuple(self._asks[key] for key in sorted(self._asks)) if visible else (),
                    self._issues, None if self._opening is None else self._opening - self.window.start_ms)

    def reference(self, side: str, level: int, decision_ms: int):
        integer(level, "POSITIVE_LEVEL_REQUIRED", minimum=1)
        if side not in {"bids", "asks"}:
            raise ValueError("NATIVE_BOOK_SIDE_REQUIRED")
        view = self.view(decision_ms)
        if view.status != "CONDITIONAL_KNOWN_BOOK":
            raise ValueError(view.status)
        entries = getattr(view, side)
        if len(entries) < level:
            raise ValueError("INSUFFICIENT_DEPTH_EVIDENCE")
        return entries[level - 1]

    def action_allowed(self, decision_ms: int, action_event_ms: int):
        integer(action_event_ms, "ACTION_EVENT_CLOCK_REQUIRED")
        view = self.view(decision_ms)
        return (view.status == "CONDITIONAL_KNOWN_BOOK" and decision_ms < action_event_ms < self.window.end_ms)

    def quantity_evidence(self, side: str, requested: str, decision_ms: int):
        if side not in {"bids", "asks"}:
            raise ValueError("NATIVE_BOOK_SIDE_REQUIRED")
        demand = Fraction(decimal(requested, positive=True))
        view = self.view(decision_ms)
        if view.status != "CONDITIONAL_KNOWN_BOOK":
            raise ValueError(view.status)
        known = sum((Fraction(decimal(row[1])) for row in getattr(view, side)), Fraction(0))
        return {"known_quantity_ratio": (known.numerator, known.denominator),
                "status": ("WITHIN_KNOWN_QUANTITY_NOT_EXECUTION_ADMISSION" if demand <= known
                           else "INSUFFICIENT_DEPTH_EVIDENCE"),
                "outside_truncated_book": "UNKNOWN", "price_limit_and_eligibility_checked": False}

    @staticmethod
    def require_native_admission():
        raise ValueError("NATIVE_PILOT_NOT_ADMITTED_BY_PURE_PROFILE")

    @staticmethod
    def require_source_continuity():
        raise ValueError("SOURCE_SEQUENCE_NOT_PROVIDED")
