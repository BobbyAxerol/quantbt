"""Bounded, unauthenticated F0 metadata capture; never executes finance."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path
import resource
import shutil
import signal
import time
from urllib.parse import parse_qs, urlsplit

from .cold165.catalog import read_body
from .observed_slice import _write_new, _json_bytes
from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / ".maturin/q121-16-6/attempt-001/packet-b-fx-f0-01"
DOC = "https://docs.cdp.coinbase.com/exchange/reference/exchangerestapi_getproductcandles"
PRODUCT = "https://api.exchange.coinbase.com/products/USDT-USD"
SAMPLES = (
    ("opening", "2021-12-31T22:00:00Z", "2022-01-01T02:00:00Z"),
    ("closing", "2023-12-31T22:00:00Z", "2024-01-01T02:00:00Z"),
)


def save(path, value):
    _write_new(path, _json_bytes(value))


def validate_url(url):
    parsed = urlsplit(url)
    allowed = (parsed.hostname == "docs.cdp.coinbase.com" and not parsed.query
               and parsed.path.startswith(("/exchange/", "/api-reference/exchange-api/")))
    if parsed.hostname == "api.exchange.coinbase.com":
        query = parse_qs(parsed.query, strict_parsing=True)
        allowed = (parsed.path == "/products/USDT-USD" and not parsed.query)
        if parsed.path == "/products/USDT-USD/candles":
            allowed = any(query == {"granularity": ["3600"], "start": [a], "end": [b]}
                          for _, a, b in SAMPLES)
    if (parsed.scheme != "https" or parsed.username or parsed.password
            or parsed.fragment or parsed.port not in (None, 443) or not allowed):
        raise ValueError("outside registered public FX metadata routes")
    return parsed


def product(raw):
    row = json.loads(raw)
    if (row.get("id") != "USDT-USD" or row.get("base_currency") != "USDT"
            or row.get("quote_currency") != "USD"):
        raise ValueError("product/units do not establish USD per USDT")
    return {key: row.get(key) for key in
            ("id", "base_currency", "quote_currency", "quote_increment", "status")}


def candles(raw):
    rows = json.loads(raw, parse_float=Decimal, parse_int=Decimal)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 300:
        raise ValueError("unexpected or empty candle response")
    seen, normalized = set(), []
    for row in rows:
        if (not isinstance(row, list) or len(row) != 6
                or any(not isinstance(v, Decimal) or not v.is_finite() for v in row)):
            raise ValueError("unexpected candle schema or nonfinite number")
        stamp, low, high, opening, close, volume = row
        if (stamp != stamp.to_integral_value() or int(stamp) % 3600
                or stamp in seen or not 0 < low <= min(opening, close)
                or max(opening, close) > high or volume < 0):
            raise ValueError("invalid candle units, OHLC or conflicting timestamps")
        seen.add(stamp)
        normalized.append({"start_seconds": int(stamp), "close_usd_per_usdt": str(close)})
    return sorted(normalized, key=lambda row: row["start_seconds"])


def resources(output, *, f1=False):
    free = shutil.disk_usage(ROOT).free
    memory = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    available = int(memory["MemAvailable"].split()[0]) * 1024
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    allocated = sum(p.lstat().st_blocks * 512 for p in [output, *output.rglob("*")])
    if (free < 5 * 1024**3 + (80 if f1 else 12) * 1024**2 or available < 512 * 1024**2
            or rss > 512 * 1024**2 or allocated > (16 if f1 else 4) * 1024**2):
        raise ValueError("FX reference resource guard")
    return {"free_bytes": free, "available_memory_bytes": available,
            "peak_rss_bytes": rss, "retained_allocated_bytes": allocated}


def fetch(output, name, url, cap, *, connection=HTTPSConnection):
    registration = json.loads((output / "registration.json").read_bytes())
    f1 = registration.get("stage") == "F1"
    if (output / "result.json").exists():
        raise ValueError("capture closed; unused allowance expired")
    if registration["source_sha256"] != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError("FX source changed after registration")
    if f1:
        from .fx166_history import PLAN, validate_plan
        from . import fx166_history
        if hashlib.sha256(Path(fx166_history.__file__).read_bytes()).hexdigest() != registration["worker_sha256"]:
            raise ValueError("F1 worker changed after registration")
        raw = PLAN.read_bytes()
        if hashlib.sha256(raw).hexdigest() != registration["plan_sha256"]:
            raise ValueError("F1 plan changed after registration")
        plan = json.loads(raw)
        validate_plan(plan)
        if {"id": name, "url": url, "maximum_body_bytes": cap} not in [
                {key: row[key] for key in ("id", "url", "maximum_body_bytes")}
                for row in plan["objects"]]:
            raise ValueError("request differs from sealed F1 plan")
        parsed = urlsplit(url)
    else:
        parsed = validate_url(url)
    intents = [json.loads(p.read_bytes()) for p in output.glob("*.intent.json")]
    remaining = registration["deadline_epoch"] - time.time()
    if (len(intents) >= (61 if f1 else 8) or any(row["url"] == url for row in intents)
            or not 0 < cap <= (131072 if f1 else 1024**2)
            or sum(row["reserved_body_bytes"] for row in intents) + cap > (7995392 if f1 else 2 * 1024**2)
            or remaining <= 0):
        raise ValueError("spent or exhausted F0 allowance; no retry")
    resources(output, f1=f1)
    ordinal = len(intents) + 1
    save(output / (name + ".intent.json"), {"ordinal": ordinal, "url": url,
         "reserved_body_bytes": cap, "at": datetime.now(timezone.utc).isoformat()})
    start = time.monotonic()
    deadline = start + min(45, remaining)
    body, headers, status, code, error, conn = b"", {}, "TRANSPORT_FAILURE", None, None, None

    def timed_out(*_):
        raise TimeoutError("F0 request wall guard")

    previous = signal.signal(signal.SIGALRM, timed_out)
    signal.setitimer(signal.ITIMER_REAL, min(45, remaining))
    try:
        conn = connection(parsed.hostname, timeout=min(45, remaining))
        conn.request("GET", parsed.path + ("?" + parsed.query if parsed.query else ""),
                     headers={"User-Agent": "QuantBT-Q121166-F0", "Accept-Encoding": "identity"})
        response = conn.getresponse()
        code = response.status
        status, body, headers = read_body(response, cap, deadline)
        headers["Location"] = response.getheader("Location")
    except (OSError, HTTPException, ValueError) as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        if conn is not None:
            conn.close()
        _write_new(output / (name + ".body"), body)
        record = {"ordinal": ordinal, "url": url, "status": status, "http_status": code,
                  "headers": headers, "body_bytes": len(body),
                  "body_sha256": hashlib.sha256(body).hexdigest(), "error": error,
                  "elapsed_seconds": time.monotonic() - start,
                  "retrieved_at": datetime.now(timezone.utc).isoformat(),
                  "historical_available_at": None, "automatic_redirects": 0, "retries": 0}
        save(output / (name + ".response.json"), record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("register", "fetch"))
    parser.add_argument("--name")
    parser.add_argument("--url")
    parser.add_argument("--cap", type=int, default=64 * 1024)
    args = parser.parse_args()
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.6-F0",
                       command=[args.action, args.name or "registration"]):
        if args.action == "register":
            OUTPUT.mkdir(parents=True, exist_ok=False)
            save(OUTPUT / "registration.json", {
                "schema": "quantbt.q121166.fx_f0.v1", "approved": True,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "deadline_epoch": time.time() + 300,
                "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "max_requests": 8, "max_body_bytes": 2 * 1024**2,
                "max_decoded_bytes": 4 * 1024**2, "encoding": "identity_only",
                "retained_cap": 4 * 1024**2, "scratch_cap": 8 * 1024**2,
                "scratch_inventory": [], "financial_accounts": 0,
                "planned_urls": [PRODUCT, DOC, *[PRODUCT + "/candles?granularity=3600&start="
                                 + a + "&end=" + b for _, a, b in SAMPLES]],
                "redirect_policy": "NO_AUTOMATIC_FOLLOW; same-host target requires explicit fetch",
                "resources": resources(OUTPUT)})
            print(json.dumps({"registered": str(OUTPUT)}))
        else:
            if not args.name or not args.name.replace("-", "").isalnum():
                raise ValueError("invalid capture name")
            print(json.dumps(fetch(OUTPUT, args.name, args.url, args.cap), sort_keys=True))


if __name__ == "__main__":
    main()
