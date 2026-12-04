"""Fail-sticky pure preparation for the separately gated Stage 3 native lane."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import traceback
import xml.etree.ElementTree as ET

from . import spot164_pure as pure


def history_bound(gate):
    from . import stage3164_native_guard as guard
    rows = gate.get("requests")
    if (type(rows) is not list or len(rows) != 4
        or any(type(row) is not dict for row in rows)
        or {(row.get("family"), row.get("scenario")) for row in rows}
        != {(f, s) for f in guard.FAMILIES for s in guard.SCENARIOS}):
        raise ValueError("exact four-case conditional history bound required")
    values = [row.get("conditional_history_numeric_bytes_bound") for row in rows]
    if any(type(value) is not int or value <= 0 for value in values):
        raise ValueError("positive integer conditional history bound required")
    return sum(values) * len(guard.FACADES)


def output_forecast(total, grant):
    forecast = dict(history_numeric_conditional=total, native_order_package_product_arrays=2 * 1024**2,
        headers_callback_reason_metadata=512 * 1024, requests_and_hand_packets=1024**2,
        source_test_command_oracle_cleanup_receipts=5 * 1024**2)
    if sum(forecast.values()) > grant["incremental_retained_forecast_bytes"]:
        raise ValueError("complete output forecast exceeds Stage3 owner admission")
    return forecast


def actual_test_counts():
    from . import stage3164_native_guard as guard
    tests = []
    for entry_path in (guard.LANE / "commands").glob("*/entry.json"):
        entry = guard.shared.read_json(entry_path)
        if entry.get("role") == "tests":
            ordinal = entry.get("ordinal")
            if type(ordinal) is not int or ordinal <= 0:
                raise ValueError("explicit preparation test ordinal required")
            tests.append((ordinal, entry_path.parent))
    if not tests or len({ordinal for ordinal, _ in tests}) != len(tests):
        raise ValueError("actual latest Stage3 preparation JUnit required")
    out = max(tests)[1]
    receipt = guard.shared.read_json(out / "receipt.json")
    path = guard.shared.safe_path(out / "junit.xml")
    if (receipt.get("status") != "PASS"
        or receipt.get("output_sha256", {}).get("junit.xml") != guard.q.digest(path)):
        raise ValueError("latest preparation test witness failed or changed")
    root = ET.parse(path).getroot()
    suites = list(root.iter("testsuite"))
    if (not suites or any(int(s.get(k, "0")) for s in suites for k in ("failures", "errors", "skipped"))):
        raise ValueError("all preparation tests must pass without skips")
    cases = list(root.iter("testcase"))
    counts = {name: sum(name in case.get("classname", "").split(".") for case in cases)
              for name in guard.REQUIRED_TESTS}
    if any(count == 0 for count in counts.values()):
        raise ValueError("required Stage3 actual-shaped oracle tests absent")
    return counts


def preflight(output):
    from quantbt.contracts._shared import canonical_json
    from . import stage3164_native_guard as guard
    from .stage3164_preflight import run
    from .stage3164_native_inputs import sources_and_pilot

    original_path, original = guard.original_pure_gate()
    full_path = output.parent / "full-source-gate.json"
    run(full_path)
    current = guard.shared.read_json(full_path)
    for key in ("requests", "source_pins", "calendar_source_identity", "spot_source_identity",
                "actual_calendar_expiries", "qualified_wheel_sha256"):
        if key not in original or current.get(key) != original[key]:
            raise ValueError("original Stage3 full request/source seal changed: " + key)
    grant = guard.validate_grant(guard.shared.read_json(guard.ADMISSION))
    rows = []
    for family in guard.FAMILIES:
        for scenario in guard.SCENARIOS:
            _market, pilot, encoded = sources_and_pilot(family, scenario)
            original_row = next(row for row in original["requests"]
                                if (row["family"], row["scenario"]) == (family, scenario))
            if (pilot.family != family or pilot.scenario != scenario or type(encoded) is not bytes
                or len(encoded) != original_row["request_bytes"]
                or sha256(encoded).hexdigest() != original_row["request_sha256"]
                or pilot.spec.fingerprint != original_row["spec_sha256"]
                or sha256(canonical_json(pilot.policy_setup).encode()).hexdigest()
                != original_row["policy_ref"]["raw_sha256"]):
                raise ValueError("exact registered Stage3 request/spec/policy required")
            rows.append(dict(family=family, scenario=scenario, request_bytes=len(encoded),
                request_sha256=sha256(encoded).hexdigest(), spec_sha256=pilot.spec.fingerprint,
                policy_sha256=original_row["policy_ref"]["raw_sha256"]))
    total = history_bound(current)
    if total != history_bound(original):
        raise ValueError("conditional eight-run history bound differs from original seal")
    forecast = output_forecast(total, grant)
    counts = actual_test_counts()
    artifact = guard.shared.candidate(grant, guard.source_pins(), staged=False)
    guard.q.save(output, dict(status=guard.PREFLIGHT_PASS, requests=rows,
        conditional_numeric_history_bytes=total, complete_group_forecast=forecast,
        incremental_forecast_bytes=sum(forecast.values()),
        forecast_limit=grant["incremental_retained_forecast_bytes"],
        forecast_scope="CONDITIONAL_HISTORY_BOUND_AND_OTHER_GROUP_FORECAST_WITH_LIVE_HARD_GUARDS_NOT_COMPRESSION_PROOF",
        actual_shaped_oracle_test_counts=counts, native_artifacts=artifact,
        original_pure_gate_sha256=guard.q.digest(original_path),
        original_pure_closeout_sha256=guard.q.digest(guard.PURE_CLOSEOUT),
        full_source_gate_sha256=guard.q.digest(full_path), new_native_sessions=0,
        native_imports=0, native_restorations=0, builds=0, network_requests=0))


def configure_boundary():
    pure.COLD_BACKENDS = {"quantbt.backends", "quantbt.backends.financial_family_adapter",
                          "quantbt.backends.financial_observations"}


def execute(args):
    if args.role == "tests":
        import pytest
        from .stage3164_native_guard import roster
        return int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
            "--basetemp=" + str(args.basetemp), "--junitxml=" + str(args.junit), *roster()]))
    if args.role != "preflight":
        raise ValueError("Stage3 preparation is pure-only")
    preflight(args.output)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("tests", "preflight"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--basetemp", type=Path)
    parser.add_argument("--junit", type=Path)
    args = parser.parse_args()
    if (os.environ.get("Q121_STAGE3_NATIVE_OWNER") != "APPROVED_SERIAL_GUARD"
        or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1" or not sys.dont_write_bytecode):
        raise ValueError("fresh Stage3 serial pure child required")
    configure_boundary()
    boundary = pure.PureBoundary()
    code, error = 1, None
    try:
        boundary.install()
        code = execute(args)
        if type(code) is not int:
            raise TypeError("pure command must return an integer exit status")
    except BaseException as exc:
        error = type(exc).__name__ + ":" + str(exc)
        traceback.print_exc()
    finally:
        try:
            boundary.inspect_loaded(sys.modules)
        except pure.PureViolation:
            code = 1
        report = boundary.report() | dict(command_exit_code=code, error=error)
        if code != 0 or error is not None:
            report["status"] = "FAIL_RETAINED"
        with args.output.with_name("pure-boundary.json").open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
    return 0 if report["status"] == "PASS_PURE_BOUNDARY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
