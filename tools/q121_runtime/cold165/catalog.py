"""Read-only metadata probe with durable per-request reservations and byte caps."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from http.client import HTTPSConnection, HTTPException, IncompleteRead
import json
from pathlib import Path
import time
from urllib.parse import parse_qs, urlsplit

from .control import DOC, save


def content_length(value):
    if value is None:
        return None
    if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
        raise ValueError("invalid response Content-Length")
    return int(value)


def validate(row, plan):
    if row not in plan["objects"]:
        raise ValueError("unregistered catalog object")
    parsed = urlsplit(row["url"])
    host, path, query = parsed.hostname, parsed.path, parse_qs(parsed.query)
    read_only = (
        host == "raw.githubusercontent.com" and path == "/binance/binance-public-data/master/README.md" and not query
        or host == "data.binance.vision" and path == "/" and not query
        or host == "s3-ap-northeast-1.amazonaws.com" and path == "/data.binance.vision"
            and set(query) == {"list-type", "delimiter", "prefix", "max-keys"}
            and query["list-type"] == ["2"] and query["delimiter"] == ["/"]
            and query["max-keys"] in (["4"], ["32"])
            and len(query["prefix"]) == 1 and query["prefix"][0].startswith("data/spot/")
        or host == "www.okx.com" and path in {"/historical-data", "/docs-v5/en/", "/docs-v5/log_en/"} and not query
        or host == "www.okx.com" and path == "/api/v5/public/instruments"
            and query == {"instType": ["SPOT"], "instId": ["ETH-USDT"]})
    if (parsed.scheme != "https" or parsed.username or parsed.password
            or parsed.fragment or parsed.port not in (None, 443)
            or not read_only
            or parsed.path.lower().endswith((".zip", ".gz", ".csv", ".parquet"))):
        raise ValueError("only approved public metadata routes, never archives")
    if (type(row["maximum_bytes"]) is not int
            or not 0 < row["maximum_bytes"] <= plan["maximum_per_body_bytes"]):
        raise ValueError("invalid registered body cap")


def read_body(response, cap, deadline):
    headers = {name: response.getheader(name) for name in
               ("Content-Type", "Content-Length", "Content-Encoding", "Date", "ETag", "Last-Modified")}
    declared = content_length(headers["Content-Length"])
    code = response.status
    mime = (headers["Content-Type"] or "").split(";", 1)[0].strip().lower()
    if 300 <= code < 400:
        return "REDIRECT_NOT_FOLLOWED", b"", headers
    if headers["Content-Encoding"] not in (None, "identity"):
        return "ENCODING_NOT_IDENTITY_NOT_READ", b"", headers
    if mime in {"application/zip", "application/gzip", "application/octet-stream"}:
        return "ARCHIVE_OR_BINARY_RESPONSE_NOT_READ", b"", headers
    if declared is not None and declared > cap:
        return "BODY_TOO_LARGE_NOT_READ", b"", headers
    body, complete = bytearray(), False
    while len(body) < cap:
        if time.monotonic() >= deadline:
            return "DEADLINE_PARTIAL", bytes(body), headers
        size = min(16384, cap - len(body))
        try:
            chunk = response.read(size)
        except IncompleteRead as error:
            if len(error.partial) > size:
                raise ValueError("response exceeded reserved read size") from error
            body.extend(error.partial)
            return "INCOMPLETE_RESPONSE", bytes(body), headers
        except (OSError, HTTPException):
            return "READ_FAILURE_PARTIAL", bytes(body), headers
        if len(chunk) > size:
            raise ValueError("response exceeded reserved read size")
        body.extend(chunk)
        if not chunk:
            complete = declared is None or len(body) == declared
            if not complete:
                return "INCOMPLETE_RESPONSE", bytes(body), headers
            break
        if declared is not None and len(body) == declared:
            complete = True
            break
    status = ("COMPLETE" if code == 200 else "HTTP_FAILURE") if complete else "BODY_INCOMPLETE_AT_CAP"
    return status, bytes(body), headers


class CatalogProbe:
    def __init__(self, plan, output, *, connection=HTTPSConnection):
        self.plan, self.output, self.connection = plan, Path(output), connection
        self.requests, self.body_bytes, self.rows = 0, 0, []
        self.ids, self.urls = set(), set()
        self.deadline = time.monotonic() + min(plan["total_seconds"] - 20, 280)
        if (len(plan["objects"]) > 12 or plan["maximum_requests"] > 12
                or plan["maximum_body_bytes"] > 4 * 1024**2
                or plan["maximum_per_body_bytes"] > 512 * 1024
                or sum(row["maximum_bytes"] for row in plan["objects"]) > plan["maximum_body_bytes"]):
            raise ValueError("catalog plan exceeds the owner grant")
        for row in plan["objects"]:
            validate(row, plan)

    def fetch(self, row):
        validate(row, self.plan)
        if row["id"] in self.ids or row["url"] in self.urls:
            raise ValueError("no duplicate object or URL retry")
        if (self.requests >= self.plan["maximum_requests"]
                or self.body_bytes + row["maximum_bytes"] > self.plan["maximum_body_bytes"]
                or time.monotonic() >= self.deadline):
            raise ValueError("catalog grant exhausted")
        self.requests += 1
        self.ids.add(row["id"])
        self.urls.add(row["url"])
        # Persist before DNS. A crash does not restore the reserved allowance.
        save(self.output / (row["id"] + ".intent.json"),
             {"ordinal": self.requests, "object": row, "reserved_bytes": row["maximum_bytes"]})
        parsed = urlsplit(row["url"])
        body, headers, code, error, conn = b"", {}, None, None, None
        started = datetime.now(timezone.utc).isoformat()
        status = "TRANSPORT_FAILURE"
        try:
            conn = self.connection(parsed.hostname,
                timeout=min(self.plan["request_timeout_seconds"], max(0.1, self.deadline - time.monotonic())))
            conn.request("GET", parsed.path + ("?" + parsed.query if parsed.query else ""),
                         headers={"User-Agent": "QuantBT-Q121165-metadata-only",
                                  "Accept-Encoding": "identity"})
            response = conn.getresponse()
            code = response.status
            status, body, headers = read_body(response, row["maximum_bytes"], self.deadline)
        except (OSError, HTTPException, ValueError) as problem:
            error = {"type": type(problem).__name__}
            if isinstance(problem, OSError) and type(problem.errno) is int:
                error["errno"] = problem.errno
        finally:
            if conn is not None:
                conn.close()
            self.body_bytes += len(body)
            record = {"id": row["id"], "url": row["url"], "ordinal": self.requests,
                      "status": status, "http_status": code, "error": error,
                      "body_bytes": len(body), "body_sha256": hashlib.sha256(body).hexdigest(),
                      "headers": headers, "started_utc": started,
                      "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                      "historical_available_at": None, "financial_admission": "NOT_GRANTED"}
            from ..observed_slice import _write_new
            _write_new(self.output / (row["id"] + ".body"), body)
            save(self.output / (row["id"] + ".json"), record)
            self.rows.append(record)
        return record, body


def probe(output):
    plan = json.loads((DOC / "catalog_probe_plan.json").read_bytes())
    session = CatalogProbe(plan, output)
    bodies, skipped = {}, []
    for row in plan["objects"]:
        required = row.get("requires_body_reference")
        if required and required["literal"].encode() not in bodies.get(required["object_id"], b""):
            skipped.append({"id": row["id"], "status": "SKIPPED_SOURCE_REFERENCE_UNVERIFIED"})
            continue
        record, body = session.fetch(row)
        if record["status"] == "COMPLETE":
            bodies[row["id"]] = body
        print(json.dumps({"id": row["id"], "status": record["status"],
                          "requests": session.requests, "body_bytes": session.body_bytes}),
              flush=True)
    save(output / "result.json",
         {"schema": "quantbt.q121165.catalog_probe.v1",
          "status": "PROBE_COMPLETE_NOT_DATA_ADMITTED", "requests": session.requests,
          "body_bytes": session.body_bytes, "objects": session.rows, "skipped": skipped,
          "archives_downloaded": 0, "redirects_followed": 0, "retries": 0,
          "financial_requests": 0, "newly_admitted_windows": 0})
    return 0
