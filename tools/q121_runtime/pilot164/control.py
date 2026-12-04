"""Create-only grant, source custody and resource checks for five native calls."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import time

ROOT = Path(__file__).resolve().parents[3]
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
LANE = PARENT / "u04-u07-native-01"
SCRATCH = LANE / "scratch"
TARGET = SCRATCH / "native"
PREP = PARENT / "u04-u07-preparation-01"
MANIFEST = PREP / "commands/seal-01/case-manifest.json"
MANIFEST_SHA = "b5a7afc5acdb24d6726795cc2876542589b78cb97a0a4f49a55dd711ac8af6cd"
SELECTED = ("U04-cash-19", "U04-cash-20", "U05-partial-one-lot",
    "U06-quota-grace-daily", "U07-main-cancel-remainder")
WHEEL_SHA = "7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c"
_entry_name = os.environ.get("Q121_U04_U07_ENTRY", "entry.json")
if not re.fullmatch(r"entry(?:-revision-[0-9]{2})?\.json", _entry_name):
    raise ValueError("named create-only entry required")
ENTRY = LANE / _entry_name


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n");stream.flush();os.fsync(stream.fileno())


def verify(pins):
    for name, expected in pins.items():
        path = ROOT / name
        if path.is_symlink() or path.resolve() != path or digest(path) != expected:
            raise ValueError("source/evidence pin differs: " + name)


def allocated(root):
    return sum(p.stat().st_blocks * 512 for p in root.rglob("*") if p.is_file())


def resources(*, forecast=0):
    info = os.statvfs(PARENT)
    ram = next(int(s.split()[1]) * 1024 for s in Path("/proc/meminfo").read_text().splitlines()
        if s.startswith("MemAvailable:"))
    scratch = allocated(SCRATCH) if SCRATCH.exists() else 0
    retained = allocated(LANE) - scratch if LANE.exists() else 0
    phase = allocated(PARENT) - scratch
    seconds = sum(json.loads(p.read_text())["seconds"] for p in (LANE / "commands").glob("*/receipt.json"))
    if (info.f_bavail * info.f_frsize < 5 * 1024**3 + 64 * 1024**2 or info.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 64 * 1024**2
            or retained + forecast > 3 * 1024**2 or phase + forecast > 128 * 1024**2
            or seconds > 1200):
        raise ValueError("five-case resource admission failed")
    return dict(free_bytes=info.f_bavail * info.f_frsize, free_inodes=info.f_favail,
        available_ram=ram, scratch_bytes=scratch, incremental_retained_bytes=retained,
        phase_path_accounted_bytes=phase, charged_command_seconds=seconds)


def read_entry(path):
    entry = json.loads(path.read_text())
    if "previous_entry" in entry:
        previous = LANE / entry["previous_entry"]
        if previous.parent != LANE or digest(previous) != entry["previous_entry_sha256"]:
            raise ValueError("source-revision parent custody differs")
        parent = read_entry(previous)
        parent["source_pins"] = parent["source_pins"] | entry["source_pin_updates"]
        entry = parent | {"source_revision": path.name,
            "cold_only_revision": entry.get("cold_only_revision", parent.get("cold_only_revision", False)),
            "financial_packet_pins": entry.get("financial_packet_pins", parent.get("financial_packet_pins", {}))}
    return entry


def load_entry():
    entry = read_entry(ENTRY)
    if (entry["selected"] != list(SELECTED) or entry["maximum_calls"] != 5
            or entry["owner_approved"] is not True or entry["manifest_sha256"] != MANIFEST_SHA
            or digest(MANIFEST) != MANIFEST_SHA):
        raise ValueError("exact owner grant and sealed manifest required")
    verify(entry["source_pins"])
    verify(entry.get("financial_packet_pins", {}))
    return entry


def revision(previous, expected_sha, reason, *, cold_only=False):
    path = LANE / previous
    if path.parent != LANE or digest(path) != expected_sha or ENTRY.exists():
        raise ValueError("create-only source revision and exact prior entry required")
    if not cold_only and list((LANE / "native-session-intents").glob("*.json")):
        raise ValueError("this helper cannot re-admit after any financial call")
    old = read_entry(path)["source_pins"]
    current = {n: digest(ROOT / n) for n in old}
    for p in (ROOT / "tools/q121_runtime/pilot164").glob("*.py"):
        current[str(p.relative_to(ROOT))] = digest(p)
    for p in (ROOT / "tests/tools").glob("*u04_u07*.py"):
        current[str(p.relative_to(ROOT))] = digest(p)
    updates = {n: h for n, h in current.items() if h != old.get(n)}
    allowed = ("tools/q121_runtime/pilot164/", "tests/tools/test_u04_u07_", "tests/tools/u04_u07_literal.py")
    if not updates or any(not n.startswith(allowed) for n in updates):
        raise ValueError("only pre-finance research harness/fixture revisions permitted")
    protected = {}
    if cold_only:
        for folder in (LANE / "native-session-intents", LANE / "blobs"):
            protected.update({str(p.relative_to(ROOT)): digest(p) for p in folder.rglob("*") if p.is_file()})
        for folder in (LANE / "commands").glob("case-*"):
            protected.update({str(p.relative_to(ROOT)): digest(p) for p in folder.rglob("*") if p.is_file()})
    save(ENTRY, dict(previous_entry=previous, previous_entry_sha256=expected_sha,
        source_pin_updates=updates, reason=reason, finance_calls=0, cold_only_revision=cold_only,
        financial_packet_pins=protected, previous_failures_retained=True))


def cases(*, selected=SELECTED):
    from quantbt.contracts._shared import canonical_json
    from ..request164.preflight import all_cases, validate_case
    from ..campaign164_store import BlobStore
    manifest = json.loads(MANIFEST.read_text())
    verify(manifest["source_pins"])
    store = BlobStore(MANIFEST.parent / "blobs")
    result = {}
    for case, row in zip(all_cases(), manifest["cases"], strict=True):
        envelope = validate_case(case)
        if (case.key != row["key"] or canonical_json(envelope).encode() != store.get(row["request_ref"])
                or case.expected_json.encode() != store.get(row["expected_ref"])):
            raise ValueError("prepared input/expectation differs")
        if case.key in selected:
            result[case.key] = (case, envelope, row)
    if tuple(result) != selected:
        raise ValueError("fixed first tranche roster differs")
    return result


def init():
    started = time.monotonic()
    if LANE.exists():
        raise ValueError("new admission root already exists")
    LANE.mkdir()
    old = {str(p.relative_to(ROOT)): digest(p) for p in PARENT.rglob("*")
        if p.is_file() and LANE not in p.parents}
    save(LANE / "historical-pins.json", old)
    roots = (ROOT / "src", ROOT / "tools/q121_runtime", ROOT / "tests/tools")
    pins = {str(p.relative_to(ROOT)): digest(p) for root in roots for p in root.rglob("*.py")}
    prep = json.loads((PREP / "execution-entry-01.json").read_text())
    verify(prep["source_pins"])
    build = json.loads((PARENT / "native-candidate-pending-dust.json").read_text())["build_receipt"]
    rust_pins = json.loads((ROOT / build).with_name("rust-pins.json").read_text());verify(rust_pins)
    pins.update(rust_pins)
    pins["docs/upgrades/q121-16-4/U04_U07_NATIVE_ADMISSION.md"] = digest(
        ROOT / "docs/upgrades/q121-16-4/U04_U07_NATIVE_ADMISSION.md")
    save(ENTRY, dict(schema="q121164.u04_u07.native_entry.v1", owner_approved=True,
        maximum_calls=5, selected=SELECTED, manifest_sha256=MANIFEST_SHA, source_pins=pins,
        historical_pins_sha256=digest(LANE / "historical-pins.json"), historical_files=len(old),
        scratch_inventory=[str(SCRATCH.relative_to(ROOT))], source_build=build,
        prepared_source_pins_sha256=digest(PREP / "execution-entry-01.json"),
        intent_count_before=57, native_builds_authorized=0, phase="Q121-16.4"))
    save(LANE / "entry-resources.json", resources())
    save(LANE / "entry-timing.json", dict(seconds=time.monotonic() - started, native_calls=0))


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 5 and sys.argv[1] in ("revision", "cold-revision"):
        revision(sys.argv[2], sys.argv[3], sys.argv[4], cold_only=sys.argv[1] == "cold-revision")
    else:
        init()
