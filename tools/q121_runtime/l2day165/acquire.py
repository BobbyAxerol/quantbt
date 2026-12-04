"""Three source-pinned archive GETs; no redirects, retries or credential handling."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from http.client import HTTPSConnection, HTTPException, IncompleteRead
import json
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

from ..source165.metadata import save
from ..cold165.catalog import content_length
from .frame_guards import framing_error

PER_BODY = 192 * 1024**2
TOTAL = 224 * 1024**2
CHUNK = 256 * 1024


def validate_plan(plan, root):
    if (plan["maximum_requests"] != 3 or plan["maximum_body_bytes"] != TOTAL
            or plan["maximum_per_body_bytes"] != PER_BODY or plan["download_seconds"] != 600
            or len(plan["objects"]) != 3):
        raise ValueError("archive grant limits differ")
    source = root / plan["source_manifest"]
    if hashlib.sha256(source.read_bytes()).hexdigest() != plan["source_manifest_sha256"]:
        raise ValueError("catalog source manifest changed")
    catalog = json.loads(source.read_bytes())
    selected = [("book400", "ETH-USDT-L2orderbook-400lv-2026-11-04.tar.gz"),
                ("trades", "ETH-USDT-trades-2026-11-04.zip"),
                ("trades", "ETH-USDT-trades-2026-11-05.zip")]
    for index, (row, (kind, name)) in enumerate(zip(plan["objects"], selected), 1):
        item = next(x for x in catalog["data_objects"] if x["kind"] == kind and x["filename"] == name)
        parsed = urlsplit(row["url"])
        if (row["id"] != f"archive-{index:02d}" or row["kind"] != kind
                or row["filename"] != name or row["url"] != item["url"]
                or parsed.scheme != "https" or parsed.hostname != "static.okx.com"
                or parsed.port not in (None, 443) or parsed.username or parsed.password or parsed.fragment):
            raise ValueError("unregistered source archive")
        pin = item["catalog_body_sha256"]
        if pin != row["catalog_body_sha256"]:
            raise ValueError("archive catalog witness mismatch")
        witnesses = [root / p for p, sha in catalog["primary_response_pins"].items()
                     if sha == pin and p.endswith(".body")]
        if not witnesses or not any(hashlib.sha256(p.read_bytes()).hexdigest() == pin for p in witnesses):
            raise ValueError("retained catalog response missing or changed")


def copy_response(response, target, cap, deadline):
    """Bounded payload read; prefix/at-cap/declared mismatch never becomes complete."""
    headers = {key: response.getheader(key) for key in
               ("Content-Type", "Content-Length", "Transfer-Encoding", "Content-Encoding", "Date", "Last-Modified", "ETag", "Location")}
    declared = content_length(headers["Content-Length"])
    status = response.status
    count, digest, outcome = 0, hashlib.sha256(), "HTTP_FAILURE"
    with target.open("xb") as stream:
        invalid_frame = framing_error(headers)
        if invalid_frame:
            target.chmod(0o400)
            return invalid_frame, count, digest.hexdigest(), headers
        if status != 200:
            target.chmod(0o400)
            return "REDIRECT_NOT_FOLLOWED" if 300 <= status < 400 else outcome, count, digest.hexdigest(), headers
        if headers["Content-Encoding"] not in (None, "identity"):
            target.chmod(0o400)
            return "ENCODING_NOT_IDENTITY", count, digest.hexdigest(), headers
        if declared is not None and declared > cap:
            target.chmod(0o400)
            return "DECLARED_SIZE_EXCEEDS_CAP", count, digest.hexdigest(), headers
        while count < cap:
            if time.monotonic() >= deadline:
                outcome = "DEADLINE_PARTIAL"
                break
            size = min(CHUNK, cap - count)
            incomplete = False
            try:
                chunk = response.read(size)
            except IncompleteRead as error:
                chunk, incomplete = error.partial, True
            except (OSError, HTTPException):
                outcome = "READ_FAILURE_PARTIAL"
                break
            if len(chunk) > size:
                raise ValueError("transport returned more than reserved read")
            stream.write(chunk); digest.update(chunk); count += len(chunk)
            if incomplete:
                outcome = "INCOMPLETE_RESPONSE"
                break
            if not chunk:
                outcome = "COMPLETE" if declared is None or count == declared else "LENGTH_MISMATCH"
                break
            if declared is not None and count == declared:
                outcome = "COMPLETE"
                break
            if declared is not None and count > declared:
                outcome = "LENGTH_MISMATCH"
                break
        else:
            outcome = "BODY_AT_CAP_NOT_CERTIFIED_COMPLETE"
        stream.flush(); os.fsync(stream.fileno())
    target.chmod(0o400)
    return outcome, count, digest.hexdigest(), headers


class ArchiveGrant:
    def __init__(self, plan, root, output, *, connection=HTTPSConnection):
        validate_plan(plan, root)
        self.plan, self.output, self.connection = plan, Path(output), connection
        self.intents = [json.loads(p.read_bytes()) for p in self.output.glob("*.intent.json")]
        self.deadline = time.monotonic() + 580

    def fetch(self, row):
        if row not in self.plan["objects"]:
            raise ValueError("unregistered archive")
        if len(self.intents) >= 3 or any(x["object"]["url"] == row["url"] for x in self.intents):
            raise ValueError("archive allowance spent, no retry")
        records = [json.loads(p.read_bytes()) for p in self.output.glob("*.receipt.json")]
        if len(records) != len(self.intents) or any(x["status"] != "COMPLETE" for x in records):
            raise ValueError("previous incomplete/failed request held")
        remaining = TOTAL - sum(x["body_bytes"] for x in records)
        if remaining <= 0 or time.monotonic() >= self.deadline:
            raise ValueError("archive grant exhausted")
        intent = {"ordinal": len(self.intents) + 1, "object": row,
                  "maximum_body_bytes": min(PER_BODY, remaining),
                  "reserved_utc": datetime.now(timezone.utc).isoformat()}
        save(self.output / (row["id"] + ".intent.json"), intent); self.intents.append(intent)
        parsed = urlsplit(row["url"])
        target = self.output / (row["filename"] + ".payload")
        conn, count, sha, headers, code, error = None, 0, None, {}, None, None
        status = "TRANSPORT_FAILURE"
        started = time.monotonic()
        try:
            conn = self.connection(parsed.hostname, timeout=min(30, max(0.1, self.deadline - started)))
            conn.request("GET", parsed.path + ("?" + parsed.query if parsed.query else ""),
                         headers={"Accept-Encoding": "identity", "User-Agent": "QuantBT-Q121165-source-only"})
            response = conn.getresponse(); code = response.status
            status, count, sha, headers = copy_response(response, target, intent["maximum_body_bytes"], self.deadline)
        except (OSError, HTTPException, ValueError) as problem:
            error = type(problem).__name__
        finally:
            if conn is not None:
                conn.close()
            if target.exists() and sha is None:
                digest = hashlib.sha256()
                with target.open("rb") as stream:
                    for part in iter(lambda: stream.read(CHUNK), b""):
                        digest.update(part)
                count, sha = target.stat().st_size, digest.hexdigest()
                target.chmod(0o400)
            record = {"id": row["id"], "url": row["url"], "filename": row["filename"],
                      "status": status, "body_bytes": count, "sha256": sha,
                      "http_status": code, "headers": headers, "error": error,
                      "elapsed_seconds": time.monotonic() - started,
                      "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                      "historical_received_at": None, "archive_integrity": "NOT_CHECKED",
                      "path": str(target.relative_to(self.output))}
            save(self.output / (row["id"] + ".receipt.json"), record)
        return record
