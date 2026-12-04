"""Bind N13 cold qualification to committed packets and 42 actual PASS witnesses."""
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET

from .. import qualify as q
from .context import PHASE, ROOT, source_pins
from .n13_oracle import require
from .owner_reuse import WHEEL_SHA

COMMIT = "7253813"
PACKAGE = "tests/liquidity_q121165/test_fxnative165_packages.py"
FIXTURE = "tests/liquidity_q121165/fxnative165_package_fixtures.py"
N13 = PACKAGE + "::test_n13_actual_package_scheduling_failure_rolls_back_only_current_fx_event"


def approved_package_bytes(previous):
    value = previous.replace(b"capture import invoke, snapshot", b"capture import encode, invoke, snapshot\n"
        b"from tools.q121_runtime.fxnative165.n13_oracle import assert_n13_rollback")
    head, separator, _ = value.partition(b"    assert raised.value.failed_operation == 10_020\n")
    require(bool(separator), "original N13 assertion boundary required")
    return head + (b"    assert_n13_rollback(encode(before.native), encode(partial),\n"
                   b"                        failed_operation=raised.value.failed_operation,\n"
                   b"                        capital_payload=(0, -1, 0, 700))\n")


def reconcile():
    facts = ROOT / "docs/upgrades/q121-16-5/fx_owner_successor_result.json"
    committed = subprocess.check_output(["git", "show", COMMIT + ":" + str(facts.relative_to(ROOT))], cwd=ROOT)
    require(hashlib.sha256(committed).hexdigest() == q.digest(facts), "published predecessor facts changed")
    data = json.loads(committed)
    prior = PHASE / "fx-owner-successor-01"
    seal = json.loads((prior / "seal.json").read_text())
    require(q.digest(prior / "seal.json") == data["seal_sha256"], "predecessor seal changed")
    current = source_pins()
    production = lambda pins: {n: h for n, h in pins.items() if n.startswith(("src/", "rust/"))}
    require(production(current) == production(seal["pins"]), "production/Rust inventory changed")
    allowed = {PACKAGE, FIXTURE, "tests/tools/test_fxnative165_qualification.py",
               *("tools/q121_runtime/fxnative165/" + n + ".py" for n in ("context", "register", "run"))}
    delta = {n for n, h in seal["pins"].items() if q.digest(ROOT / n) != h}
    require(delta <= allowed, "unapproved source delta: " + repr(delta - allowed))
    changes = {}
    for name in delta:
        old = subprocess.check_output(["git", "show", COMMIT + ":" + name], cwd=ROOT)
        require(hashlib.sha256(old).hexdigest() == seal["pins"][name], "historical source mismatch")
        if name == PACKAGE:
            require((ROOT / name).read_bytes() == approved_package_bytes(old), "N13-only test extraction required")
        if name == FIXTURE:
            expected = old.replace(b"    deposit = FinancialOperation(", b"    withdrawal = FinancialOperation(").replace(
                b"    return replace(request, operations=(deposit,))", b"    return replace(request, operations=(withdrawal,))")
            require((ROOT / name).read_bytes() == expected, "fixture financial inputs must not change")
        changes[name] = dict(previous=seal["pins"][name], current=q.digest(ROOT / name), previous_git_commit=COMMIT)
    pins = dict(seal["predecessor_pins"])
    pins.update(data["evidence_pins"])
    pins[str(facts.relative_to(ROOT))] = q.digest(facts)
    pins[str((prior / "seal.json").relative_to(ROOT))] = data["seal_sha256"]
    static = data["terminal_static_verification"]
    pins[static["receipt_path"]] = static["receipt_sha256"]
    cleanup = prior / "cleanup/receipt.json"
    require(json.loads(cleanup.read_text()) == data["cleanup"] and data["cleanup"]["status"] == "PASS",
            "predecessor cleanup changed")
    for name, sha in pins.items():
        require(q.digest(ROOT / name) == sha, "predecessor evidence changed: " + name)
    require(data["status"] == "FAIL_RETAINED_N13_ORACLE_CAPITAL_DIRECTION"
            and data["cumulative_attempts"] == 45 and data["new_attempts"] == 21
            and data["wheel_sha256"] == WHEEL_SHA, "predecessor disposition/attempt mismatch")
    reports = json.loads((prior / "commands/fx/test-results.json").read_text())
    passed = [r["nodeid"] for r in reports["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    failed = [r["nodeid"] for r in reports["reports"] if r["outcome"] == "failed"]
    prior_passes = data["reused_public"]["passed_nodes"]
    require(passed == data["passed_nodes"] and len(passed) == 19 and failed == [N13], "N13-only failure required")
    require(len(prior_passes) == 23 and len(set(prior_passes + passed)) == 42, "42 unique PASS witnesses required")
    cases = list(ET.parse(prior / "commands/fx/junit.xml").getroot().iter("testcase"))
    require(len(cases) == 20 and sum(c.find("failure") is not None for c in cases) == 1
            and not any(c.find(t) is not None for c in cases for t in ("error", "skipped")), "JUnit mismatch")
    require(not (PHASE / "fx-public-successor-01/synthetic-calls/call-023-result.json").exists(),
            "old missing owner output must remain missing")
    build = PHASE / "fx-native-qualification-01/commands/native-build"
    receipt = json.loads((build / "receipt.json").read_text())
    require(receipt["status"] == "PASS" and list(receipt["output_wheels"].values()) == [WHEEL_SHA]
            and json.loads((build / "rust-pins.json").read_text()) == q.pins(rust_only=True), "changed Rust build")
    paths = {kind + tag: str((prior / "synthetic-calls" / ("call-" + tag + "-" + kind + ".json")).relative_to(ROOT))
             for tag in ("019", "020") for kind in ("intent", "result")}
    paths["snapshot"] = str((prior / "synthetic-calls/snapshot-004.json").relative_to(ROOT))
    require(set(paths.values()) <= pins.keys(), "published N13 packet pins required")
    return dict(pins=pins, approved_deltas=changes, previous_charge=static["aggregate_charged_seconds"],
        reuse=dict(status="42_ACTUAL_PASS_COLD_VERIFIED_NOT_RERUN", passed_nodes=prior_passes + passed,
                   old_failed_node=N13, n13_packet_paths=paths, prior_attempts=45,
                   additional_new_control_accounts=0, wheel_sha256=WHEEL_SHA))
