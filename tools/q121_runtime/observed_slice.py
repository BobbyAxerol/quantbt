"""One bounded public capture, then offline normalization of its immutable raw.

Run from the repository root with its existing tooling environment::

    python -m tools.q121_runtime.observed_slice --capture
    python -m tools.q121_runtime.observed_slice --normalize attempt-001

There are no retries, endpoint overrides, credentials, cleanup, or per-trial
downloads. Main owns host/disk preflight, execution, proof consumption and final
host-checked cleanup. A completed capture blocks further acquisition even if its
later normalization fails. Capture success alone is not observed admission.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import socket
import ssl
import stat
import time
from urllib import error as urlerror
from urllib import request

from .observed_binance import (
    ATTEMPT_BYTES, CAPTURE_BYTES, DEPTH_STREAM, MAX_ATTEMPTS, MAX_RAW_BYTES,
    SliceError, decode, integer, normalize_messages,
)
from .owner import runtime_owner


ROOT = Path(__file__).resolve().parents[2]
LANE = Path(".maturin/q121-09/attempt-001")
RAW_RELATIVE = LANE / "scratch/observed-raw"
RETAINED_RELATIVE = LANE / "observed-slice"
WS_URL = "wss://data-stream.binance.vision/stream?streams=ethusdt@depth@100ms/ethusdt@trade"
DEPTH_URL = "https://data-api.binance.vision/api/v3/depth?symbol=ETHUSDT&limit=100"
INFO_URL = "https://data-api.binance.vision/api/v3/exchangeInfo?symbol=ETHUSDT"
ENDPOINTS = {"websocket": WS_URL, "depth": DEPTH_URL, "exchange_info": INFO_URL}
DOCS_URL = "https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams"
DEFAULT_SECONDS = 15
HARD_SECONDS = 60


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _directory(root: Path, relative: Path, *, exclusive: bool = False) -> Path:
    """Reject symlinked path components instead of resolving outside the lane."""
    if relative.is_absolute() or ".." in relative.parts or root.is_symlink():
        raise SliceError("unsafe_output_path")
    current = root
    for index, part in enumerate(relative.parts):
        current = current / part
        try:
            current.mkdir(mode=0o700)
        except FileExistsError:
            if exclusive and index == len(relative.parts) - 1:
                raise SliceError("immutable_output_already_exists") from None
        if not stat.S_ISDIR(current.lstat().st_mode):
            raise SliceError("symlink_or_nondirectory_output_component")
    return current


def _write_new(path: Path, payload: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
        os.fchmod(stream.fileno(), 0o400)
    parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)


def _read(path: Path, maximum: int = ATTEMPT_BYTES) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > maximum:
            raise SliceError("unsafe_or_oversize_input_file")
        payload = stream.read(maximum + 1)
    if len(payload) > maximum:
        raise SliceError("input_file_budget_exceeded")
    return payload


def _reserve_attempt(root: Path) -> tuple[str, Path, Path]:
    retained = _directory(root, RETAINED_RELATIVE)
    for number in range(1, MAX_ATTEMPTS + 1):
        directory = retained / f"attempt-{number:03d}"
        if directory.is_symlink():
            raise SliceError("symlinked_attempt_reservation")
        if not directory.exists():
            continue
        if not stat.S_ISDIR(directory.lstat().st_mode):
            raise SliceError("nondirectory_attempt_reservation")
        existing = directory / "capture.json"
        if existing.is_symlink():
            raise SliceError("symlinked_capture_manifest")
        if existing.exists() and decode(_read(existing)).get("status") == "CAPTURED_NOT_ADMITTED":
            raise SliceError("first_actual_capture_already_preserved_use_normalize")
    for number in range(1, MAX_ATTEMPTS + 1):
        name = f"attempt-{number:03d}"
        try:
            receipt_dir = _directory(root, RETAINED_RELATIVE / name, exclusive=True)
        except SliceError as error:
            if error.code == "immutable_output_already_exists":
                continue
            raise
        # The directory itself consumes the attempt, even after a crash before
        # this reservation is written, and survives raw scratch deletion.
        _write_new(receipt_dir / "reservation.json", _json_bytes({
            "schema": "quantbt.q12109.public_slice_reservation.v1", "attempt": name,
            "reserved_utc_ns": time.time_ns(), "reserved_raw_and_proof_bytes": ATTEMPT_BYTES,
            "aggregate_reserved_ceiling_bytes": ATTEMPT_BYTES * MAX_ATTEMPTS,
            "maximum_raw_total_bytes": MAX_RAW_BYTES, "automatic_retries": 0,
        }))
        try:
            raw = _directory(root, RAW_RELATIVE / name, exclusive=True)
        except (OSError, SliceError) as error:
            _write_new(receipt_dir / "capture.json", _json_bytes({
                "status": "FAILED", "attempt": name, "error": _safe_error(error),
                "network_started": False, "ended_utc_ns": time.time_ns(),
            }))
            raise
        return name, raw, receipt_dir
    raise SliceError("three_attempt_lifetime_cap_exhausted")


def _safe_error(error: BaseException) -> dict:
    """Never serialize exception repr/args, headers, URLs, environment or traces.

    Preserve exact OS errno, HTTP/WS status and controlled parser codes. The
    associated raw public response (if available) remains hashed in the journal.
    """
    result = {"type": type(error).__name__}
    if isinstance(error, SliceError):
        result["code"] = error.code
        if error.facts:
            result["facts"] = {key: value for key, value in error.facts.items()
                               if type(value) is int or value is None}
    if isinstance(error, OSError) and type(error.errno) is int:
        result["errno"] = error.errno
    if isinstance(error, urlerror.HTTPError):
        result["http_status"] = error.code
    status_code = getattr(error, "status_code", None)
    if type(status_code) is int:
        result["websocket_http_status"] = status_code
    if isinstance(error, urlerror.URLError) and isinstance(error.reason, BaseException):
        result["reason"] = _safe_error(error.reason)
    if isinstance(error, ssl.SSLCertVerificationError):
        result["certificate_verify_code"] = error.verify_code
    if isinstance(error, ModuleNotFoundError) and error.name == "websocket":
        result["missing_dependency"] = "websocket-client"
    return result


class Journal:
    def __init__(self, raw: Path, origin: int):
        self.raw = raw
        self.origin = origin
        self.payloads = (raw / "payloads.bin").open("xb", buffering=0)
        self.index = (raw / "receipts.jsonl").open("xb", buffering=0)
        self.used = self.count = self.offset = 0
        self.ws_count = self.depth_count = self.trade_count = 0

    def stamp(self) -> dict:
        return {"recv_ts_ns": time.time_ns(),
                "recv_mono_offset_ns": time.monotonic_ns() - self.origin}

    def append(self, kind: str, payload: bytes, stamp: dict, **extra: object) -> None:
        ws_counter = self.ws_count + 1 if kind == "websocket" else 1
        row = {"kind": kind, "raw_record_index": self.count + 1,
               "transport_counter": ws_counter, "offset": self.offset,
               "transport_scope": "COMBINED_WEBSOCKET_CONNECTION" if kind == "websocket" else f"SINGLE_PUBLIC_REST_{kind.upper()}_RESPONSE",
               "length": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
               **stamp, **extra}
        index = _json_bytes(row)
        if self.used + len(payload) + len(index) > CAPTURE_BYTES:
            raise SliceError("capture_byte_budget_exhausted")
        for stream, content in ((self.payloads, payload), (self.index, index)):
            remaining = memoryview(content)
            while remaining:
                written = stream.write(remaining)
                if not written:
                    raise SliceError("raw_journal_write_made_no_progress")
                remaining = remaining[written:]
        self.used += len(payload) + len(index)
        self.offset += len(payload)
        self.count += 1
        if kind == "websocket":
            self.ws_count += 1

    def sync(self) -> None:
        for stream in (self.payloads, self.index):
            os.fsync(stream.fileno())

    def close(self) -> None:
        for stream in (self.payloads, self.index):
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), 0o400)
            stream.close()


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SliceError("public_rest_redirect_rejected")


class _LimitedSocket:
    """Bound websocket-client frame buffering, including fragmented messages."""

    def __init__(self, sock: ssl.SSLSocket):
        self.sock = sock
        self.remaining = CAPTURE_BYTES

    def recv(self, length: int, *args) -> bytes:
        if self.remaining <= 0:
            raise SliceError("websocket_wire_byte_budget_exhausted")
        data = self.sock.recv(min(length, self.remaining), *args)
        self.remaining -= len(data)
        return data

    def __getattr__(self, name):
        return getattr(self.sock, name)


def _worker(raw_text: str, origin: int, deadline: int, connection) -> None:
    """A killable I/O worker makes DNS/SSL/library stalls obey the hard budget."""
    import queue
    import threading

    journal = ws = tls = None
    websocket_connection_attempts = 0
    outcome = {"status": "FAILED", "error": {"code": "worker_not_completed"}}
    phase = "initialization"
    try:
        import websocket  # Existing websocket-client; no installer or fallback.

        journal = Journal(Path(raw_text), origin)
        phase = "websocket_connect"
        timeout = max(0.05, (deadline - time.monotonic_ns()) / 1_000_000_000)
        if time.monotonic_ns() >= deadline:
            raise SliceError("capture_deadline_before_connect")
        websocket_connection_attempts = 1
        plain = socket.create_connection(("data-stream.binance.vision", 443), timeout=timeout)
        try:
            tls = ssl.create_default_context().wrap_socket(plain, server_hostname="data-stream.binance.vision")
        except BaseException:
            plain.close()
            raise
        # Supplying the connected TLS socket avoids websocket-client's proxy
        # environment discovery. urllib's explicit empty proxy map does likewise.
        ws = websocket.WebSocket(enable_multithread=False)
        ws.connect(WS_URL, socket=_LimitedSocket(tls), timeout=timeout,
                   redirect_limit=0, http_no_proxy=["*"], header=[])
        if ws.getstatus() != 101:
            raise SliceError("public_websocket_upgrade_not_101")
        ws.settimeout(0.2)
        results = queue.Queue(maxsize=3)
        rest_started = False
        rest_done = False

        def rest_once():
            opener = request.build_opener(request.ProxyHandler({}), _NoRedirect())
            total = 0
            try:
                for kind, url in (("depth", DEPTH_URL), ("exchange_info", INFO_URL)):
                    start = time.monotonic_ns() - origin
                    start_utc = time.time_ns()
                    remaining = (deadline - time.monotonic_ns()) / 1_000_000_000
                    if remaining <= 0:
                        raise SliceError("capture_deadline_during_rest")
                    req = request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "identity"}, method="GET")
                    response = None
                    try:
                        response = opener.open(req, timeout=remaining)
                        status = response.status
                    except urlerror.HTTPError as error:
                        response = error
                        status = error.code
                    try:
                        chunks = []
                        while True:
                            if time.monotonic_ns() >= deadline:
                                raise SliceError("capture_deadline_during_rest")
                            if total >= CAPTURE_BYTES:
                                raise SliceError("rest_body_byte_budget_exhausted")
                            chunk = response.read(min(16384, CAPTURE_BYTES - total))
                            if not chunk:
                                break
                            total += len(chunk)
                            if total > CAPTURE_BYTES:
                                raise SliceError("rest_body_byte_budget_exhausted")
                            chunks.append(chunk)
                        stamp = journal.stamp()
                    finally:
                        response.close()
                    results.put((kind, b"".join(chunks), stamp,
                                 {"http_status": status, "request_started_mono_offset_ns": start,
                                  "request_started_utc_ns": start_utc}))
                    if status != 200:
                        raise SliceError(f"public_rest_http_status:{status}")
                results.put(("done", None, None, None))
            except BaseException as error:
                results.put(("error", _safe_error(error), None, None))

        phase = "buffer_diff_before_snapshot"
        while time.monotonic_ns() < deadline:
            while not results.empty():
                kind, payload, stamp, extra = results.get_nowait()
                if kind == "error":
                    outcome["error"] = payload
                    raise SliceError("public_rest_request_failed")
                if kind == "done":
                    rest_done = True
                else:
                    journal.append(kind, payload, stamp, **extra)
            try:
                opcode, payload = ws.recv_data(control_frame=True)
            except websocket.WebSocketTimeoutException:
                continue
            if opcode in (websocket.ABNF.OPCODE_PING, websocket.ABNF.OPCODE_PONG):
                continue
            if opcode == websocket.ABNF.OPCODE_CLOSE:
                raise SliceError("public_websocket_closed")
            if opcode != websocket.ABNF.OPCODE_TEXT or not isinstance(payload, bytes):
                raise SliceError("unexpected_websocket_opcode_or_payload")
            stamp = journal.stamp()
            journal.append("websocket", payload, stamp)
            envelope = decode(payload)
            stream = envelope.get("stream")
            if stream == DEPTH_STREAM:
                journal.depth_count += 1
                if not rest_started:
                    # The first complete diff is already durable before even
                    # issuing the snapshot request; keep draining while it runs.
                    rest_started = True
                    journal.sync()
                    phase = "buffering_diffs_during_public_rest"
                    threading.Thread(target=rest_once, daemon=True).start()
            elif stream == "ethusdt@trade":
                journal.trade_count += 1
            else:
                raise SliceError("unexpected_stream")
        if not rest_done or journal.depth_count < 2:
            raise SliceError("missing_snapshot_rules_or_depth_updates")
        outcome = {"status": "CAPTURED_NOT_ADMITTED", "raw_websocket_messages": journal.ws_count,
                   "raw_depth_messages": journal.depth_count, "raw_trade_messages": journal.trade_count,
                   "raw_record_count": journal.count, "capture_bytes": journal.used}
    except BaseException as error:
        outcome = {**outcome, "status": "FAILED", "phase": phase,
                   "error": outcome.get("error") if isinstance(error, SliceError) and error.code == "public_rest_request_failed"
                   else _safe_error(error)}
    finally:
        if journal is not None:
            outcome.update({"raw_websocket_messages": journal.ws_count,
                            "raw_depth_messages": journal.depth_count,
                            "raw_trade_messages": journal.trade_count,
                            "raw_record_count": journal.count, "capture_bytes": journal.used})
        close_errors = []
        closers = ([ws.abort] if ws is not None else [])
        closers += [tls.close] if tls is not None else []
        closers += [journal.close] if journal is not None else []
        for close in closers:
            try:
                close()
            except BaseException as error:
                close_errors.append(_safe_error(error))
        if close_errors:
            outcome = {**outcome, "status": "FAILED", "close_errors": close_errors}
        outcome["ended_utc_ns"] = time.time_ns()
        outcome["elapsed_monotonic_ns"] = time.monotonic_ns() - origin
        outcome["websocket_connection_attempts"] = websocket_connection_attempts
        connection.send(outcome)
        connection.close()


def _inventory(raw: Path) -> tuple[list[dict], int]:
    files = []
    total = 0
    for path in sorted(raw.iterdir()):
        payload = _read(path)
        total += len(payload)
        if total > ATTEMPT_BYTES:
            raise SliceError("attempt_raw_total_budget_exceeded")
        files.append({"name": path.name, "bytes": len(payload),
                      "sha256": hashlib.sha256(payload).hexdigest()})
        path.chmod(0o400)
    return files, total


def capture(*, seconds: int = DEFAULT_SECONDS) -> tuple[dict, int]:
    integer(seconds, "seconds", minimum=2)
    if seconds > HARD_SECONDS:
        raise SliceError("capture_duration_above_sixty_seconds")
    name, raw, retained = _reserve_attempt(ROOT)
    started = time.time_ns()
    origin = time.monotonic_ns()
    # Reserve a second for orderly close; the parent kills stalled network I/O.
    deadline = origin + (seconds - 1) * 1_000_000_000
    process = receive = send = None
    outcome = {"status": "FAILED", "error": {"code": "capture_not_started"}}
    try:
        context = multiprocessing.get_context("spawn")
        receive, send = context.Pipe(duplex=False)
        process = context.Process(target=_worker, args=(str(raw), origin, deadline, send), daemon=True)
        process.start()
        send.close()
        process.join(timeout=max(0, seconds - 0.25 - (time.monotonic_ns() - origin) / 1_000_000_000))
        if process.is_alive():
            process.terminate()
            process.join(timeout=0.25)
            if process.is_alive():
                process.kill()
                process.join()
            outcome["error"] = {"code": "hard_capture_deadline", "child_exitcode": process.exitcode}
        elif receive.poll():
            outcome = receive.recv()
            if process.exitcode != 0:
                outcome = {**outcome, "status": "FAILED",
                           "error": {"code": "worker_nonzero_exit", "child_exitcode": process.exitcode}}
        else:
            outcome["error"] = {"code": "worker_exited_without_receipt", "child_exitcode": process.exitcode}
    except BaseException as error:
        if process is not None and process.pid is not None and process.is_alive():
            process.kill()
            process.join()
        outcome = {"status": "FAILED", "error": _safe_error(error)}
    finally:
        if send is not None:
            send.close()
        if receive is not None:
            receive.close()
    try:
        files, total = _inventory(raw)
    except Exception as error:
        files, total = [], None
        outcome = {**outcome, "status": "FAILED", "inventory_error": _safe_error(error)}
    manifest = {
        "schema": "quantbt.q12109.public_slice_capture.v1", "attempt": name, **outcome,
        "started_utc_ns": started, "completed_utc_ns": time.time_ns(),
        "elapsed_monotonic_ns": time.monotonic_ns() - origin,
        "monotonic_origin_ns": origin, "duration_limit_seconds": seconds,
        "endpoints": ENDPOINTS, "docs_reference": DOCS_URL,
        "docs_review": "OWNER_REPORTED_CURRENT_OFFICIAL_DOCS_REVIEW; NOT_FETCHED_BY_THIS_TOOL",
        "raw_root": str(RAW_RELATIVE / name), "files": files, "raw_total_bytes": total,
        "capture_file_ceiling_bytes": CAPTURE_BYTES, "raw_and_proof_reservation_bytes": ATTEMPT_BYTES,
        "aggregate_ceiling_bytes": MAX_RAW_BYTES, "maximum_attempts_across_invocations": MAX_ATTEMPTS,
        "automatic_retries": 0, "maximum_websocket_connections_this_attempt": 1,
        "credentials": False, "private_endpoints": False, "proxy_environment_used": False,
        "raw_representation": "EXACT_APPLICATION_PAYLOAD_BYTES_NOT_TLS_OR_WEBSOCKET_WIRE_FRAMES",
        "snapshot_sequence_admission": "NOT_YET_NORMALIZED", "cleanup": "NOT_PERFORMED_MAIN_HOST_CHECK_REQUIRED",
        "actual_depth_row_count": None,
        "row_count_status": "REQUIRES_OFFLINE_NORMALIZATION; RAW_MESSAGE_COUNTS_ARE_NOT_LEVEL_ROWS",
    }
    _write_new(retained / "capture.json", _json_bytes(manifest))
    return manifest, 0 if manifest["status"] == "CAPTURED_NOT_ADMITTED" else 1


def _load_records(raw: Path, manifest: dict) -> tuple[dict, dict, list[dict]]:
    expected = manifest.get("files")
    if (not isinstance(expected, list) or len(expected) != 2
            or not all(isinstance(row, dict) for row in expected)
            or {row.get("name") for row in expected} != {"payloads.bin", "receipts.jsonl"}):
        raise SliceError("capture_inventory_missing_or_unexpected")
    if {path.name for path in raw.iterdir()} != {"payloads.bin", "receipts.jsonl"}:
        raise SliceError("unregistered_raw_artifact")
    content = {}
    for row in expected:
        payload = _read(raw / row["name"])
        if len(payload) != row.get("bytes") or hashlib.sha256(payload).hexdigest() != row.get("sha256"):
            raise SliceError("raw_capture_hash_or_length_mismatch")
        content[row["name"]] = payload
    if sum(map(len, content.values())) > CAPTURE_BYTES:
        raise SliceError("captured_files_over_budget")
    offset = 0
    records = []
    rest = {}
    for number, line in enumerate(content["receipts.jsonl"].splitlines(), 1):
        row = decode(line)
        length = integer(row.get("length"), "length", minimum=1)
        if (integer(row.get("offset"), "offset") != offset
                or integer(row.get("raw_record_index"), "raw_record_index", minimum=1) != number):
            raise SliceError("journal_offset_or_record_index")
        for field, minimum in (("transport_counter", 1), ("recv_ts_ns", 1), ("recv_mono_offset_ns", 0)):
            integer(row.get(field), field, minimum=minimum)
        payload = content["payloads.bin"][offset:offset + length]
        if len(payload) != length or hashlib.sha256(payload).hexdigest() != row.get("sha256"):
            raise SliceError("journal_payload_hash_or_length")
        row["payload"] = payload
        offset += length
        kind = row.get("kind")
        if kind == "websocket":
            records.append(row)
        elif kind in ("depth", "exchange_info") and kind not in rest:
            if integer(row.get("http_status"), "http_status") != 200:
                raise SliceError("journal_non_success_rest")
            integer(row.get("request_started_mono_offset_ns"), "request_started_mono_offset_ns")
            rest[kind] = row
        else:
            raise SliceError("journal_rest_or_kind_invalid")
    if offset != len(content["payloads.bin"]) or set(rest) != {"depth", "exchange_info"}:
        raise SliceError("missing_rest_snapshot_or_rules_or_unindexed_bytes")
    return rest["exchange_info"], rest["depth"], records


def normalize(target: str | Path, *, requested_levels: int = 10, root: Path = ROOT) -> tuple[dict, int]:
    target = Path(target)
    names = {f"attempt-{number:03d}" for number in range(1, MAX_ATTEMPTS + 1)}
    name = target.name
    if name not in names:
        raise SliceError("unknown_attempt_name")
    raw = root / RAW_RELATIVE / name
    if target != Path(name) and target.absolute() != raw.absolute():
        raise SliceError("normalize_requires_exact_registered_raw_root")
    retained = root / RETAINED_RELATIVE / name
    # Existing paths only: no normalization creates a new capture reservation.
    for relative in (RAW_RELATIVE / name, RETAINED_RELATIVE / name):
        current = root
        for part in relative.parts:
            current = current / part
            if not stat.S_ISDIR(current.lstat().st_mode):
                raise SliceError("unsafe_existing_capture_directory")
    result_path = retained / "normalization.json"
    if result_path.exists() or (raw / "normalized-proof.json").exists():
        raise SliceError("immutable_normalization_already_exists")
    result = {"schema": "quantbt.q12109.public_slice_normalization.v1", "attempt": name,
              "status": "FAILED", "endpoints": ENDPOINTS, "raw_root": str(RAW_RELATIVE / name),
              "started_utc_ns": time.time_ns(), "cleanup": "NOT_PERFORMED_MAIN_HOST_CHECK_REQUIRED",
              "sequence_admission": {"snapshot_admitted": False, "initial_bridge_admitted": False,
                                     "contiguous_depth_chain": False},
              "counts": None, "coverage": {"status": "NOT_ADMITTED", "requested_levels_per_side": requested_levels}}
    try:
        capture_payload = _read(retained / "capture.json")
        manifest = decode(capture_payload)
        result["capture_manifest_sha256"] = hashlib.sha256(capture_payload).hexdigest()
        result["raw_files"] = manifest.get("files")
        result["capture_message_counts"] = {key: manifest.get(key) for key in (
            "raw_record_count", "raw_websocket_messages", "raw_depth_messages", "raw_trade_messages")}
        if (manifest.get("schema") != "quantbt.q12109.public_slice_capture.v1"
                or manifest.get("status") != "CAPTURED_NOT_ADMITTED"
                or manifest.get("attempt") != name or manifest.get("endpoints") != ENDPOINTS
                or manifest.get("raw_root") != str(RAW_RELATIVE / name)):
            raise SliceError("actual_successful_capture_provenance_required")
        info, snapshot, messages = _load_records(raw, manifest)
        proof = normalize_messages(info["payload"], snapshot["payload"], snapshot, messages,
                                   requested_levels=requested_levels)
        for counter in ("raw_websocket_messages", "raw_depth_messages", "raw_trade_messages"):
            if integer(manifest.get(counter), counter) != proof["counts"][counter]:
                raise SliceError("capture_vs_normalized_message_count_mismatch")
        if integer(manifest.get("raw_record_count"), "raw_record_count") != len(messages) + 2:
            raise SliceError("capture_vs_journal_record_count_mismatch")
        proof["classification"] = "ACTUAL_PUBLIC_CAPTURE_NORMALIZED_TAKER_BOOK_ONLY"
        proof["source_epoch"] = {"venue": "BINANCE_SPOT", "symbol": "ETHUSDT", "capture_attempt": name,
                                 "snapshot_last_update_id": proof["starting_snapshot"]["last_update_id"]}
        proof["capture_manifest_sha256"] = result["capture_manifest_sha256"]
        proof["retrieval"] = {"capture_started_utc_ns": manifest["started_utc_ns"],
                              "capture_completed_utc_ns": manifest["completed_utc_ns"],
                              "exchange_info_recv_ts_ns": info["recv_ts_ns"],
                              "exchange_info_recv_mono_offset_ns": info["recv_mono_offset_ns"],
                              "snapshot_recv_ts_ns": snapshot["recv_ts_ns"], "endpoints": ENDPOINTS}
        payload = _json_bytes(proof)
        _, total = _inventory(raw)
        if total + len(payload) > ATTEMPT_BYTES:
            raise SliceError("raw_plus_compact_proof_budget_exceeded")
        _write_new(raw / "normalized-proof.json", payload)
        result.update({"status": "NORMALIZED_TAKER_BOOK_ONLY_NOT_FINANCIAL_PASS",
                       "proof": {"path": str(RAW_RELATIVE / name / "normalized-proof.json"),
                                 "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()},
                       "raw_files": manifest["files"], "counts": proof["counts"],
                       "sequence_admission": proof["sequence_admission"], "coverage": proof["coverage"],
                       "cadence": proof["cadence"], "clocks": proof["clocks"], "rules": proof["rules"],
                       "units": proof["units"], "retrieval": proof["retrieval"], "claims": proof["claims"],
                       "raw_plus_proof_bytes": total + len(payload),
                       "retention": "MAIN_MUST_RETAIN_COMPACT_PUBLIC_PROOF_BEFORE_HOST_CHECKED_RAW_CLEANUP"})
    except Exception as error:
        result["error"] = _safe_error(error)
    result["completed_utc_ns"] = time.time_ns()
    _write_new(result_path, _json_bytes(result))
    return result, 1 if result["status"] == "FAILED" else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--normalize", metavar="ATTEMPT_OR_EXACT_RAW_ROOT")
    parser.add_argument("--seconds", type=int, default=DEFAULT_SECONDS)
    parser.add_argument("--levels", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        if args.normalize and args.seconds != DEFAULT_SECONDS:
            raise SliceError("seconds_applies_only_to_capture")
        if args.capture and args.levels != 10:
            raise SliceError("levels_applies_only_to_normalize")
        _directory(ROOT, Path(".maturin"))
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q12109-observed-slice",
                           command=["observed_slice", "--capture" if args.capture else "--normalize"]):
            result, code = capture(seconds=args.seconds) if args.capture else normalize(args.normalize, requested_levels=args.levels)
    except Exception as error:
        result, code = {"status": "FAILED", "error": _safe_error(error)}, 1
    print(_json_bytes(result).decode("utf-8"), end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
