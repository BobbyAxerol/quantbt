"""Source-frozen final grant, retained custody and serial resource limits."""
import json
import os
import time
from hashlib import sha256
from pathlib import Path

from ..pilot164 import u07 as previous
from .. import qualify as q

ROOT, PARENT = previous.ROOT, previous.PARENT
LANE = PARENT / "final-acceptance-01"
SCRATCH = PARENT / "scratch" / LANE.name
TARGET = SCRATCH / "native"
ADMISSION = ROOT / "docs/upgrades/q121-16-4/FINAL_ACCEPTANCE_ADMISSION.md"
ENTRY = LANE / os.environ.get("Q121_FINAL164_ENTRY", "entry-01.json")
IDENTITY = LANE / (ENTRY.stem + "-identity.json")
COLLECTION = LANE / (ENTRY.stem + "-collection.json")
MAX_CALLS = 160
MAX_RETAINED = 11 * 1024**2
PRIOR_SECONDS = 290.5509280093247
digest, save, verify = previous.digest, previous.save, previous.verify
CANDIDATE, CANDIDATE_SHA = previous.CANDIDATE, previous.CANDIDATE_SHA
WHEEL_SHA, EXTENSION_SHA = previous.WHEEL_SHA, previous.EXTENSION_SHA
BUILD_SHA, RUST_PINS_SHA = previous.BUILD_SHA, previous.RUST_PINS_SHA
RUST_PIN_COUNT, REQUIRE_OUTPUT_SEAL = 303, True


def intents():
    return {str(p.relative_to(ROOT)): digest(p)
            for p in PARENT.glob("**/native-session-intents/*.json")
            if not p.is_relative_to(PARENT / "scratch")}


def seal():
    started=time.monotonic()
    if ENTRY.exists() or not ENTRY.name.startswith("entry-") or ENTRY.suffix != ".json":
        raise ValueError("fresh explicit final entry required")
    old = json.loads(previous.ENTRY.read_text())
    verify(old["source_pins"])
    pins = dict(old["source_pins"])
    for pattern in ("tools/q121_runtime/final164/**/*.py", "tools/q121_runtime/final164_*.py",
                    "tests/final_q121164/*.py", "tests/tools/test_final164_*.py"):
        pins.update({str(p.relative_to(ROOT)): digest(p) for p in ROOT.glob(pattern)})
    pins[str(ADMISSION.relative_to(ROOT))] = digest(ADMISSION)
    protocol=ROOT/"docs/upgrades/q121-16-4/FINAL_ACCEPTANCE_PROTOCOL.md"
    pins[str(protocol.relative_to(ROOT))] = digest(protocol)
    pins.update({str(p.relative_to(ROOT)):digest(p)
        for p in (ROOT/"docs/upgrades/q121-16-4").glob("FINAL_ACCEPTANCE_*.md")})
    history = {str(p.relative_to(ROOT)): digest(p) for p in PARENT.rglob("*")
               if p.is_file() and not p.is_relative_to(LANE)
               and not p.is_relative_to(PARENT / "scratch")}
    baseline = intents()
    original = {n: h for n, h in baseline.items() if not (ROOT/n).is_relative_to(LANE)}
    if len(original) != 63:
        raise ValueError("original63intents required before final execution")
    LANE.mkdir(exist_ok=True)
    raw=(json.dumps(history,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    same=next((p for p in sorted(LANE.glob("entry-*-history.json"))
        if not p.is_symlink() and digest(p)==sha256(raw).hexdigest()),None)
    resources(forecast=512*1024 if same is not None else 1024**2)
    from ..pilot164.artifact import verified_members
    import sys
    verified_members(owner=sys.modules[__name__])
    hp = LANE / (ENTRY.stem + "-history.json")
    if same is None:
        save(hp, history)
    else:
        if same.read_bytes() != raw:
            raise ValueError("history sharing requires exact bytes")
        os.link(same,hp)
    save(ENTRY, dict(schema="q121164.final_bounded_acceptance.v1", owner_approved=True,
        admission_sha256=digest(ADMISSION), source_pins=pins, historical_pins=str(hp.relative_to(ROOT)),
        historical_pins_sha256=digest(hp), original_intents=original,
        wheel_sha256=WHEEL_SHA, maximum_account_attempts=MAX_CALLS,maximum_retained_bytes=MAX_RETAINED,
        source_roster=sorted(str(p.relative_to(ROOT)) for p in (ROOT/"tests/final_q121164").glob("test_*.py")),
        predecessor_pins={str(p.relative_to(ROOT)):digest(p) for p in LANE.rglob("*") if p.is_file()},
        d01="OWNER_ACCEPTED_SHORT_SUPPORT_AND_TWO_POLICY_COMPOSITION",
        d02="OWNER_REVIEWED_BLOCKED_THROUGH_EXPIRY_ROLL_THREE_QUARTERLY_CYCLES",
        next_phase=False))
    save(LANE/(ENTRY.stem+"-timing.json"),dict(seconds=time.monotonic()-started))


def entry():
    data = json.loads(ENTRY.read_text())
    if (data["schema"] != "q121164.final_bounded_acceptance.v1" or not data["owner_approved"]
            or data["wheel_sha256"] != WHEEL_SHA or data["maximum_account_attempts"] != MAX_CALLS
            or data["maximum_retained_bytes"] != MAX_RETAINED
            or data["admission_sha256"] != digest(ADMISSION)):
        raise ValueError("exact final authority required")
    verify(data["source_pins"])
    verify(data["predecessor_pins"])
    hp = ROOT/data["historical_pins"]
    if digest(hp) != data["historical_pins_sha256"]:
        raise ValueError("history manifest differs")
    verify(json.loads(hp.read_text()))
    current = intents()
    if any(current.get(n) != h for n, h in data["original_intents"].items()):
        raise ValueError("original intent changed")
    own = list((LANE/"native-session-intents").glob("*.json"))
    if set(current)-set(data["original_intents"]) != {str(p.relative_to(ROOT)) for p in own} or len(own) > MAX_CALLS:
        raise ValueError("unadmitted financial intent")
    return data


def resources(*, forecast=0):
    fs = os.statvfs(ROOT)
    ram = next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines()
               if s.startswith("MemAvailable:"))
    scratch = q.scratch_bytes(SCRATCH) if SCRATCH.exists() else 0
    retained = q.retained_bytes(LANE) if LANE.exists() else 0
    phase = q.retained_bytes(PARENT)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+64*1024**2 or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2
            or retained+forecast > MAX_RETAINED or phase+forecast > 128*1024**2):
        raise ValueError("final acceptance resource admission failed")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                available_ram_bytes=ram, scratch_bytes=scratch,
                retained_bytes=retained, phase_bytes=phase)


def require_gate(role):
    matches = list((LANE/"commands").glob(role+"-*/receipt.json"))
    if not any(json.loads(p.read_text()).get("status") == "PASS"
               and json.loads(p.read_text()).get("entry_sha256") == digest(ENTRY) for p in matches):
        raise ValueError("current entry gate missing: " + role)


def staging():
    r = json.loads((LANE/"restore.json").read_text())
    if r["wheel_sha256"] != WHEEL_SHA:
        raise ValueError("staged wheel differs")
    verify({str((TARGET/n).relative_to(ROOT)): h for n, h in r["files"].items()})


def validate_args(kind,args,name):
    allowed = {"tests/tools/test_final164_control.py"} if kind=="pure" else set(entry()["source_roster"])
    tests=[]
    for arg in args:
        if arg.startswith("--basetemp="):
            if Path(arg.split("=",1)[1]).resolve() != SCRATCH/name:
                raise ValueError("only registered scratch basetemp")
        elif arg.startswith("--junitxml="):
            if Path(arg.split("=",1)[1]).resolve() != LANE/"commands"/name/"junit.xml":
                raise ValueError("only registered JUnit output")
        elif arg.split("::",1)[0] in allowed:
            tests.append(arg)
        else:
            raise ValueError("unadmitted pytest argument or file")
    if (kind=="probe" and args) or (kind!="probe" and not tests):
        raise ValueError("exact declared test roster required")
    return tests
