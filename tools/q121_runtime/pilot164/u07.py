"""Exact one-case U07 successor owner; no account execution during import/init."""
from contextlib import nullcontext
import json
import os
import sys
import time

from . import control as legacy
from .. import qualify as q
from . import u07_guards as guards

ROOT, PARENT = legacy.ROOT, legacy.PARENT
LANE = PARENT / "u07-fee-baseline-native-01"
SCRATCH = PARENT / "scratch" / LANE.name
TARGET, ENTRY = SCRATCH / "native", LANE / "entry.json"
PURE = PARENT / "u07-fee-baseline-successor-02"
PURE_ENTRY_SHA = "11ca75226e3764c9cae6cddb0feae0c26efd5e631680fd2fd0d9d5dfb25190fc"
PREPARATION = PARENT / "u07-successor-pilot-admission-01"
PREPARATION_CLEANUP_SHA = "32f134b9769cc72a4c4d6f1031f1adcd78cf06319d0481eb71c5059bb6710dd8"
MANIFEST = PURE / "commands/seal/sealed/case-manifest.json"
MANIFEST_SHA = "bea380c999654c808638e668cd3da0f85a9f33029f4900858e92bbbcb3b3ec39"
REQUEST_SHA = "7bc2983007d200d7677c4b4904fc4ece830cff879fb9cbb3023aa68104158db3"
EXPECTED_SHA = "580bbe10d80cf3adf69ef8708b0e2b8bf17bae7275054d6cdbf6551106c38b9c"
SELECTED = FINANCIAL_SELECTED = ("U07-main-cancel-remainder",)
COLD_SELECTED = ("U04-cash-20", "U05-partial-one-lot", "U06-quota-grace-daily", *SELECTED)
MAX_CALLS, INTENT_COUNT_BEFORE = 1, 62
ENTRY_SCHEMA = "q121164.u07_one_successor_execution.v1"
CONTEXT_KEY, OWNER_PHASE = "u07-fee-baseline-one-v1", "q121164-u07-one-pilot"
# Old context imports in retained cold tests are compatibility only, never authority.
CHILD_ENV = {"Q121_U04_U07_CONTEXT": "committed-dispatch-v1", "Q121_U07_SUCCESSOR_CONTEXT": CONTEXT_KEY}
RECOVERY, REQUIRE_OUTPUT_SEAL, COLD_FULL_ORACLE = False, True, True
CANDIDATE = PARENT / "native-candidate-carry-price-fee.json"
CANDIDATE_SHA = "d900900bb7635bb5ae916e0ca5ee94206a098cc2e323131058f019c90cd005b1"
WHEEL_SHA = "b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b"
EXTENSION_SHA = "196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626"
BUILD_SHA = "5fa16fe36071b49dcabd714aa3275ba361433d8dcfc93849421fb77239fa85b4"
RUST_PINS_SHA = "0491f258e38afee2647ee4d7ddb20ba37547f9edc2e712fc4d6ec711847cfd9b"
RUST_PIN_COUNT, PRIOR_CHARGE = 303, 219.41768475226127
RESTORE_RETAINED_FORECAST = 64 * 1024
ADMISSION = ROOT / "docs/upgrades/q121-16-4/U07_SUCCESSOR_EXECUTION_ADMISSION.md"
HARNESS_DELTAS = frozenset("tools/q121_runtime/pilot164/" + n + ".py" for n in ("worker", "successor_run", "cleanup"))
ADDITIONS = ("tools/q121_runtime/pilot164/u07.py", "tools/q121_runtime/pilot164/u07_guards.py",
    "tools/q121_runtime/pilot164/u07_run.py", "tests/tools/test_u07_single_pilot.py")
digest, save, verify, allocated = legacy.digest, legacy.save, legacy.verify, q.scratch_bytes


def owner():
    return sys.modules[__name__]


def archived_request_bytes(envelope):
    """Project the typed request to the sealed U07 request format."""
    from quantbt.contracts._shared import canonical_json

    request = json.loads(canonical_json(envelope))
    orders = request["financial"]["order_bundle"]
    if orders.pop("business_response_plan", None) is not None:
        raise ValueError("sealed U07 request cannot carry a business response plan")
    return canonical_json(request).encode()


def cases():
    from ..campaign164_store import BlobStore
    from ..u07164 import cases as successors, original_cases, validate_successor
    if digest(MANIFEST) != MANIFEST_SHA:
        raise ValueError("successor manifest differs")
    rows = json.loads(MANIFEST.read_text())["cases"]
    originals = {c.key:c for c in original_cases()}
    candidates = {c.key:c for c in successors()}
    row, = (r for r in rows if r["key"] == SELECTED[0])
    case = candidates[SELECTED[0]]
    envelope, _ = validate_successor(originals[case.key],case)
    if (row["request_sha256"] != REQUEST_SHA or row["expected_sha256"] != EXPECTED_SHA
            or archived_request_bytes(envelope) != BlobStore(MANIFEST.parent/"blobs").get(row["request_ref"])
            or case.expected_json.encode() != BlobStore(ROOT/row["expected_store"]).get(row["expected_ref"])):
        raise ValueError("exact successor request/expectation differs")
    return {case.key:(case,envelope,row)}


def cold_cases():
    return legacy.cases(selected=COLD_SELECTED[:3]) | cases()


def protected_history():
    entry = json.loads(ENTRY.read_text())
    base = PREPARATION / "historical-pins.json"
    if digest(base) != entry["historical_base_sha256"]:
        raise ValueError("historical base changed")
    delta = LANE / "historical-pins.json"
    if digest(delta) != entry["historical_pins_sha256"]:
        raise ValueError("historical delta changed")
    return json.loads(base.read_text()) | json.loads(delta.read_text())


def load_entry():
    entry = json.loads(ENTRY.read_text());validate_entry(entry)
    if digest(MANIFEST) != MANIFEST_SHA or digest(CANDIDATE) != CANDIDATE_SHA:
        raise ValueError("sealed request/candidate changed")
    verify(entry["source_pins"])
    history=protected_history()
    if len(history) != entry["historical_files"]:
        raise ValueError("historical coverage differs")
    verify(history)
    guards.verify_intents(owner(),entry)
    return entry


def validate_entry(entry):
    expected = dict(schema=ENTRY_SCHEMA,owner_approved=True,maximum_calls=1,
        selected=list(SELECTED),financial_selected=list(SELECTED),intent_count_before=62,
        manifest_sha256=MANIFEST_SHA,request_sha256=REQUEST_SHA,expected_sha256=EXPECTED_SHA,
        wheel_sha256=WHEEL_SHA,candidate_sha256=CANDIDATE_SHA,native_builds_authorized=0,
        prior_charged_seconds=PRIOR_CHARGE)
    if any(type(entry.get(k)) is not type(v) or entry.get(k) != v for k,v in expected.items()):
        raise ValueError("exact one-case successor authority required")


def verify_staging():
    if digest(CANDIDATE) != CANDIDATE_SHA:
        raise ValueError("candidate changed")
    candidate = json.loads(CANDIDATE.read_text())
    restored = json.loads((LANE/"restore.json").read_text())
    if restored["files"] != candidate["files"] or restored["wheel_sha256"] != WHEEL_SHA:
        raise ValueError("staging binding differs")
    verify({str((TARGET/n).relative_to(ROOT)):h for n,h in candidate["files"].items()})


def command_owner(command):
    fd = int(os.environ.get("Q121_FOUR_PILOT_OWNER_FD","-1"))
    if fd < 0 or os.environ.get("Q121_U07_SUCCESSOR_CONTEXT") != CONTEXT_KEY:
        raise ValueError("explicit one-case inherited owner required")
    opened = os.fstat(fd);lock = ROOT/".maturin/q121-runtime-owner.lock"
    current = lock.stat();metadata = json.loads(lock.read_text())
    if ((opened.st_dev,opened.st_ino) != (current.st_dev,current.st_ino)
            or opened.st_nlink != 1 or metadata["pid"] != os.getppid() or metadata["phase"] != OWNER_PHASE):
        raise ValueError("one-case owner identity differs")
    return nullcontext(dict(pid=os.getppid(),command=command))


def init():
    start = time.monotonic()
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("fresh one-case execution roots required")
    if digest(PURE/"entry.json") != PURE_ENTRY_SHA or digest(PREPARATION/"cleanup.json") != PREPARATION_CLEANUP_SHA:
        raise ValueError("input/admission custody differs")
    previous = json.loads((PURE/"entry.json").read_text())
    old = previous["source_pins"]
    changed = {n:dict(before=h,after=digest(ROOT/n)) for n,h in old.items() if digest(ROOT/n) != h}
    if set(changed) != HARNESS_DELTAS:
        raise ValueError("only reviewed worker/launcher/cleanup hooks may change")
    preparation=json.loads((PREPARATION/"cleanup.json").read_text())
    inventory_path=PREPARATION/"inventory.json"
    if digest(inventory_path) != preparation["inventory_sha256"]:
        raise ValueError("admission inventory changed")
    inventory=json.loads(inventory_path.read_text())
    base_path = PREPARATION/"historical-pins.json"
    if digest(base_path) != inventory["historical_pins_sha256"]:
        raise ValueError("admission historical base changed")
    base = json.loads(base_path.read_text());verify(base)
    current = {str(p.relative_to(ROOT)):digest(p) for p in PARENT.rglob("*")
        if p.is_file() and not p.is_relative_to(PARENT/"scratch")}
    if any(current.get(n) != h for n,h in base.items()):
        raise ValueError("historical evidence changed")
    intents = guards.intent_pins(owner())
    if len(intents) != 62 or intents != previous["intent_pins"]:
        raise ValueError("exact62spent intents required")
    resources(forecast=1280*1024)
    from .artifact import verified_members
    verified_members(owner=owner())
    pins = {n:digest(ROOT/n) for n in old}
    pins.update({n:digest(ROOT/n) for n in (*ADDITIONS,str(ADMISSION.relative_to(ROOT)))})
    LANE.mkdir()
    save(LANE/"historical-pins.json",{n:h for n,h in current.items() if n not in base})
    save(ENTRY,dict(schema=ENTRY_SCHEMA,owner_approved=True,maximum_calls=1,selected=SELECTED,
        financial_selected=SELECTED,intent_count_before=62,manifest_sha256=MANIFEST_SHA,
        request_sha256=REQUEST_SHA,expected_sha256=EXPECTED_SHA,wheel_sha256=WHEEL_SHA,
        candidate_sha256=CANDIDATE_SHA,native_builds_authorized=0,prior_charged_seconds=PRIOR_CHARGE,
        source_pins=pins,approved_harness_deltas=changed,original_intent_pins=intents,
        historical_base_sha256=digest(base_path),historical_pins_sha256=digest(LANE/"historical-pins.json"),
        historical_files=len(current),admission_sha256=digest(ADMISSION)))
    save(LANE/"entry-timing.json",dict(seconds=time.monotonic()-start,native_calls=0))
    save(LANE/"entry-resources.json",resources(forecast=1280*1024))


def resources(**kwargs):return guards.resources(owner(),**kwargs)
def spent(**kwargs):return guards.spent(owner(),**kwargs)
def validate_elapsed(prior,elapsed):return guards.validate_elapsed(owner(),prior,elapsed)
def validate_command(role,name):return guards.validate_command(role,name)
def before_command(role,name,key):return guards.before_command(owner(),role,name,key)
def require_gate(role):return guards.require_gate(owner(),role)
def require_case(key,**kwargs):return guards.require_case(owner(),key,**kwargs)
def cleanup_command_seconds(entry_seconds):return spent()-entry_seconds
def validate_cleanup(total):return guards.validate_cleanup(owner(),total)
def saved_packets():return guards.saved_packets(owner())
def packet_store(packet):return guards.packet_store(owner(),packet)
