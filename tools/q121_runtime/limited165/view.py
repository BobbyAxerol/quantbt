"""Prefix-only price reference view. Never generates fills or balances."""
from fractions import Fraction
from bisect import bisect_left, insort

from .units import MS


class ReferenceView:
    def __init__(self, *, age_ns=250 * MS, interval_ns=500 * MS, depth=400, bootstrap=()):
        self.levels = {(side, price): (lots, None) for side, price, lots in bootstrap if lots}
        self._prices = {side: sorted(p for s, p in self.levels if s == side) for side in (1, -1)}
        self.age, self.interval, self.depth = age_ns, interval_ns, depth
        self.last = None
        self.cursor = None
        self.blocked = None

    def apply(self, row):
        if self.blocked:
            return
        if ((self.cursor is not None and row.row != self.cursor + 1)
                or (self.last is not None and (row.at < self.last or row.at - self.last > self.interval))):
            self.blocked = "CURSOR_CLOCK_OR_INTERVAL_GAP"
            return
        self.cursor, self.last = row.row, row.at
        if row.kind not in {"snapshot", "absolute"}:
            self.blocked = "UNSUPPORTED_SOURCE_ACTION"
            return
        keys = [(side, price) for side, price, _ in row.levels]
        if row.kind == "snapshot":
            if len(keys) != len(set(keys)):
                self.blocked = "DUPLICATE_SNAPSHOT_LEVEL"
                return
            self.levels.clear()
            self._prices = {1: [], -1: []}
        for side, price, lots in row.levels:
            if side not in {-1, 1} or price <= 0 or lots < 0:
                self.blocked = "INVALID_LEVEL"
                return
            if lots:
                if (side, price) not in self.levels:
                    insort(self._prices[side], price)
                self.levels[side, price] = (lots, row.at)
            else:
                if self.levels.pop((side, price), None) is not None:
                    del self._prices[side][bisect_left(self._prices[side], price)]
        if len(self._prices[1]) > 20_000 or len(self._prices[-1]) > 20_000:
            self.blocked = "KNOWN_SOURCE_STATE_CAP"
            return
        bids, asks = self._prices[1], self._prices[-1]
        # Native rejects each event's crossed/locked state, not only final groups.
        if bids and asks and bids[-1] >= asks[0]:
            self.blocked = "INTERMEDIATE_CROSSED_OR_LOCKED_BOOK"

    def quote(self, now, side, level=1):
        if self.blocked:
            raise ValueError(self.blocked)
        if self.last is None or not 0 <= now - self.last <= self.age:
            raise ValueError("GLOBAL_BOOK_STALE_OR_UNCONFIRMED")
        prices = self._prices.get(side, [])
        if not 1 <= level <= min(len(prices), self.depth):
            raise ValueError("MISSING_REFERENCE_LEVEL")
        price = prices[-level] if side == 1 else prices[level - 1]
        lots, touched = self.levels[side, price]
        if touched is None or not 0 <= now - touched <= self.age:
            raise ValueError("PER_PRICE_STALE_OR_UNCONFIRMED")
        return price, lots, touched

    def mid(self, now):
        bid, _, bt = self.quote(now, 1)
        ask, _, at = self.quote(now, -1)
        return Fraction(bid + ask, 200), min(bt, at)
