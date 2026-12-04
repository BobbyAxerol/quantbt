"""Source-only book facts and explicitly conditional absolute-size reconstruction."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal
from functools import lru_cache

from ..observed_binance import decimal_text, decode


@lru_cache(maxsize=32768)
def price(text):
    return decimal_text(text, "native_price", positive=True)


def epoch_ms(text):
    if (not isinstance(text, str) or not text.isascii() or not text.isdecimal()
            or len(text) != 13):
        raise ValueError("EXPECTED_NATIVE_EPOCH_MILLISECONDS")
    value = int(text)
    if not 1793664000000 <= value <= 1794182400000:
        raise ValueError("TIMESTAMP_OUTSIDE_REGISTERED_SOURCE_NEIGHBORHOOD")
    return value


class BookScan:
    def __init__(self):
        self.rows = self.snapshots = self.updates = 0
        self.sides = {"asks": {}, "bids": {}}
        self.first = self.last = self.snapshot_ref = None
        self.intervals = Counter()
        self.keys = Counter()
        self.timestamp_regressions = self.missing_sequence = self.sequence_gaps = 0
        self.seq = None
        self.minimum_depth = {"asks": None, "bids": None}
        self.maximum_depth = {"asks": 0, "bids": 0}

    def add(self, raw, member, row):
        return self.apply(decode(raw), member, row)

    def apply(self, event, member, row):
        if (event.get("instId") != "ETH-USDT" or event.get("action") not in {"snapshot", "update"}
                or not set(event) <= {"instId", "action", "ts", "asks", "bids", "seqId", "prevSeqId", "checksum"}):
            raise ValueError("UNREGISTERED_FLAT_BOOK_SCHEMA")
        timestamp = epoch_ms(event.get("ts"))
        if self.last is not None:
            gap = timestamp - self.last
            self.timestamp_regressions += int(gap < 0)
            self.intervals[gap] += 1
        self.first = timestamp if self.first is None else self.first
        self.last = timestamp
        self.rows += 1
        self.keys.update(event.keys())
        snapshot = event["action"] == "snapshot"
        if snapshot:
            self.snapshots += 1
            self.sides = {"asks": {}, "bids": {}}
            self.snapshot_ref = {"member": member, "row": row, "ts_ms": timestamp}
        else:
            self.updates += 1
        sequence, previous = event.get("seqId"), event.get("prevSeqId")
        if sequence is None or previous is None:
            self.missing_sequence += 1; self.seq = None
        else:
            if type(sequence) is not int or type(previous) is not int:
                raise ValueError("UNREGISTERED_SEQUENCE_FIELD_TYPE")
            if not snapshot and previous != self.seq:
                self.sequence_gaps += 1
            self.seq = sequence
        for side in ("asks", "bids"):
            entries = event.get(side)
            if not isinstance(entries, list) or len(entries) > 20000:
                raise ValueError("BOOK_LEVEL_SHAPE_OR_BUDGET")
            seen = set()
            for level in entries:
                if not isinstance(level, list) or len(level) != 3 or not all(isinstance(x, str) for x in level):
                    raise ValueError("UNREGISTERED_THREE_NATIVE_LEVEL_FIELDS")
                key = price(level[0]); quantity = decimal_text(level[1], "native_quantity")
                if key in seen:
                    raise ValueError("DUPLICATE_PRICE_IN_SOURCE_MESSAGE")
                seen.add(key)
                if quantity:
                    self.sides[side][key] = list(level)
                else:
                    self.sides[side].pop(key, None)
            count = len(self.sides[side])
            if count > 20000:
                raise ValueError("CONDITIONAL_KNOWN_LEVEL_BUDGET_EXCEEDED")
            old = self.minimum_depth[side]
            self.minimum_depth[side] = count if old is None else min(old, count)
            self.maximum_depth[side] = max(self.maximum_depth[side], count)
        return timestamp

    def bootstrap(self, cutoff):
        if self.last is not None and self.last > cutoff:
            raise ValueError("FUTURE_BOOTSTRAP_FORBIDDEN")
        return {"kind": "DERIVED_ARCHIVE_ROW_ORDER_ABSOLUTE_V1", "cutoff_ms": cutoff,
                "last_source_ms": self.last, "source_snapshot": self.snapshot_ref,
                "rows_processed": self.rows, "source_sequence_certified": False,
                "missing_bootstrap": self.snapshot_ref is None,
                "asks": [self.sides["asks"][key] for key in sorted(self.sides["asks"])],
                "bids": [self.sides["bids"][key] for key in sorted(self.sides["bids"], reverse=True)]}

    def summary(self):
        return {"rows": self.rows, "snapshots": self.snapshots, "updates": self.updates,
                "first_ts_ms": self.first, "last_ts_ms": self.last,
                "timestamp_regressions": self.timestamp_regressions,
                "missing_sequence_rows": self.missing_sequence, "sequence_gaps_observable": self.sequence_gaps,
                "sequence_status": "SOURCE_SEQUENCE_NOT_PROVIDED" if self.missing_sequence else "FIELDS_PRESENT_REQUIRES_PROFILE",
                "field_occurrences": dict(self.keys), "interval_ms_counts": dict(sorted(self.intervals.items())),
                "conditional_minimum_depth": self.minimum_depth, "conditional_maximum_depth": self.maximum_depth,
                "depth_profile": "conditional known-level state, not complete hidden/out-of-band depth"}
