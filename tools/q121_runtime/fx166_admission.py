"""Cold qualify the retained FX reference through the existing APF authority."""
from __future__ import annotations

from bisect import bisect_right
from datetime import datetime, timezone
import hashlib
from importlib.machinery import ModuleSpec
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

from . import fx166_history as history
from . import fx166_probe as probe
from .campaign164_store import require


def verify_registration(entry, plan_raw):
    require(entry["stage"] == "F1", "wrong capture stage")
    require(hashlib.sha256(plan_raw).hexdigest() == entry["plan_sha256"], "captured plan changed")
    require(hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest() == entry["source_sha256"],
            "capture source changed")
    require(hashlib.sha256(Path(history.__file__).read_bytes()).hexdigest() == entry["worker_sha256"],
            "capture worker changed")
    history.validate_plan(json.loads(plan_raw))


def verify_response(planned, ordinal, response, intent, body):
    require(response["status"] == "COMPLETE" and response["http_status"] == 200, "incomplete response")
    require(response.get("error") is None, "capture response retains an error")
    require(response["url"] == intent["url"] == planned["url"], "response/intent URL mismatch")
    require(response["ordinal"] == intent["ordinal"] == ordinal, "response/intent ordinal mismatch")
    require(intent["reserved_body_bytes"] == planned["maximum_body_bytes"], "capture reservation mismatch")
    require(len(body) == response["body_bytes"] <= intent["reserved_body_bytes"], "capture length mismatch")
    require(hashlib.sha256(body).hexdigest() == response["body_sha256"], "capture hash mismatch")
    require(response["headers"].get("Content-Encoding") in (None, "identity"), "unexpected content encoding")
    require(response["automatic_redirects"] == response["retries"] == 0, "capture retry/redirect")


def verify_result(result):
    require(result["status"] in {"REFERENCE_CAPTURE_COMPLETE", "REFERENCE_CAPTURE_COMPLETE_WITH_GAPS"},
            "capture result is not complete")
    require(result.get("error") is None, "capture result retains an error")
    require(result["requests_spent"] == 61, "capture result request count mismatch")


def cold_packages():
    # Only package initialization is bypassed. All called classes/functions
    # below are the real source modules, not mocks or installed-facade proof.
    for suffix in ("", ".diagnostics", ".diagnostics.apf", ".mode5",
                   ".mode5.dossier", ".mode5.diagnostics", ".optimization",
                   ".optimization.meta_selection"):
        name = "quantbt" + suffix
        module = ModuleType(name)
        module.__path__ = [str(probe.ROOT / "src/quantbt" / suffix.lstrip(".").replace(".", "/"))]
        module.__package__ = name
        module.__spec__ = ModuleSpec(name, loader=None, is_package=True)
        sys.modules[name] = module


def audit():
    from .packet_a_source import NoNative
    guard = NoNative()
    sys.meta_path.insert(0, guard)
    cold_packages()
    from quantbt.diagnostics.apf.normalization_inputs import FXView
    from quantbt.diagnostics.apf.errors import EvidenceError

    raw = (history.OUTPUT / "reference-pack.json").read_bytes()
    result = json.loads((history.OUTPUT / "result.json").read_bytes())
    verify_result(result)
    require(hashlib.sha256(raw).hexdigest() == result["pack_sha256"], "normalized pack changed")
    pack = json.loads(raw)
    plan_raw = history.PLAN.read_bytes()
    entry = json.loads((history.OUTPUT / "registration.json").read_bytes())
    verify_registration(entry, plan_raw)
    plan = json.loads(plan_raw)
    require(len(list(history.OUTPUT.glob("*.intent.json"))) == 61 == result["requests_spent"],
            "capture request ledger count mismatch")
    bodies = []
    for ordinal, row in enumerate(plan["objects"], 1):
        body = (history.OUTPUT / (row["id"] + ".body")).read_bytes()
        record = json.loads((history.OUTPUT / (row["id"] + ".response.json")).read_bytes())
        intent = json.loads((history.OUTPUT / (row["id"] + ".intent.json")).read_bytes())
        verify_response(row, ordinal, record, intent, body)
        bodies.append((row["id"], body))
    normalized = history.merge_samples(bodies)
    require(normalized["rates"] == pack["rates"], "raw/normalized rate mismatch")
    require(normalized["missing_bucket_start_seconds"] == pack["missing_bucket_start_seconds"],
            "raw/normalized gap mismatch")
    revision = result["pack_sha256"]
    manifest = {"economics": {"native_currency": "USDT"}, "source_revisions": [
        {"source_id": "coinbase-usdt-usd", "kind": "fx", "revision": revision}]}
    rows = [{"time_ns": r["economic_at_ns"], "available_at_ns": r["available_at_ns"],
             "native_currency": "USDT", "reporting_currency": "USD",
             "rate": float(r["usd_per_usdt"]), "max_age_ns": r["max_age_ns"],
             "source_id": "coinbase-usdt-usd", "revision": revision} for r in pack["rates"]]
    times = [r["time_ns"] for r in rows]
    coverage = {}
    start_ns, end_ns = 1640995200 * 10**9, history.END * 10**9
    for cadence in (3600, 86400):
        for offset in (0, 10**6):
            missing, count = [], 0
            view = FXView(rows, manifest, SimpleNamespace(reporting_currency="USD", asof_ns=end_ns + offset))
            for point in range(start_ns, end_ns + 1, cadence * 10**9):
                # Independent lookup specialized to the declared +1ms clock.
                i = bisect_right(times, min(point, point + offset - 10**6)) - 1
                expected = rows[i]["rate"] if i >= 0 and point - times[i] <= 7200 * 10**9 else None
                try:
                    actual = view.at(point, point + offset)
                except EvidenceError:
                    actual = None
                require(actual == expected, "APF/independent asof oracle mismatch")
                count += 1
                if actual is None:
                    missing.append(datetime.fromtimestamp(point / 10**9, timezone.utc).isoformat())
            coverage[f"{cadence}s_available_offset_{offset}ns"] = {
                "requested_points": count, "valid_points": count - len(missing), "unavailable_points": missing}
    point = start_ns
    base_view = FXView(rows, manifest, SimpleNamespace(reporting_currency="USD", asof_ns=end_ns))
    expected = base_view.at(point, point)
    future = {**rows[-1], "time_ns": end_ns + 86400 * 10**9,
              "available_at_ns": end_ns + 86400 * 10**9 + 10**6, "rate": 1.5}
    require(FXView([*rows, future], manifest, SimpleNamespace(
        reporting_currency="USD", asof_ns=future["available_at_ns"])).at(point, point) == expected,
        "future FX changed earlier conversion")
    require(not guard.denied, "unexpected native or optimizer import")
    output = {"status": "COLD_APF_FX_AND_RAW_RECONCILIATION_PASS_WITH_EXPLICIT_GAPS",
        "pack_sha256": revision, "future_mutation": "PASS", "coverage": coverage,
        "quote_direction": "USD_PER_USDT", "historical_publication": "UNAVAILABLE_MODELED_PLUS_1MS",
        "native_accounts": 0, "fresh_network_requests": 0,
        "installed_facade_qualification": False, "executable_conversion": False,
        "registration_request_response_provenance": "PASS",
        "resources": probe.resources(history.OUTPUT, f1=True),
        "source_pins": {str(Path(m.__file__).relative_to(probe.ROOT)):
                        hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
                        for key, m in list(sys.modules.items())
                        if key.startswith("quantbt.") and getattr(m, "__file__", None)
                        and Path(m.__file__).is_relative_to(probe.ROOT)}}
    probe.save(history.OUTPUT / "cold-admission-v3.json", output)
    return output


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
