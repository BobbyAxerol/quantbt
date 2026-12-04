"""One bounded public discovery job; never admits data or executes finance."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import resource
import signal
import time
from urllib.parse import urlsplit

from .owner import runtime_owner
from .discovery_prior import previous_usage

ROOT = Path(__file__).resolve().parents[2]
HOSTS = {"data.binance.vision", "www.deribit.com", "www.okx.com", "eth-api.lido.fi"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def validate(plan):
    limits, rows = plan["limits"], plan["planned_objects"]
    if plan["schema"] != "quantbt.q121164.public_discovery_plan.v1":
        raise ValueError("unregistered discovery schema")
    for key, maximum in (("maximum_http_requests_including_failed_and_redirects", 32),
                         ("maximum_response_body_bytes_read", 16*1024**2),
                         ("per_request_timeout_seconds", 20), ("maximum_job_seconds", 600)):
        value = limits[key]
        if type(value) is not int or not 0 < value <= maximum:
            raise ValueError("discovery limit exceeds owner contract")
    if (limits["automatic_retries"] != 0 or limits["automatic_redirects"] != 0
            or limits["credentials"] != "FORBIDDEN" or limits["methods"] != ["GET"]):
        raise ValueError("only one unauthenticated nonredirecting GET per object")
    if not 0 < len(rows) == limits["planned_initial_requests"] <= limits["maximum_http_requests_including_failed_and_redirects"]:
        raise ValueError("invalid registered request count")
    if len({r["id"] for r in rows}) != len(rows) or len({r["url"] for r in rows}) != len(rows):
        raise ValueError("duplicate discovery identity/URL")
    for row in rows:
        url = urlsplit(row["url"])
        if (url.scheme != "https" or url.hostname not in HOSTS or url.port not in (None, 443)
                or url.username or url.password or url.fragment
                or not re.fullmatch(r"[a-z0-9-]{1,80}", row["id"])
                or type(row["maximum_bytes"]) is not int or not 0 < row["maximum_bytes"] <= 2*1024**2):
            raise ValueError("invalid public discovery object")
        allowed_path = (url.path.startswith("/data/") if url.hostname == "data.binance.vision"
            else url.path in {"/api/v2/public/get_instruments", "/api/v2/public/get_delivery_prices",
                "/api/v2/public/get_index_price_names", "/api/v2/public/get_instrument",
                "/api/v2/public/get_tradingview_chart_data"} if url.hostname == "www.deribit.com"
            else url.path in {"/api/v5/market/history-candles", "/api/v5/public/instruments"}
                if url.hostname == "www.okx.com" else url.path == "/v1/protocol/steth/stats")
        if not allowed_path or any(word in url.query.lower() for word in ("token", "secret", "password", "api_key")):
            raise ValueError("unregistered public read-only route")
    if sum(r["maximum_bytes"] for r in rows) > limits["maximum_response_body_bytes_read"]:
        raise ValueError("object caps exceed aggregate owner budget")


class DiscoveryProbe:
    """Run-local request/body accounting with no implicit HTTP continuation."""

    def __init__(self, plan, *, connection=HTTPSConnection, prior_requests=0, prior_body_bytes=0):
        validate(plan)
        if (type(prior_requests) is not int or type(prior_body_bytes) is not int
                or prior_requests < 0 or prior_body_bytes < 0
                or prior_requests+len(plan["planned_objects"]) > plan["limits"]["maximum_http_requests_including_failed_and_redirects"]
                or prior_body_bytes+sum(r["maximum_bytes"] for r in plan["planned_objects"]) > plan["limits"]["maximum_response_body_bytes_read"]):
            raise ValueError("initial usage plus frozen objects exceeds owner budget")
        self.plan, self.connection = plan, connection
        self.requests, self.body_bytes = prior_requests, prior_body_bytes

    def fetch(self, row):
        limits = self.plan["limits"]
        if row not in self.plan["planned_objects"]:
            raise ValueError("object is outside frozen plan")
        if self.requests >= limits["maximum_http_requests_including_failed_and_redirects"]:
            raise ValueError("request budget exhausted")
        maximum = min(row["maximum_bytes"], limits["maximum_response_body_bytes_read"]-self.body_bytes)
        if maximum <= 0:
            raise ValueError("body budget exhausted")
        self.requests += 1
        start = datetime.now(timezone.utc).isoformat()
        url = urlsplit(row["url"])
        conn = self.connection(url.hostname, timeout=limits["per_request_timeout_seconds"])
        body, status, headers, disposition = b"", None, {}, "TRANSPORT_FAILURE"
        error = None
        try:
            conn.request("GET", url.path+("?"+url.query if url.query else ""),
                headers={"User-Agent": "QuantBT-Q121164-public-discovery", "Accept-Encoding": "identity"})
            response = conn.getresponse()
            status = response.status
            headers = {k: response.getheader(k) for k in ("Content-Type", "Content-Length", "ETag", "Last-Modified", "Date")}
            length = headers["Content-Length"]
            declared = int(length) if length is not None and length.isdecimal() else None
            if declared is not None and declared > maximum:
                disposition = "BODY_TOO_LARGE_NOT_READ"
            else:
                eof = False
                while len(body) < maximum:
                    part = response.read(min(65536, maximum-len(body)))
                    if not part:
                        eof = True
                        break
                    body += part
                    self.body_bytes += len(part)
                complete = eof or declared is not None and len(body) == declared
                disposition = ("BODY_TRUNCATED" if not complete else
                    "REDIRECT_NOT_FOLLOWED" if 300 <= status < 400 else
                    "HTTP_FAILURE" if status != 200 else "REQUEST_VERIFIED_COMPLETE_BODY")
        except (OSError, HTTPException) as exc:
            error = dict(type=type(exc).__name__, message=str(exc))
        finally:
            conn.close()
        record = dict(id=row["id"], family=row["family"], url=row["url"], method="GET",
            request_ordinal=self.requests, maximum_body_bytes=maximum, status=disposition,
            http_status=status, response_headers=headers, body_bytes=len(body),
            body_sha256=hashlib.sha256(body).hexdigest(), error=error,
            request_started_at=start, retrieved_at=datetime.now(timezone.utc).isoformat(),
            historical_available_at=None, scientific_admission="NOT_GRANTED")
        return record, body


class DiscoveryDeadline(RuntimeError):
    """Whole-job timeout, not a retriable single-source network exception."""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    path = args.plan.resolve()
    plans = {ROOT/"docs/upgrades/q121-16-4/discovery_plan.json": "discovery-01",
        ROOT/"docs/upgrades/q121-16-4/discovery_followup_plan.json": "discovery-02"}
    if path not in plans:
        raise ValueError("only the registered phase discovery plan is allowed")
    plan = json.loads(path.read_text())
    validate(plan)
    if (plans[path] == "discovery-02") != ("previous_discovery" in plan):
        raise ValueError("followup requires a previous receipt; initial discovery cannot reset it")
    prior_requests, prior_bytes, prior_pins = previous_usage(plan, ROOT)
    pred = ROOT/plan["predecessor"]["receipt"]
    if sha(pred) != plan["predecessor"]["sha256"] or json.loads(pred.read_text())["status"] != "LOCAL_SCOPE_COMPLETE":
        raise ValueError("predecessor local disposition is not exact/complete")
    output = ROOT/plan["output"]
    if (output != ROOT/".maturin/q121-16-4/attempt-001"/plans[path]
            or any(p.is_symlink() for p in (output, *output.parents)) or output.exists()):
        raise ValueError("canonical new discovery output required; no automatic retry")
    fs = os.statvfs(ROOT)
    if fs.f_bavail*fs.f_frsize < 5*1024**3+plan["limits"]["maximum_response_body_bytes_read"] or fs.f_favail < 10000:
        raise ValueError("disk/inode admission failed")
    available = next(int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines()
        if line.startswith("MemAvailable:"))
    if available < plan["limits"]["minimum_available_memory_bytes"]:
        raise ValueError("memory admission failed")
    (ROOT/".maturin").mkdir(exist_ok=True)
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-discovery", command=[str(path)]):
        output.mkdir(parents=True, exist_ok=False)
        pins = {str(p.relative_to(ROOT)): sha(p) for p in (path, Path(__file__),
            Path(__file__).with_name("discovery_prior.py"), pred)}
        pins.update(prior_pins)
        save(output/"entry.json", dict(status="PROSPECTIVE_DISCOVERY_ONLY", source_pins=pins,
            limits=plan["limits"], previous_requests=prior_requests, previous_body_bytes=prior_bytes,
            financial_executions=0, optimizer_attempts=0))
        probe, rows, started = DiscoveryProbe(plan, prior_requests=prior_requests,
            prior_body_bytes=prior_bytes), [], time.monotonic()
        def deadline(_number, _frame):
            raise DiscoveryDeadline("registered whole-job discovery deadline")
        previous = signal.signal(signal.SIGALRM, deadline)
        signal.alarm(plan["limits"]["maximum_job_seconds"])
        try:
            for row in plan["planned_objects"]:
                save(output/(row["id"]+".intent.json"), dict(row, status="REQUEST_RESERVED",
                    crash_policy="COUNT_REQUEST_AND_FULL_OBJECT_CAP_IF_RESPONSE_UNKNOWN"))
                record, body = probe.fetch(row)
                with (output/(row["id"]+".body")).open("xb") as stream:
                    stream.write(body)
                save(output/(row["id"]+".json"), record)
                rows.append(record)
                print(json.dumps({k: record[k] for k in ("id", "status", "http_status", "body_bytes")}), flush=True)
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
            unchanged = all(sha(ROOT/name) == value for name, value in pins.items())
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            result = dict(schema="quantbt.q121164.public_discovery.v1",
                status="DISCOVERY_COMPLETE_NOT_DATA_ADMITTED" if len(rows)==len(plan["planned_objects"]) and unchanged and peak<=plan["limits"]["owned_rss_bytes"] else "FAIL_RETAINED",
                source_unchanged=unchanged, request_count=probe.requests,
                response_body_bytes_read=probe.body_bytes, objects=rows, seconds=time.monotonic()-started,
                round_request_count=probe.requests-prior_requests, previous_request_count=prior_requests,
                round_response_body_bytes_read=probe.body_bytes-prior_bytes,
                previous_response_body_bytes=prior_bytes,
                peak_rss_bytes=peak,
                dispositions=dict(Counter(r["status"] for r in rows)),
                financial_executions=0, optimizer_attempts=0, automatic_retry="FORBIDDEN",
                wider_collection="OWNER_ADMISSION_REQUIRED", publication="NOT_AUTHORIZED")
            save(output/"receipt.json", result)
        return 0 if result["status"] == "DISCOVERY_COMPLETE_NOT_DATA_ADMITTED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
