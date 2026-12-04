"""Explicit owner-authorized measured custody, never a static-bound certificate."""
from copy import deepcopy
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRATION = "docs/upgrades/q121-16/RUNTIME_ACTUAL_REGISTRATION.md"


def require(ok, message):
    if not ok:
        raise ValueError("actual output admission: " + message)


def approved_policy():
    return dict(schema="quantbt.runtime.actual_output_admission.v1",
        grant="OWNER_APPROVED_MEASURED_OUTPUT_20261113T171909Z",
        registration=REGISTRATION,
        registration_sha256=hashlib.sha256((ROOT / REGISTRATION).read_bytes()).hexdigest(),
        start_utc="2026-11-13T17:19:09Z", deadline_utc="2026-11-13T18:19:09Z",
        mode="FIXED_FIXTURE_FORECAST_THEN_MEASURE_COMPLETE_OUTPUT",
        static_bound_claim=False, truncation=False, retry=False,
        financial_packet_raw_bytes=256 * 1024, public_packet_raw_bytes=2 * 1024**2,
        target_retained_ceiling=28 * 1024**2, visual_bytes=6 * 1024**2,
        figures=64, visual_files=48, shared_figures=128, shared_visual_files=96,
        proposals=12, financial_invocations=23, bars=768, symbols=1,
        native_arrays=256, native_header_bytes=256 * 1024, native_packet_bytes=4 * 1024**2)


def admit(bounds, policy):
    expected = approved_policy()
    require(type(policy) is dict and set(policy) == set(expected)
            and all(type(policy[k]) is type(v) and policy[k] == v for k, v in expected.items()),
            "exact sealed owner policy required")
    require(type(bounds) is dict and bounds.get("complete_output_upper_bound_proven") is False,
            "forecast must not claim a complete static proof")
    require(bounds.get("status") == "HOLD_UNPROVEN_COMPLETE_OUTPUT_BOUND", "original forecast status required")
    for field in ("financial_packet_raw_bytes", "public_packet_raw_bytes", "target_retained_ceiling",
                  "visual_bytes", "figures", "visual_files", "shared_figures", "shared_visual_files",
                  "proposals", "financial_invocations", "bars", "symbols"):
        require(type(bounds.get(field)) is int and bounds[field] == policy[field], "unchanged fixed cap/roster: " + field)
    reserved = bounds.get("reserved_raw_bytes")
    require(type(reserved) is int and 0 <= reserved <= policy["target_retained_ceiling"],
            "forecast exceeds target reservation")
    value = deepcopy(bounds)
    value.update(status="ADMITTED_MEASURED_OUTPUT_CHECKS_NOT_STATIC_PROOF",
        output_admission=deepcopy(policy), forecast_status="FORECAST_NOT_CERTIFIED_UPPER_BOUND")
    return value
