"""Authenticate published PASS evidence without replaying accounts or old failures."""
import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET

from .. import qualify as q
from .context import PHASE, ROOT, source_pins

COMMIT = "915fc57"
OWNER = "test_n07_n14_financial_owner_rejects_legacy_rewind_and_owns_output"
PUBLIC = "tests/liquidity_q121165/test_fxnative165_public.py"
WHEEL_SHA = "e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa"


def approved_public_bytes(previous):
    return previous.replace(b"capture import invoke, snapshot", b"capture import invoke, invoke_owner, snapshot").replace(
        b'owner = invoke("N07-N14-financial-owner",', b'owner = invoke_owner("N07-N14-financial-owner",')


def reconcile():
    facts = ROOT / "docs/upgrades/q121-16-5/fx_public_successor_result.json"
    committed = subprocess.check_output(["git", "show", COMMIT + ":" + str(facts.relative_to(ROOT))], cwd=ROOT)
    if hashlib.sha256(committed).hexdigest() != q.digest(facts):
        raise ValueError("published predecessor facts changed")
    data = json.loads(committed)
    prior = PHASE / "fx-public-successor-01"
    seal = json.loads((prior / "seal.json").read_text())
    if q.digest(prior / "seal.json") != data["seal_sha256"]:
        raise ValueError("published predecessor source seal changed")
    current = source_pins()
    production = lambda values: {n: h for n, h in values.items() if n.startswith(("src/", "rust/"))}
    if production(seal["pins"]) != production(current):
        raise ValueError("production/Rust inventory or content changed")
    allowed = {PUBLIC, "tests/tools/test_fxnative165_qualification.py",
               *("tools/q121_runtime/fxnative165/" + n + ".py" for n in
                 ("capture", "context", "consumer", "register"))}
    delta = {n for n, h in seal["pins"].items() if q.digest(ROOT / n) != h}
    if not delta <= allowed:
        raise ValueError("unapproved predecessor delta: " + repr(delta - allowed))
    changes = {}
    for name in delta:
        previous = subprocess.check_output(["git", "show", COMMIT + ":" + name], cwd=ROOT)
        if hashlib.sha256(previous).hexdigest() != seal["pins"][name]:
            raise ValueError("historical source reconstruction mismatch: " + name)
        if name == PUBLIC and (ROOT / name).read_bytes() != approved_public_bytes(previous):
            raise ValueError("only explicit owner capture call/import may change")
        changes[name] = dict(previous=seal["pins"][name], current=q.digest(ROOT / name),
                             previous_git_commit=COMMIT)
    pins = dict(seal["predecessor_pins"])
    pins.update(data["evidence_pins"])
    pins[str(facts.relative_to(ROOT))] = q.digest(facts)
    pins[str((prior / "seal.json").relative_to(ROOT))] = data["seal_sha256"]
    static = data["terminal_static_verification"]
    pins[static["receipt_path"]] = static["receipt_sha256"]
    cleanup = prior / "cleanup/receipt.json"
    if json.loads(cleanup.read_text()) != data["cleanup"] or data["cleanup"]["status"] != "PASS":
        raise ValueError("published predecessor cleanup changed")
    pins[str(cleanup.relative_to(ROOT))] = q.digest(cleanup)
    for call in data["public"]["calls"]:
        pins[call["intent"]] = call["intent_sha256"]
        if call["result"] is not None:
            pins[call["result"]] = call["result_sha256"]
        elif (ROOT / call["intent"].replace("-intent.json", "-result.json")).exists():
            raise ValueError("historical missing owner output must not be reconstructed")
    for name, sha in pins.items():
        if q.digest(ROOT / name) != sha:
            raise ValueError("published predecessor evidence changed: " + name)
    if (data["status"] != "FAIL_RETAINED_OPAQUE_OWNER_CAPTURE" or data["new_attempts_consumed"] != 24
            or data["wheel_sha256"] != WHEEL_SHA or data["public"]["owner_assertions_executed"]):
        raise ValueError("predecessor attempts/failure/identity mismatch")
    reports = json.loads((prior / "commands/fx/test-results.json").read_text())
    passed = [r["nodeid"] for r in reports["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    failed = [r["nodeid"] for r in reports["reports"] if r["outcome"] == "failed"]
    cases = list(ET.parse(prior / "commands/fx/junit.xml").getroot().iter("testcase"))
    if (passed != data["public"]["passed_nodes"] or len(set(passed)) != 23
            or failed != [PUBLIC + "::" + OWNER] or failed != data["public"]["failed_nodes"]
            or len(cases) != 24 or sum(c.find("failure") is not None for c in cases) != 1
            or any(c.find(t) is not None for c in cases for t in ("skipped", "error"))):
        raise ValueError("published PASS/JUnit/node roster mismatch")
    intents = list((prior / "synthetic-calls").glob("call-*-intent.json"))
    results = list((prior / "synthetic-calls").glob("call-*-result.json"))
    if len(intents) != 24 or len(results) != 23:
        raise ValueError("predecessor call inventory changed")
    build = PHASE / "fx-native-qualification-01/commands/native-build"
    receipt = json.loads((build / "receipt.json").read_text())
    if (receipt["status"] != "PASS" or list(receipt["output_wheels"].values()) != [WHEEL_SHA]
            or json.loads((build / "rust-pins.json").read_text()) != q.pins(rust_only=True)):
        raise ValueError("unchanged exact Rust build required")
    return dict(pins=pins, approved_deltas=changes, previous_charge=static["aggregate_charged_seconds"],
                reuse=dict(status="COLD_VERIFIED_NOT_RERUN", passed_nodes=passed,
                    old_failed_owner=failed[0], old_owner_output="MISSING_UNCHANGED",
                    prior_attempts=24, new_planned_attempts=21, cumulative_planned_attempts=45,
                    production_unchanged=True, wheel_sha256=WHEEL_SHA))
