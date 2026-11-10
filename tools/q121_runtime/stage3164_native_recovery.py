"""Owner-authorized cold reconciliation of one immutable failed Stage 3 packet."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
import time

from . import qualify as q, stage3164_native_guard as guard

AUTHORITY = guard.DOCS / "stage3_native_recovery.json"
PASS = "PASS_SAVED_STAGE3_PACKET_RECONCILED_NO_RERUN"
CASE = "calendar_spread-base-family"
COMMAND = "reconcile-first-01"


def authority():
    grant = guard.shared.read_json(AUTHORITY)
    expected = dict(schema="quantbt.q121164.stage3_native_recovery.v1",
        status="OWNER_APPROVED_MAPPING_FIX_COLD_RECONCILIATION_THEN_SEVEN_IF_PASS",
        case=CASE, failed_command="calendar-base-family", reconciliation_command=COMMAND,
        maximum_cumulative_native_sessions=8, maximum_total_seconds=1200,
        no_financial_rerun=True, read_only_diagnosis_charge_seconds=5)
    if any(type(grant.get(k)) is not type(v) or grant[k] != v for k, v in expected.items()):
        raise ValueError("exact owner-approved Stage3 cold authority required")
    if q.digest(guard.ADMISSION) != grant.get("prior_admission_sha256"):
        raise ValueError("original Stage3 admission changed")
    pins = grant.get("protected_pins")
    required = {str((guard.LANE / CASE / name).relative_to(q.ROOT)) for name in (
        "entry.json", "receipt.json", "packet-manifest.json", "stage3-native-extra.json",
        "packet-intent.json", "policy-intent.json", "callback-on-failure.json",
        "public-metadata.json", "report-text.json")}
    required.update(str((guard.LANE / "commands/calendar-base-family" / name).relative_to(q.ROOT))
                    for name in ("entry.json", "receipt.json", "command.log", "source-pins.json", "test-roster.json"))
    required.add(str((guard.LANE / "native-session-intents/01.json").relative_to(q.ROOT)))
    if type(pins) is not dict or len(pins) != 23 or not required <= pins.keys():
        raise ValueError("complete original failed packet/command/blob/intent custody required")
    for name, sha in pins.items():
        path = guard.shared.safe_path(q.ROOT / name)
        if not path.is_relative_to(guard.LANE) or q.digest(path) != sha:
            raise ValueError("original Stage3 failure custody changed")
    parent = guard.shared.read_json(guard.LANE / "commands/calendar-base-family/receipt.json")
    child = guard.shared.read_json(guard.LANE / CASE / "receipt.json")
    if (parent.get("status") != "FAIL_RETAINED" or child.get("status") != "FAIL_RETAINED"
        or child.get("error") != dict(type="AttributeError",
            message="'mappingproxy' object has no attribute 'clocks'")):
        raise ValueError("only the original immutable Mapping failure is authorized")
    return grant


def recovered(folder, pins=None):
    if folder != guard.LANE / CASE or not AUTHORITY.is_file():
        return False
    output = guard.LANE / "commands" / COMMAND
    if not (output / "receipt.json").is_file():
        return False
    grant = authority()
    parent = guard.shared.read_json(output / "receipt.json")
    cold = guard.shared.read_json(output / "cold.json")
    source = output / "source-pins.json"
    current = guard.source_pins() if pins is None else pins
    if (parent.get("status") != "PASS" or parent.get("source_unchanged") is not True
        or parent.get("financial_intents_unchanged") is not True or parent.get("roster_unchanged") is not True
        or type(parent.get("new_native_sessions")) is not int or parent["new_native_sessions"] != 0
        or parent.get("source_pins_sha256") != q.digest(source)
        or guard.shared.read_json(source) != current
        or parent.get("output_sha256", {}).get("cold.json") != q.digest(output / "cold.json")
        or cold.get("status") != PASS or cold.get("new_native_sessions") != 0
        or cold.get("authority_sha256") != q.digest(AUTHORITY)
        or cold.get("protected_pins") != grant["protected_pins"]
        or cold.get("pure_boundary", {}).get("status") != "PASS_PURE_BOUNDARY"
        or cold.get("pure_boundary", {}).get("violation_count") != 0
        or any(cold.get(name + "_sha256") != q.digest(output / (name + ".json"))
               for name in ("oracle", "policy-check", "command-check"))):
        raise ValueError("Stage3 cold reconciliation/source/output custody incomplete")
    from .campaign164_store import read_bundle
    read_bundle(folder)
    return True


def checks_path(folder):
    if guard.shared.read_json(folder / "receipt.json").get("status") == guard.FINANCE_PASS:
        return folder
    if not recovered(folder):
        raise ValueError("saved Stage3 packet is not independently reconciled")
    return guard.LANE / "commands" / COMMAND


def run(output):
    started = time.monotonic()
    guard.configure()
    from . import stage3164_native_prepare as preparation
    preparation.configure_boundary()
    boundary = preparation.pure.PureBoundary()
    boundary.install()
    grant = authority()
    if output != guard.LANE / "commands" / COMMAND / "cold.json":
        raise ValueError("registered create-only cold reconciliation output required")
    records = []
    for prior in (guard.LANE / "commands").iterdir():
        if prior != output.parent:
            records.append((prior, guard.shared.read_json(prior / "entry.json"),
                            guard.shared.read_json(prior / "receipt.json")))
    records.sort(key=lambda row: row[1]["ordinal"])
    pins = guard.source_pins()
    guard.shared.latest_pass(records, "tests", pins)
    guard.shared.latest_pass(records, "preflight", pins)
    from .campaign164_packet import read_entry, read_policy
    from .stage3164_native_packet import read_packet
    from .stage3164_native_inputs import sources_and_pilot, reconcile_policy
    from .stage3164_native_oracle import audit, require_behavior
    from .stage3164_command_audit import audit as commands_audit
    market, pilot, encoded = sources_and_pilot("calendar_spread", "base")
    folder = guard.LANE / CASE
    entry, policy = read_entry(folder), read_policy(folder)
    expected = json.loads(json.dumps(dict(setup=asdict(pilot.policy_setup),
        decisions=[dict(view=asdict(v), fingerprint=f) for v, f in pilot.decisions])))
    if (entry["request"].encode() != encoded or entry["market_identity"] != market.identity
        or entry["family_digest"] != pilot.spec.fingerprint
        or any(policy.get(k) != v for k, v in expected.items())):
        raise ValueError("original full request/source/spec/received-policy intent changed")
    result = read_packet(folder)
    oracle = audit(result, pilot.request, "calendar_spread")
    require_behavior(oracle, pilot)
    checks = {"oracle": oracle, "policy-check": reconcile_policy(pilot, policy["received_policy"]),
        "command-check": commands_audit(result.native, pilot, policy["received_policy"])}
    boundary.inspect_loaded(sys.modules)
    if boundary.report()["status"] != "PASS_PURE_BOUNDARY":
        raise ValueError("cold reconciliation attempted forbidden execution")
    authority()
    for name, value in checks.items():
        q.save(output.with_name(name + ".json"), value)
    q.save(output, dict(status=PASS, protected_pins=grant["protected_pins"],
        authority_sha256=q.digest(AUTHORITY),
        **{name + "_sha256": q.digest(output.with_name(name + ".json")) for name in checks},
        pure_boundary=boundary.report(), new_native_sessions=0, native_imports=0,
        failed_receipts_preserved=True, seconds=time.monotonic() - started))
    print(json.dumps(dict(status=PASS, new_native_sessions=0, seconds=time.monotonic() - started)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
