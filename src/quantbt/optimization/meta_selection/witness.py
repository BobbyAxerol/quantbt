"""Bounded, run-owned reuse of exact original-result witness material."""

from collections import OrderedDict
import hashlib
import sys

import numpy as np
import pandas as pd

from .common import MetaRecordError, digest, utc


class PreparedMetricWitness:
    """Cache immutable headers, never financial outputs or mutable accounts."""

    def __init__(self, frame, *, config, max_entries=256, max_bytes=8_000_000):
        self.frame, self.config = frame, config
        self.max_entries, self.max_bytes = max_entries, max_bytes
        self.rows = pd.util.hash_pandas_object(frame, index=True).to_numpy(copy=True)
        self.rows.flags.writeable = False
        self._source_index = frame.index.copy(deep=True)
        self.schema = digest({"columns": list(frame.columns),
                              "dtypes": [str(d) for d in frame.dtypes]}).encode()
        self.funding = (config.funding_rate.copy(deep=True)
                        if isinstance(config.funding_rate, pd.Series) else None)
        self.cache = OrderedDict()
        self.bytes = 0
        self.stats = dict(header_hits=0, header_misses=0, market_hits=0,
                          market_misses=0, reference_fallbacks=0, evictions=0)
        self.closed = False

    def _get(self, key, create):
        if self.closed:
            raise MetaRecordError("META_WITNESS_CLOSED")
        if key in self.cache:
            value, _size = self.cache[key]
            self.cache.move_to_end(key)
            return value, True
        value = create()
        def retained_size(item):
            return sys.getsizeof(item) + (sum(retained_size(v) for v in item)
                                          if isinstance(item, tuple) else 0)
        size = retained_size(key) + sys.getsizeof(value)
        if size <= self.max_bytes:
            while self.cache and (len(self.cache) >= self.max_entries
                                  or self.bytes + size > self.max_bytes):
                _, (_, removed) = self.cache.popitem(last=False)
                self.bytes -= removed
                self.stats["evictions"] += 1
            if self.max_entries:
                self.cache[key] = value, size
                self.bytes += size
        return value, False

    @staticmethod
    def calendar_key(index):
        index = pd.DatetimeIndex(index)
        if index.tz is None:
            raise MetaRecordError("META_WITNESS_CALENDAR_REQUIRES_AWARE_INDEX")
        # Same UTC instants yield the same original ISO calendar representation.
        values = index.as_unit("ns").asi8
        return len(index), hashlib.sha256(values.tobytes()).hexdigest()

    def _owned_prefix(self, frame):
        if not isinstance(frame, pd.DataFrame) or len(frame) > len(self.frame):
            return False
        if not frame.columns.equals(self.frame.columns) or not frame.dtypes.equals(self.frame.dtypes):
            return False
        if not frame.index.equals(self.frame.index[:len(frame)]):
            return False
        return all(np.shares_memory(frame[c].to_numpy(), self.frame[c].to_numpy())
                   for c in frame.columns)

    def _validate_prefix(self, index):
        if self.closed:
            raise MetaRecordError("META_WITNESS_CLOSED")
        schema = digest({"columns": list(self.frame.columns),
                         "dtypes": [str(d) for d in self.frame.dtypes]}).encode()
        if schema != self.schema:
            raise MetaRecordError("META_WITNESS_SOURCE_MUTATED")
        # Use the registered calendar so a changed timestamp cannot hide a row.
        stop = int(self._source_index.searchsorted(index[-1], side="right"))
        try:
            current_stop = int(self.frame.index.searchsorted(index[-1], side="right"))
        except (TypeError, ValueError) as error:
            raise MetaRecordError("META_WITNESS_SOURCE_MUTATED") from error
        rows = pd.util.hash_pandas_object(self.frame.iloc[:stop], index=True).to_numpy()
        if current_stop != stop or not np.array_equal(rows, self.rows[:stop]):
            raise MetaRecordError("META_WITNESS_SOURCE_MUTATED")
        current = self.config.funding_rate
        if isinstance(current, pd.Series) != (self.funding is not None):
            raise MetaRecordError("META_WITNESS_FUNDING_MUTATED")
        if self.funding is not None:
            try:
                unchanged = current.reindex(index).equals(self.funding.reindex(index))
            except (TypeError, ValueError) as error:
                raise MetaRecordError("META_WITNESS_FUNDING_MUTATED") from error
            if not unchanged:
                raise MetaRecordError("META_WITNESS_FUNDING_MUTATED")

    def market_signature(self, frame, index):
        from .observer import market_signature

        self._validate_prefix(index)
        if not self._owned_prefix(frame):
            self.stats["reference_fallbacks"] += 1
            return market_signature(frame, index, config=self.config)
        stop = int(frame.index.searchsorted(index[-1], side="right"))
        key = ("market", stop, self.calendar_key(index) if self.funding is not None else None)

        def create():
            sha = hashlib.sha256(self.schema)
            sha.update(self.rows[:stop].tobytes())
            if self.funding is not None:
                rates = self.funding.reindex(index)
                sha.update(pd.util.hash_pandas_object(rates, index=True).to_numpy().tobytes())
            return sha.hexdigest()

        value, hit = self._get(key, create)
        self.stats["market_hits" if hit else "market_misses"] += 1
        return value

    def header(self, index, *, initial_capital, economics_id, metric_id, input_signature):
        if self.closed:
            raise MetaRecordError("META_WITNESS_CLOSED")
        key = ("header", self.calendar_key(index), digest(initial_capital),
               economics_id, metric_id, input_signature)
        self._validate_prefix(index)
        value, hit = self._get(key, lambda: hashlib.sha256(digest({
            "index": [utc(t).isoformat() for t in index],
            "initial_capital": initial_capital, "economics": economics_id,
            "metric": metric_id, "input": input_signature,
        }).encode()))
        self.stats["header_hits" if hit else "header_misses"] += 1
        return value.copy()

    def validate_source(self):
        if self.closed:
            return
        rows = pd.util.hash_pandas_object(self.frame, index=True).to_numpy()
        schema = digest({"columns": list(self.frame.columns),
                         "dtypes": [str(d) for d in self.frame.dtypes]}).encode()
        if schema != self.schema or not np.array_equal(rows, self.rows):
            raise MetaRecordError("META_WITNESS_SOURCE_MUTATED")
        current = self.config.funding_rate
        if (isinstance(current, pd.Series) != (self.funding is not None)
                or self.funding is not None and not current.equals(self.funding)):
            raise MetaRecordError("META_WITNESS_FUNDING_MUTATED")

    @property
    def metadata(self):
        return dict(schema="qms-prepared-witness-v1", **self.stats,
                    entries=len(self.cache), retained_bytes=self.bytes,
                    owned_row_hash_bytes=self.rows.nbytes,
                    owned_calendar_bytes=0 if self.closed else self._source_index.nbytes,
                    max_entries=self.max_entries, max_bytes=self.max_bytes,
                    closed=self.closed)

    def close(self):
        self.cache.clear()
        self.bytes = 0
        self.rows = np.empty(0, dtype=np.uint64)
        self._source_index = None
        self.frame = self.config = self.funding = None
        self.closed = True
