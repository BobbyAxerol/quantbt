"""Approved F1 reference pack: exact dates, lossless raw, no financial action."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import parse_qs, urlsplit

from . import fx166_probe as probe
from .owner import runtime_owner

PLAN = probe.ROOT / "docs/upgrades/q121-16/packet_b_fx_f1_plan.json"
OUTPUT = probe.ROOT / ".maturin/q121-16-6/attempt-001/packet-b-fx-f1-01"
START, END = 1640988000, 1704067200


def seconds(value):
    return int(datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def validate_plan(plan):
    if (plan["status"] != "APPROVED_REFERENCE_ACQUISITION_ONLY_NOT_FINANCE"
            or plan["planned_requests"] != 61 or len(plan["objects"]) != 61
            or plan["expected_hour_buckets"] != 17522
            or plan["maximum_requests_including_failed"] != 61
            or plan["maximum_total_seconds"] != 900
            or plan["financial_accounts"] != 0):
        raise ValueError("F1 scope differs from approved manifest")
    cursor = START
    for i, row in enumerate(plan["objects"], 1):
        parsed = urlsplit(row["url"])
        a, b = seconds(row["start_inclusive"]), seconds(row["end_boundary"])
        if (row["id"] != f"fx-hourly-{i:02}" or a != cursor
                or b != min(a + 288 * 3600, END) or row["maximum_body_bytes"] != 131072
                or parsed.scheme != "https" or parsed.hostname != "api.exchange.coinbase.com"
                or parsed.username or parsed.password or parsed.port not in (None, 443)
                or parsed.fragment or parsed.path != "/products/USDT-USD/candles"
                or parse_qs(parsed.query, strict_parsing=True) != {
                    "granularity": ["3600"], "start": [row["start_inclusive"]],
                    "end": [row["end_boundary"]]}):
            raise ValueError("F1 route/date/size differs from fixed manifest")
        cursor = b
    if cursor != END:
        raise ValueError("incomplete F1 interval")


def merge_samples(raw_bodies):
    values, witnesses, duplicates, outside = {}, {}, 0, 0
    for name, raw in raw_bodies:
        probe.candles(raw)
        rows = json.loads(raw, parse_int=Decimal, parse_float=Decimal)
        digest = hashlib.sha256(raw).hexdigest()
        for row in rows:
            stamp = int(row[0])
            if not START <= stamp < END:
                outside += 1
                continue
            value = tuple(row[1:])
            if stamp in values:
                if values[stamp] != value:
                    raise ValueError(f"conflicting F1 duplicate at {stamp}")
                duplicates += 1
            else:
                values[stamp] = value
                witnesses[stamp] = {"capture": name, "body_sha256": digest}
    missing = sorted(set(range(START, END, 3600)) - values.keys())
    rates = [{"bucket_start_seconds": stamp, "economic_at_ns": (stamp + 3600) * 10**9,
              "available_at_ns": (stamp + 3600) * 10**9 + 10**6,
              "max_age_ns": 7200 * 10**9, "usd_per_usdt": str(values[stamp][3]),
              "source_witness": witnesses[stamp]}
             for stamp in sorted(values)]
    return {"rates": rates, "missing_bucket_start_seconds": missing,
            "identical_overlaps": duplicates, "raw_outside_scope_rows": outside}


def run():
    plan_raw = PLAN.read_bytes()
    plan = json.loads(plan_raw)
    validate_plan(plan)
    OUTPUT.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    probe.save(OUTPUT / "registration.json", {
        "stage": "F1", "deadline_epoch": time.time() + 900,
        "source_sha256": hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest(),
        "worker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "plan_sha256": hashlib.sha256(plan_raw).hexdigest(),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "limits": {key: plan[key] for key in ("maximum_requests_including_failed", "retained_total_bytes",
                    "scratch_bytes", "maximum_total_seconds", "rss_bytes")},
        "cleanup_inventory": [], "native_accounts": 0})
    records, bodies, error = [], [], None
    try:
        for row in plan["objects"]:
            record = probe.fetch(OUTPUT, row["id"], row["url"], row["maximum_body_bytes"])
            records.append(record)
            if record["status"] != "COMPLETE" or record["http_status"] != 200:
                raise ValueError("F1 transport/status failure; no retry")
            raw = (OUTPUT / (row["id"] + ".body")).read_bytes()
            probe.candles(raw)
            bodies.append((row["id"], raw))
            probe.save(OUTPUT / (row["id"] + ".parsed.json"), {
                "status": "SCHEMA_VALID_NOT_FINANCIAL_ADMISSION", "sha256": record["body_sha256"]})
            print(json.dumps({"id": row["id"], "requests_spent": len(records),
                              "body_bytes": record["body_bytes"]}), flush=True)
        normalized = merge_samples(bodies)
        probe.save(OUTPUT / "reference-pack.json", {
            "schema": "quantbt.fx_reference_pack.v1", "product": "USDT-USD", "units": "USD/USDT",
            "profile": "REAL_REFERENCE_PRICES_WITH_MODELED_AVAILABILITY",
            "historical_publication_clocks": None, "executable_conversion": False, **normalized})
        status = "REFERENCE_CAPTURE_COMPLETE" if not normalized["missing_bucket_start_seconds"] else "REFERENCE_CAPTURE_COMPLETE_WITH_GAPS"
        coverage = {key: value for key, value in normalized.items() if key != "rates"}
        coverage["valid_hour_buckets"] = len(normalized["rates"])
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        status, coverage = "FAIL_RETAINED_NO_RETRY", {}
    probe.save(OUTPUT / "result.json", {
        "schema": "quantbt.q121166.fx_f1_result.v1", "status": status, "error": error,
        "requests_spent": len(list(OUTPUT.glob("*.intent.json"))),
        "response_body_bytes": sum(row["body_bytes"] for row in records),
        "elapsed_seconds": time.monotonic() - start, "coverage": coverage,
        "resources": probe.resources(OUTPUT, f1=True), "native_accounts": 0,
        "automatic_retries": 0, "historical_publication_clocks": "UNAVAILABLE",
        "reference_not_executable_conversion": True,
        "pack_sha256": hashlib.sha256((OUTPUT / "reference-pack.json").read_bytes()).hexdigest()
                          if (OUTPUT / "reference-pack.json").exists() else None})
    return 0 if error is None else 1


if __name__ == "__main__":
    with runtime_owner(probe.ROOT / ".maturin/q121-runtime-owner.lock",
                       phase="Q121-16.6-F1", command="exact 61 FX metadata captures"):
        raise SystemExit(run())
