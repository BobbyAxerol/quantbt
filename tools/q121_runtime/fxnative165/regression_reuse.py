"""Authenticate the exact unfinished regression suffix without replaying passes."""
import ast
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET

from .. import qualify as q
from .context import PHASE, ROOT, source_pins
from .n13_oracle import require
from .owner_reuse import WHEEL_SHA

COMMIT = "f597a40"
CONSUMER = "tools/q121_runtime/fxnative165/consumer.py"


def reconcile():
    facts = ROOT / "docs/upgrades/q121-16-5/fx_n13_successor_result.json"
    committed = subprocess.check_output(["git", "show", COMMIT + ":" + str(facts.relative_to(ROOT))], cwd=ROOT)
    require(hashlib.sha256(committed).hexdigest() == q.digest(facts), "published predecessor facts changed")
    data = json.loads(committed)
    prior = PHASE / "fx-n13-cold-successor-01"
    seal = json.loads((prior / "seal.json").read_text())
    require(q.digest(prior / "seal.json") == data["seal_sha256"], "predecessor seal changed")
    current = source_pins()
    production = lambda pins: {n: h for n, h in pins.items() if n.startswith(("src/", "rust/"))}
    require(production(current) == production(seal["pins"]), "production/Rust inventory changed")
    allowed = {"tests/tools/test_fxnative165_qualification.py",
               *("tools/q121_runtime/fxnative165/" + n + ".py" for n in ("context", "register", "run", "consumer"))}
    delta = {n for n, h in seal["pins"].items() if q.digest(ROOT / n) != h}
    require(delta <= allowed, "unapproved source delta: " + repr(delta - allowed))
    changes = {}
    for name in delta:
        old = subprocess.check_output(["git", "show", COMMIT + ":" + name], cwd=ROOT)
        require(hashlib.sha256(old).hexdigest() == seal["pins"][name], "historical source mismatch")
        if name == CONSUMER:
            def stable(text):
                return [ast.dump(n) for n in ast.parse(text).body
                        if isinstance(n, ast.FunctionDef) and n.name == "identity"
                        or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "REGRESSION" for t in n.targets)]
            require(stable(old) == stable((ROOT / name).read_text()), "identity/financial regression roster changed")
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
    require(data["status"] == "N13_COLD_PASS_REGRESSION_GUARD_FAIL_RETAINED"
            and data["cumulative_bounded_attempts"] == 45 and data["new_bounded_control_accounts"] == 0
            and data["wheel_sha256"] == WHEEL_SHA and data["n13"]["status"] == "PASS_COLD_SAVED_PACKET_QUALIFICATION",
            "predecessor N13/attempt/identity mismatch")
    result_path = prior / "commands/regression/test-results.json"
    reports = json.loads(result_path.read_text())
    roster = reports["roster"]
    passed = [r["nodeid"] for r in reports["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    failed = [r["nodeid"] for r in reports["reports"] if r["outcome"] == "failed"]
    require(len(roster) == len(set(roster)) == 2816 and len(passed) == len(set(passed)) == 2709,
            "predecessor roster/PASS counts changed")
    grouped = {}
    for report in reports["reports"]:
        grouped.setdefault(report["nodeid"], []).append(report)
    for node in passed:
        phases = grouped[node]
        require(len(phases) == 3 and {r["when"]: r["outcome"] for r in phases}
                == {"setup": "passed", "call": "passed", "teardown": "passed"}, "incomplete PASS node")
    passed_set = set(passed)
    remaining = [node for node in roster if node not in passed_set]
    require(len(remaining) == 107 and failed == data["regression"]["failed_nodes"]
            and len(failed) == 1 and failed[0] in remaining, "exact unfinished suffix required")
    allowed_files = {"tests/liquidity_q121165/test_fxoutput_" + n + ".py" for n in ("ledger", "bound", "guard")}
    require(all(n.split("::")[0] in allowed_files for n in remaining), "unapproved remaining test file")
    cold_exit = json.loads((prior / "cold-exit.json").read_text())
    require(remaining == cold_exit["regression"]["remaining_nodes"], "published remaining roster changed")
    cases = list(ET.parse(prior / "commands/regression/junit.xml").getroot().iter("testcase"))
    require(len(cases) == 2710 and sum(c.find("failure") is not None for c in cases) == 1
            and not any(c.find(t) is not None for c in cases for t in ("error", "skipped")), "JUnit mismatch")
    require(not (PHASE / "fx-public-successor-01/synthetic-calls/call-023-result.json").exists(),
            "old missing owner output must remain missing")
    build = PHASE / "fx-native-qualification-01/commands/native-build"
    receipt = json.loads((build / "receipt.json").read_text())
    require(receipt["status"] == "PASS" and list(receipt["output_wheels"].values()) == [WHEEL_SHA]
            and json.loads((build / "rust-pins.json").read_text()) == q.pins(rust_only=True), "changed Rust build")
    return dict(pins=pins, approved_deltas=changes, previous_charge=static["aggregate_charged_seconds"],
        reuse=dict(status="2709_ACTUAL_REGRESSION_PASS_VERIFIED_NOT_RERUN", passed_count=2709,
                   prior_roster_count=2816, remaining_nodes=remaining, prior_failed_nodes=failed,
                   prior_results_path=str(result_path.relative_to(ROOT)), prior_results_sha256=q.digest(result_path),
                   passed_nodeids_sha256=hashlib.sha256(json.dumps(passed, sort_keys=True).encode()).hexdigest(),
                   reused_actual_fx_controls=42, n13_cold_status=data["n13"]["status"],
                   prior_attempts=45, additional_new_control_accounts=0, wheel_sha256=WHEEL_SHA))
