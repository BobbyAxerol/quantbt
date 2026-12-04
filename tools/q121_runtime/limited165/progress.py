"""Finite preparation custody, not financial or whole-WFO recovery."""
from contextlib import contextmanager
import hashlib
import os
import re
import time

from ..campaign164_store import (BlobStore, absolute, directory, json_bytes,
                                 json_object, read_file, require, validate_ref,
                                 write_file)
from .units import I64, ns

HISTORICAL_DEBIT = 1_798_934_685
MAX_READ_BYTES = 16 * 1024**2
MAX_NORMALIZED_BYTES = 32 * 1024**2
MAX_CHECKPOINT_BYTES = 32 * 1024**2
MAX_STORE_BYTES = 12 * 1024**2
MAX_EVENTS = 128
MAX_RECEIPT_BYTES = 16 * 1024
MAX_ROWS = 25_000
FORMAT = "q121165-preparation-progress-v1"
READ = "normalized-read"
_HASH = re.compile(r"[0-9a-f]{64}")


def _digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def _hash(value):
    return type(value) is str and _HASH.fullmatch(value) is not None


def identity(window, builder_identity):
    """Bind window/lineage to a builder+source-contract SHA256 or map of pins."""
    require(_hash(builder_identity) or type(builder_identity) is dict
            and builder_identity and all(type(k) is str and _hash(v)
                                         for k, v in builder_identity.items()),
            "PREPARATION_BUILDER_IDENTITY")
    raw = json_bytes(window)
    require(len(raw) <= MAX_RECEIPT_BYTES // 2, "PREPARATION_WINDOW_BOUND")
    window = json_object(raw)
    result = dict(window=window, window_sha256=_digest(window),
                  source_sha256=window["book"]["sha256"],
                  builder_sha256=builder_identity if type(builder_identity) is str
                  else _digest(builder_identity))
    _check_identity(window["window_id"], result)
    return result


def _check_identity(window_id, value):
    require(type(value) is dict and set(value) == {
        "window", "window_sha256", "source_sha256", "builder_sha256"},
        "PREPARATION_IDENTITY_SCHEMA")
    window = value["window"]
    require(type(window_id) is str and 0 < len(window_id) <= 100
            and type(window) is dict and window.get("window_id") == window_id
            and all(_hash(value[k]) for k in ("window_sha256", "source_sha256", "builder_sha256"))
            and _digest(window) == value["window_sha256"]
            and type(window.get("book")) is dict
            and window["book"].get("sha256") == value["source_sha256"],
            "PREPARATION_IDENTITY_MISMATCH")
    require(type(window.get("book_rows")) is int and 0 < window["book_rows"] <= MAX_ROWS
            and type(window.get("first_in_window_source_row")) is int
            and 0 < window["first_in_window_source_row"] <= I64
            and type(window.get("lineage_descriptor")) is dict
            and type(window["lineage_descriptor"].get("member")) is str
            and 0 < len(window["lineage_descriptor"]["member"]) <= 256
            and ns(window["start_ms"]) < ns(window["end_exclusive_ms"]),
            "PREPARATION_WINDOW_SCHEMA")
    require(len(json_bytes(value)) <= MAX_RECEIPT_BYTES // 2, "PREPARATION_IDENTITY_BOUND")
    return _digest(value)


def _validate_rows(rows, window):
    from .source import Row
    require(type(rows) is tuple and len(rows) == window["book_rows"], "CHECKPOINT_ROW_COUNT")
    start, end = ns(window["start_ms"]), ns(window["end_exclusive_ms"])
    previous, total = start, 0
    for index, row in enumerate(rows):
        require(type(row) is Row and type(row.row) is int
                and row.row == window["first_in_window_source_row"] + index
                and row.row <= I64 and type(row.at) is int and previous <= row.at < end
                and row.member == window["lineage_descriptor"]["member"]
                and row.kind in ("snapshot", "absolute") and type(row.levels) is tuple
                and len(row.levels) <= 800, "CHECKPOINT_ROW_LINEAGE_OR_SCHEMA")
        previous = row.at
        seen, sides = set(), {1: 0, -1: 0}
        for level in row.levels:
            require(type(level) is tuple and len(level) == 3
                    and all(type(v) is int for v in level) and level[0] in sides
                    and 0 < level[1] <= I64 and 0 <= level[2] <= I64
                    and level[:2] not in seen, "CHECKPOINT_LEVEL_SCHEMA")
            seen.add(level[:2])
            sides[level[0]] += 1
        total += len(row.levels)
        require(max(sides.values()) <= 400 and total <= 1_000_000, "CHECKPOINT_LEVEL_BOUND")
    return rows


class _Output:
    def __init__(self):
        self.value, self.sealed = None, False

    def seal(self, output):
        require(not self.sealed, "PREPARATION_OUTPUT_ALREADY_SET")
        self.value, self.sealed = output, True


class PreparationProgress:
    """One create-only journal; at most two reads, each reserving its full cap."""
    def __init__(self, output):
        self.root = absolute(output)
        self.store = BlobStore(self.root / "blobs", max_store_bytes=MAX_STORE_BYTES)
        self.events, self.stages, self.windows, self.active_reads = [], {}, {}, {}
        header = dict(format=FORMAT, historical_decompression_upper_debit=HISTORICAL_DEBIT,
                      per_read_expansion_cap=MAX_READ_BYTES,
                      normalized_expansion_cap=MAX_NORMALIZED_BYTES, max_read_intents=2)
        with directory(self.root, create=True) as parent:
            names = []
            with os.scandir(parent) as entries:
                for entry in entries:
                    names.append(entry.name)
                    require(len(names) <= MAX_EVENTS + 2, "PREPARATION_JOURNAL_BOUND")
            require(all(name in {"progress.json", "blobs"}
                        or re.fullmatch(r"event-[0-9]{4}\.json", name) for name in names),
                    "PREPARATION_UNKNOWN_MEMBER")
        if "progress.json" not in names:
            require(not names, "PREPARATION_MISSING_HEADER")
            try:
                write_file(self.root, "progress.json", json_bytes(header))
            except FileExistsError:
                pass
        require(json_object(read_file(self.root, "progress.json", MAX_RECEIPT_BYTES)) == header,
                "PREPARATION_HEADER_IDENTITY")
        self.head = _digest(header)
        event_names = sorted(name for name in names if name.startswith("event-"))
        require(event_names == [f"event-{n:04d}.json" for n in range(len(event_names))]
                and len(event_names) <= MAX_EVENTS, "PREPARATION_JOURNAL_GAP_OR_BOUND")
        for name in event_names:
            event = json_object(read_file(self.root, name, MAX_RECEIPT_BYTES))
            key = self._check_event(event)
            self._accept(event, key)

    def _key(self, window_id, value):
        key = _check_identity(window_id, value)
        require(self.windows.get(window_id, key) == key, "PREPARATION_IDENTITY_MISMATCH")
        return key

    def summary(self):
        reads = [stage for (_, name), stage in self.stages.items() if name == READ]
        complete = [stage for stage in reads if stage.get("end", {}).get("state") == "SEALED"]
        measured = sum(stage["end"]["data"]["expanded_bytes"] for stage in complete)
        reserved = sum(stage["start"]["data"]["reserved_bytes"] for stage in reads if stage not in complete)
        return dict(historical_decompression_upper_debit=HISTORICAL_DEBIT,
                    normalized_expanded_bytes=measured, normalized_reserved_bytes=reserved,
                    cumulative_decompression_upper_debit=HISTORICAL_DEBIT + measured + reserved,
                    read_intents=len(reads), completed_reads=len(complete), journal_head_sha256=self.head)

    def _check_ref(self, ref):
        validate_ref(ref, "request")
        require(ref["raw_bytes"] <= MAX_CHECKPOINT_BYTES
                and ref["encoded_bytes"] <= MAX_STORE_BYTES, "PREPARATION_CHECKPOINT_BOUND")

    def _check_event(self, event):
        require(set(event) == {"sequence", "previous_sha256", "sha256", "identity", "phase",
                               "state", "time_ns", "elapsed_ns", "data"}, "PREPARATION_EVENT_SCHEMA")
        body = {k: v for k, v in event.items() if k != "sha256"}
        require(type(event["sequence"]) is int and event["sequence"] == len(self.events)
                and event["previous_sha256"] == self.head and event["sha256"] == _digest(body),
                "PREPARATION_CHAIN_HASH")
        require(type(event["phase"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", event["phase"])
                and type(event["time_ns"]) is int and event["time_ns"] > 0
                and type(event["elapsed_ns"]) is int and event["elapsed_ns"] >= 0
                and type(event["data"]) is dict, "PREPARATION_EVENT_SCHEMA")
        value, phase, state, data = (event[k] for k in ("identity", "phase", "state", "data"))
        key = "global" if value is None else self._key(value["window"]["window_id"], value)
        stage = self.stages.get((key, phase))
        if state == "STARTED":
            require(stage is None and event["elapsed_ns"] == 0, "PREPARATION_STAGE_ALREADY_STARTED")
            if phase == READ:
                status = self.summary()
                require(value is not None and status["read_intents"] < 2
                        and status["normalized_expanded_bytes"] + status["normalized_reserved_bytes"]
                        + MAX_READ_BYTES <= MAX_NORMALIZED_BYTES
                        and data == dict(reserved_bytes=MAX_READ_BYTES,
                            cumulative_decompression_upper_debit=status["cumulative_decompression_upper_debit"]
                            + MAX_READ_BYTES), "PREPARATION_READ_BUDGET")
            else:
                require(not data, "PREPARATION_STAGE_SCHEMA")
        else:
            require(stage is not None and "end" not in stage, "PREPARATION_STAGE_NOT_ACTIVE")
            if state == "SEALED":
                if phase == READ:
                    require(set(data) == {"rows_ref", "expanded_bytes", "row_count", "crc_validated",
                                          "count_validated", "cumulative_decompression_upper_debit"}
                            and type(data["expanded_bytes"]) is int
                            and 0 < data["expanded_bytes"] <= stage["start"]["data"]["reserved_bytes"]
                            and type(data["row_count"]) is int and data["row_count"] == value["window"]["book_rows"]
                            and data["crc_validated"] is True and data["count_validated"] is True
                            and data["cumulative_decompression_upper_debit"] ==
                            self.summary()["cumulative_decompression_upper_debit"] - MAX_READ_BYTES
                            + data["expanded_bytes"], "PREPARATION_READ_COMPLETION")
                    self._check_ref(data["rows_ref"])
                else:
                    require(set(data) == {"output_ref"}, "PREPARATION_STAGE_SCHEMA")
                    self._check_ref(data["output_ref"])
            else:
                require(state in {"FAILED", "INTERRUPTED"} and set(data) == {"error_type"}
                        and type(data["error_type"]) is str and 0 < len(data["error_type"]) <= 100,
                        "PREPARATION_STAGE_FAILURE_SCHEMA")
        return key

    def _accept(self, event, key):
        if event["identity"] is not None:
            self.windows[event["identity"]["window"]["window_id"]] = key
        pair = key, event["phase"]
        if event["state"] == "STARTED":
            self.stages[pair] = dict(start=event)
        else:
            self.stages[pair]["end"] = event
        self.events.append(event)
        self.head = event["sha256"]

    def _record(self, value, phase, state, data, started=None):
        require(len(self.events) < MAX_EVENTS, "PREPARATION_JOURNAL_BOUND")
        body = dict(sequence=len(self.events), previous_sha256=self.head, identity=value,
                    phase=phase, state=state, time_ns=time.time_ns(),
                    elapsed_ns=0 if started is None else time.monotonic_ns() - started, data=data)
        event = dict(body, sha256=_digest(body))
        raw = json_bytes(event)
        require(len(raw) <= MAX_RECEIPT_BYTES, "PREPARATION_RECEIPT_BOUND")
        key = self._check_event(event)
        write_file(self.root, f"event-{len(self.events):04d}.json", raw)
        self._accept(json_object(raw), key)

    def reserve(self, window_id, value, max_expanded_bytes=MAX_READ_BYTES):
        """Persist/fsync the complete per-window allowance BEFORE gzip.open."""
        require(type(max_expanded_bytes) is int and max_expanded_bytes == MAX_READ_BYTES,
                "PREPARATION_FIXED_READ_CAP")
        key = self._key(window_id, value)
        require((key, READ) not in self.stages, "PREPARATION_READ_ALREADY_ATTEMPTED_NO_RETRY")
        self._record(value, READ, "STARTED", dict(reserved_bytes=MAX_READ_BYTES,
            cumulative_decompression_upper_debit=self.summary()["cumulative_decompression_upper_debit"]
            + MAX_READ_BYTES))
        self.active_reads[key] = time.monotonic_ns()
        return MAX_READ_BYTES

    reserve_read = reserve

    def complete_read(self, window_id, value, rows, expanded_bytes, *,
                      crc_validated=True, count_validated=True):
        """Seal parsed Rows after validated EOF, before bootstrap/lowering work."""
        key = self._key(window_id, value)
        require(key in self.active_reads, "PREPARATION_READ_NOT_OWNED")
        require(type(expanded_bytes) is int and 0 < expanded_bytes <= MAX_READ_BYTES
                and crc_validated is True and count_validated is True, "PREPARATION_READ_COMPLETION")
        _validate_rows(rows, value["window"])
        payload = dict(format=FORMAT, identity_sha256=key, lineage=value["window"]["lineage_descriptor"],
                       rows=[[r.row, r.at, r.kind, r.levels, r.member] for r in rows])
        raw = json_bytes(payload)
        require(len(raw) <= MAX_CHECKPOINT_BYTES, "PREPARATION_CHECKPOINT_BOUND")
        ref = self.store.put(raw)
        self._record(value, READ, "SEALED", dict(rows_ref=ref, expanded_bytes=expanded_bytes,
            row_count=len(rows), crc_validated=True, count_validated=True,
            cumulative_decompression_upper_debit=self.summary()["cumulative_decompression_upper_debit"]
            - MAX_READ_BYTES + expanded_bytes), self.active_reads[key])
        del self.active_reads[key]

    def fail_read(self, window_id, value, error):
        key = self._key(window_id, value)
        require(key in self.active_reads, "PREPARATION_READ_NOT_OWNED")
        self._failure(value, READ, error, self.active_reads[key])
        del self.active_reads[key]

    def _failure(self, value, phase, error, started):
        state = "INTERRUPTED" if isinstance(error, (KeyboardInterrupt, SystemExit)) else "FAILED"
        self._record(value, phase, state, dict(error_type=type(error).__name__), started)

    def _sealed(self, key, phase):
        stage = self.stages.get((key, phase))
        if stage is None:
            return None
        require(stage.get("end", {}).get("state") == "SEALED",
                "PREPARATION_INCOMPLETE_OR_FAILED_NO_RETRY")
        return stage["end"]["data"]

    def load_rows(self, window_id, value):
        from .source import Row
        key = self._key(window_id, value)
        sealed = self._sealed(key, READ)
        if sealed is None:
            return None
        payload = json_object(self.store.get(sealed["rows_ref"]))
        require(set(payload) == {"format", "identity_sha256", "lineage", "rows"}
                and payload["format"] == FORMAT and payload["identity_sha256"] == key
                and payload["lineage"] == value["window"]["lineage_descriptor"]
                and type(payload["rows"]) is list and len(payload["rows"]) == value["window"]["book_rows"],
                "CHECKPOINT_IDENTITY_OR_SCHEMA")
        rows = []
        for row in payload["rows"]:
            require(type(row) is list and len(row) == 5 and type(row[3]) is list and len(row[3]) <= 800
                    and all(type(level) is list and len(level) == 3 for level in row[3]),
                    "CHECKPOINT_ROW_SCHEMA")
            rows.append(Row(row[0], row[1], row[2], tuple(tuple(level) for level in row[3]), row[4]))
        return _validate_rows(tuple(rows), value["window"])

    @contextmanager
    def stage(self, name, identity=None):
        """Durable start/timing/failure receipts; optionally stage.seal(JSON output)."""
        require(name != READ, "PREPARATION_RESERVED_STAGE")
        self._record(identity, name, "STARTED", {})
        started, output = time.monotonic_ns(), _Output()
        try:
            yield output
            raw = json_bytes(dict(output=output.value))
            require(len(raw) <= MAX_CHECKPOINT_BYTES, "PREPARATION_CHECKPOINT_BOUND")
            ref = self.store.put(raw)
            self._record(identity, name, "SEALED", dict(output_ref=ref), started)
        except BaseException as error:
            self._failure(identity, name, error, started)
            raise

    def load_stage(self, name, identity=None):
        key = "global" if identity is None else self._key(identity["window"]["window_id"], identity)
        sealed = self._sealed(key, name)
        if sealed is None:
            return None
        payload = json_object(self.store.get(sealed["output_ref"]))
        require(set(payload) == {"output"}, "PREPARATION_OUTPUT_SCHEMA")
        return payload["output"]
