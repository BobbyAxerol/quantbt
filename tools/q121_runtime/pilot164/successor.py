"""Explicit four-case grant and custody; no native import or account execution."""
import json
import math
import os
import sys
from pathlib import Path
import time
from contextlib import nullcontext

from . import control as legacy
from .. import qualify as q

ROOT, PARENT, PREP = legacy.ROOT, legacy.PARENT, legacy.PREP
CONTEXT_KEY = os.environ.get("Q121_U04_U07_CONTEXT", "four-pilot-v1")
if CONTEXT_KEY not in ("four-pilot-v1", "committed-dispatch-v1"):
    raise ValueError("known explicit pilot context required")
RECOVERY = CONTEXT_KEY == "committed-dispatch-v1"
LANE = PARENT / ("u04-u07-native-03" if RECOVERY else "u04-u07-native-02")
SCRATCH = PARENT / "scratch" / LANE.name
TARGET, ENTRY = SCRATCH / "native", LANE / "entry.json"
MANIFEST, MANIFEST_SHA = legacy.MANIFEST, legacy.MANIFEST_SHA
SELECTED = legacy.SELECTED[1:]
FINANCIAL_SELECTED = SELECTED[1:] if RECOVERY else SELECTED
MAX_CALLS = len(FINANCIAL_SELECTED)
ENTRY_SCHEMA = "q121164.u04_u07.recovery_entry.v1" if RECOVERY else "q121164.u04_u07.four_pilot_entry.v1"
PRIOR_CHARGE = 58.929098876193166 if RECOVERY else 0.0
CANDIDATE = PARENT / "native-candidate-carry-price-fee.json"
CANDIDATE_SHA = "d900900bb7635bb5ae916e0ca5ee94206a098cc2e323131058f019c90cd005b1"
WHEEL_SHA = "b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b"
EXTENSION_SHA = "196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626"
BUILD_SHA = "5fa16fe36071b49dcabd714aa3275ba361433d8dcfc93849421fb77239fa85b4"
RUST_PINS_SHA = "0491f258e38afee2647ee4d7ddb20ba37547f9edc2e712fc4d6ec711847cfd9b"
RUST_PIN_COUNT, INTENT_COUNT_BEFORE = 303, 59 if RECOVERY else 58
REQUIRE_OUTPUT_SEAL = COLD_FULL_ORACLE = True
RESTORE_RETAINED_FORECAST = 64*1024
ADMISSION = ROOT / "docs/upgrades/q121-16-4" / ("U04_U07_COMMITTED_RECOVERY_ADMISSION.md"
    if RECOVERY else "U04_U07_FOUR_PILOT_EXECUTION_ADMISSION.md")
QUALIFICATION = PARENT / "carry-price-fee-native"
QUALIFIED_SOURCE_SHA = "32a143d0b6a5fef1890f2ece69b4710da6d6166ed8d41b2c43a0f194e4c50218"
QUALIFIED_RECEIPT_SHA = "90ce3d7cfb3c7ac3a064961b19bef425f5e7d33f612f2b34ab5876a4c97cd3c3"
HARNESS_DELTAS = frozenset("tools/q121_runtime/pilot164/" + n + ".py"
    for n in ("control", "worker", "artifact", "forecast", "cleanup"))
if RECOVERY:
    HARNESS_DELTAS = frozenset("tools/q121_runtime/pilot164/"+n+".py"
        for n in ("oracle", "successor", "successor_run", "worker", "cleanup")) | frozenset({
            "tests/tools/u04_u07_literal.py", "tests/tools/test_u04_u07_successor.py"})
digest, save, verify = legacy.digest, legacy.save, legacy.verify
allocated = q.scratch_bytes


def cases():
    return legacy.cases(selected=SELECTED)


def validate_command(role, name):
    if not name.replace("-", "").isalnum() or not name.startswith(role+"-"):
        raise ValueError("hyphenated role-prefixed command name required")


def verify_staging():
    if digest(CANDIDATE) != CANDIDATE_SHA:
        raise ValueError("candidate custody differs before import")
    candidate = json.loads(CANDIDATE.read_text())
    restored = json.loads((LANE/"restore.json").read_text())
    if restored["files"] != candidate["files"] or restored["wheel_sha256"] != WHEEL_SHA:
        raise ValueError("staging binding differs before import")
    verify({str((TARGET/name).relative_to(ROOT)):h for name,h in candidate["files"].items()})


def intent_paths():
    return sorted(p for p in PARENT.rglob("*.json")
        if p.parent.name in ("native-session-intents", "session-intents"))


def validate_entry(entry):
    if (entry.get("schema") != ENTRY_SCHEMA
            or entry.get("owner_approved") is not True or entry.get("maximum_calls") != MAX_CALLS
            or entry.get("selected") != list(SELECTED)
            or entry.get("manifest_sha256") != MANIFEST_SHA
            or entry.get("wheel_sha256") != WHEEL_SHA
            or entry.get("candidate_sha256") != CANDIDATE_SHA
            or entry.get("intent_count_before") != INTENT_COUNT_BEFORE
            or RECOVERY and entry.get("financial_selected") != list(FINANCIAL_SELECTED)
            or entry.get("native_builds_authorized") != 0):
        raise ValueError("exact four-case successor grant required")


def spent(*, current=None):
    total = PRIOR_CHARGE
    for path in (LANE / "guards").glob("*/entry.json"):
        receipt = path.with_name("receipt.json")
        if not receipt.exists():
            if path.parent.name == (current or os.environ.get("Q121_FOUR_PILOT_COMMAND")):
                continue
            raise ValueError("nonterminal command; no implicit retry")
        total += json.loads(receipt.read_text())["seconds"]
    if (LANE / "entry-timing.json").exists():
        total += json.loads((LANE / "entry-timing.json").read_text())["seconds"]
    return total


def validate_elapsed(prior, elapsed):
    if (not math.isfinite(prior) or not math.isfinite(elapsed) or prior < 0 or elapsed < 0
            or elapsed > 120 or prior+elapsed > 1200):
        raise ValueError("terminal command or aggregate time guard")


def cleanup_command_seconds(entry_seconds):
    return spent()-entry_seconds


def resources(*, forecast=0, current=None):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
        if r.startswith("MemAvailable:"))
    scratch = allocated(SCRATCH) if SCRATCH.exists() else 0
    retained = allocated(LANE) if LANE.exists() else 0
    if RECOVERY:
        retained += allocated(PARENT/"u04-u07-native-02")
    phase, seconds = q.retained_bytes(PARENT), spent(current=current)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+64*1024**2 or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2
            or retained+forecast > 3*1024**2 or phase+forecast > 128*1024**2
            or seconds > 1200):
        raise ValueError("four-pilot resource admission failed")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
        available_ram_bytes=ram, scratch_bytes=scratch, incremental_retained_bytes=retained,
        phase_unique_inode_allocated_bytes=phase, charged_command_seconds=seconds)


def command_owner(command):
    fd = int(os.environ.get("Q121_FOUR_PILOT_OWNER_FD", "-1"))
    if fd < 0:
        raise ValueError("inherited serial runtime owner required")
    opened = os.fstat(fd)
    lock = ROOT / ".maturin/q121-runtime-owner.lock"
    current = lock.lstat()
    metadata = json.loads(lock.read_text())
    if ((opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino)
            or opened.st_nlink != 1 or metadata["pid"] != os.getppid()
            or metadata["phase"] != "q121164-four-pilot"):
        raise ValueError("inherited runtime owner identity differs")
    return nullcontext(dict(pid=os.getppid(), command=command))


def load_entry():
    entry = json.loads(ENTRY.read_text()); validate_entry(entry)
    if digest(MANIFEST) != MANIFEST_SHA or digest(CANDIDATE) != CANDIDATE_SHA:
        raise ValueError("sealed request/candidate changed")
    verify(entry["source_pins"])
    history = LANE / "historical-pins.json"
    if digest(history) != entry["historical_pins_sha256"]:
        raise ValueError("historical pin manifest changed")
    verify(protected_history())
    return entry


def protected_history():
    current = json.loads((LANE/"historical-pins.json").read_text())
    if RECOVERY:
        from .recovery import prior_history
        return prior_history(sys.modules[__name__]) | current
    return current


def require_gate(role):
    for path in (LANE / "commands").glob(role + "*/receipt.json"):
        guard = LANE / "guards" / path.parent.name / "receipt.json"
        if guard.exists():
            a, b = json.loads(path.read_text()), json.loads(guard.read_text())
            if (a["status"] == b["status"] == "PASS"
                    and a["entry_sha256"] == b["entry_sha256"] == digest(ENTRY)):
                return
    raise ValueError("current-entry child and guard PASS required: " + role)


def require_case(key, *, current=None):
    prior = sorted((LANE / "native-session-intents").glob("*.json"))
    if len(prior) >= MAX_CALLS or key != FINANCIAL_SELECTED[len(prior)]:
        raise ValueError("four-case order/cap/spent slot; no retry")
    outputs = set()
    for i, path in enumerate(prior):
        old = json.loads(path.read_text())
        if old.get("binding", {}).get("key") != FINANCIAL_SELECTED[i]:
            raise ValueError("prior intent roster/binding differs")
        output = ROOT / old["output"]
        outputs.add(output.name)
        receipt = LANE / "guards" / output.name / "receipt.json"
        if not receipt.exists() or json.loads(receipt.read_text())["status"] != "PASS":
            raise ValueError("prior financial intent is not fully qualified")
    active = current or os.environ.get("Q121_FOUR_PILOT_COMMAND")
    if outputs != {p.name for p in (LANE/"guards").glob("case-*") if p.name != active}:
        raise ValueError("missing intent or uncertain prior case; no retry")


def saved_packets():
    paths=sorted((LANE/"native-session-intents").glob("*.json"))
    if len(paths)!=MAX_CALLS:
        raise ValueError("exact saved intent roster required")
    packets=[]
    rows={r["key"]:r for r in json.loads(MANIFEST.read_text())["cases"]}
    for key,path in zip(FINANCIAL_SELECTED,paths,strict=True):
        intent=json.loads(path.read_text());binding=intent["binding"]
        output=ROOT/intent["output"]
        if (binding["key"]!=key or binding["entry_sha256"]!=digest(ENTRY)
                or binding["native_wheel_sha256"]!=WHEEL_SHA or intent["native_calls"]!=1
                or binding["request_sha256"]!=rows[key]["request_sha256"]
                or binding["expected_sha256"]!=rows[key]["expected_sha256"]
                or output.parent!=LANE/"commands" or not output.name.startswith("case-")
                or not (output/"full-output.json").is_file()
                or json.loads((output/"binding.json").read_text())!=binding):
            raise ValueError("missing/duplicate or changed intent-bound packet")
        guard=LANE/"guards"/output.name/"receipt.json"
        if not guard.is_file() or (json.loads(guard.read_text())["status"],
                json.loads(guard.read_text())["entry_sha256"]) != ("PASS",digest(ENTRY)):
            raise ValueError("packet's financial guard is not PASS")
        packets.append(output/"full-output.json")
    if set(packets)!=set((LANE/"commands").glob("case-*/full-output.json")):
        raise ValueError("unbound or duplicate cold packet")
    if RECOVERY:
        require_gate("recover")
        from .recovery import prior_packet
        return [prior_packet(sys.modules[__name__])] + packets
    return packets


def packet_store(packet):
    if RECOVERY and packet.parent == PARENT/"u04-u07-native-02/commands/case-01":
        return PARENT/"u04-u07-native-02/blobs"
    return LANE/"blobs"


def recover(output):
    from .recovery import audit_prior
    return audit_prior(sys.modules[__name__], output)


def qualified_source_lineage():
    folder=QUALIFICATION / "commands/native-domain-regression-01"
    if digest(folder/"source-pins.json")!=QUALIFIED_SOURCE_SHA or digest(folder/"receipt.json")!=QUALIFIED_RECEIPT_SHA:
        raise ValueError("qualified source manifest/receipt custody differs")
    if RECOVERY:
        from .recovery import prior_entry
        pins = prior_entry(sys.modules[__name__])["source_pins"]
    else:
        pins = json.loads((folder/"source-pins.json").read_text())
    changed = {n: dict(before=h, after=digest(ROOT/n)) for n,h in pins.items() if digest(ROOT/n) != h}
    if set(changed) != HARNESS_DELTAS:
        raise ValueError("only explicit research-harness/oracle source deltas allowed")
    return pins, changed


def init():
    if RECOVERY:
        from .recovery import init as initialize
        return initialize(sys.modules[__name__])
    start = time.monotonic()
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("fresh successor roots required")
    resources(forecast=3*1024**2)
    old_intents = intent_paths()
    if len(old_intents) != INTENT_COUNT_BEFORE:
        raise ValueError("original intent counter changed")
    old_pins, changed = qualified_source_lineage()
    from .artifact import verified_members
    verified_members(owner=sys.modules[__name__])
    history = {str(p.relative_to(ROOT)):digest(p) for p in PARENT.rglob("*")
        if p.is_file() and not p.is_relative_to(PARENT/"scratch")}
    pins = {n:digest(ROOT/n) for n in old_pins}
    for pattern in ("tools/q121_runtime/pilot164/*.py", "tests/tools/*u04_u07*.py"):
        pins.update({str(p.relative_to(ROOT)):digest(p) for p in ROOT.glob(pattern)})
    pins[str(ADMISSION.relative_to(ROOT))] = digest(ADMISSION)
    LANE.mkdir()
    save(LANE/"historical-pins.json", history)
    save(ENTRY, dict(schema="q121164.u04_u07.four_pilot_entry.v1", owner_approved=True,
        maximum_calls=4, selected=SELECTED, manifest_sha256=MANIFEST_SHA,
        wheel_sha256=WHEEL_SHA, candidate_sha256=CANDIDATE_SHA, source_pins=pins,
        historical_pins_sha256=digest(LANE/"historical-pins.json"), historical_files=len(history),
        original_intent_pins={str(p.relative_to(ROOT)):digest(p) for p in old_intents},
        intent_count_before=58, approved_harness_deltas=changed,
        scratch_inventory=[str(SCRATCH.relative_to(ROOT))], native_builds_authorized=0,
        phase="Q121-16.4", admission_sha256=digest(ADMISSION)))
    save(LANE/"entry-timing.json", dict(seconds=time.monotonic()-start, native_calls=0))
    save(LANE/"entry-resources.json", resources(forecast=1536*1024))


if __name__ == "__main__":
    from ..owner import runtime_owner
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121164-four-pilot-init", command=[__file__]):
        init()
