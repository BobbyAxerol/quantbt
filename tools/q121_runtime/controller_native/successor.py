"""Fixed zero-account successor; no Rust/build command is present."""
import json
import os
from pathlib import Path
import subprocess
import time

from .. import qualify as q
from .context import Context as Original, DEADLINE as ORIGINAL_DEADLINE

START = 1794663117
DEADLINE = min(START + 1200, ORIGINAL_DEADLINE)
ORDER = ("pure", "stage", "surface", "architecture")
TESTS = (*Original().tests, "tests/tools/test_controller_native_bootstrap.py")
INVALIDATIONS = frozenset(("tools/q121_runtime/controller_native/worker.py", "tools/q121_runtime/controller_native/cleanup.py"))


class Context(Original):
    @property
    def lane(self):
        return self.root / ".maturin/q121-16-6/attempt-001/controller-native-02"

    @property
    def prior(self):
        return Original(self.root).lane

    @property
    def wheels(self):
        return self.prior / "wheels"

    @property
    def tests(self):
        return TESTS

    def command(self, name):
        if name not in ORDER:
            raise ValueError("unregistered successor command")
        if name == "architecture":
            return [self.python, "-B", "tools/check_module_architecture.py"]
        return [self.python, "-B", "-m", "tools.q121_runtime.controller_native.successor_worker", name]


def resources(context, *, entry=False):
    fs = os.statvfs(context.root)
    scratch = q.scratch_bytes(context.lane / "scratch")
    retained = q.retained_bytes(context.lane)
    prior_retained = q.retained_bytes(context.prior)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    floor = 5 * 1024**3 + (max(0, 64 * 1024**2 - scratch) + max(0, 8 * 1024**2 - retained) if entry else 0)
    if (fs.f_bavail * fs.f_frsize < floor or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 64 * 1024**2 or retained > 8 * 1024**2 or retained + prior_retained > 32 * 1024**2):
        raise ValueError("SUCCESSOR_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available_bytes=ram,
                scratch_bytes=scratch, retained_bytes=retained, combined_retained_bytes=retained + prior_retained)


def spent(context, *, permit_failure=False):
    seconds = 10.0
    for entry in (context.lane / "commands").glob("*/entry.json"):
        path = entry.with_name("receipt.json")
        if not path.is_file():
            raise ValueError("nonterminal successor intent")
        value = json.loads(path.read_bytes())
        seconds += value["wall_seconds"]
        if value["status"] != "PASS" and not permit_failure:
            raise ValueError("failure retained: no successor retry")
    return seconds


def verify(context):
    seal = json.loads((context.lane / "seal.json").read_bytes())
    if seal["start"] != START or seal["deadline"] != DEADLINE:
        raise ValueError("successor grant mismatch")
    for name, sha in seal["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("successor source/input changed: " + name)
    for name, sha in seal["absolute_pins"].items():
        if q.digest(Path(name)) != sha:
            raise ValueError("successor library/toolchain changed: " + name)
    if seal["commands"] != {n: context.command(n) for n in ORDER}:
        raise ValueError("successor command mismatch")
    return seal


def seal():
    context = Context()
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired successor required")
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))], cwd=context.root, check=True)
    prior = json.loads((context.prior / "seal.json").read_bytes())
    changed = {n for n, h in prior["pins"].items() if q.digest(context.root / n) != h}
    if changed != INVALIDATIONS:
        raise ValueError("exact approved harness invalidations required: " + repr(changed))
    receipts = {n: json.loads((context.prior / "commands" / n / "receipt.json").read_bytes())
                for n in ("pure", "rust-engine", "rust-dependents", "rust-ffi", "native-build", "stage", "surface")}
    if any(v["status"] != ("FAIL_RETAINED" if n == "surface" else "PASS") for n, v in receipts.items()):
        raise ValueError("predecessor dispositions changed")
    files = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "tools/q121_runtime/controller_native", *TESTS,
        "docs/upgrades/q121-16/PACKET_B_CONTROLLER_BOOTSTRAP_SUCCESSOR_PROPOSAL.md"], cwd=context.root).decode().split("\0")
    pins = {n: q.digest(context.root / n) for n in set(prior["pins"]) | set(filter(None, files))}
    for path in context.prior.rglob("*"):
        if path.is_file():
            pins[str(path.relative_to(context.root))] = q.digest(path)
    library = context.root / ".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so"
    if library.resolve(strict=True) != library or library.is_symlink():
        raise ValueError("canonical llvmlite library required")
    absolute = {**prior["absolute_pins"], str(library): q.digest(library)}
    cleanup = json.loads((context.prior / "cleanup/receipt.json").read_bytes())
    prior_debit = 30 + sum(json.loads(p.read_bytes())["wall_seconds"]
        for p in (context.prior / "commands").glob("*/receipt.json")) + cleanup["wall_seconds"]
    context.lane.mkdir(parents=True, exist_ok=False)
    q.save(context.lane / "seal.json", dict(schema="quantbt.controller.bootstrap_successor.v1", start=START,
        deadline=DEADLINE, owner_approved=True, prior_debit_seconds=prior_debit, pins=pins, absolute_pins=absolute,
        invalidations=sorted(changed), bootstrap_library=dict(path=str(library), sha256=q.digest(library)),
        commands={n: context.command(n) for n in ORDER}, tests=list(TESTS), resources=resources(context, entry=True)))
    verify(context)
    return dict(status="SEALED_SUCCESSOR_NOT_EXECUTED", pins=len(pins), prior_debit_seconds=prior_debit)


if __name__ == "__main__":
    print(json.dumps(seal(), sort_keys=True))
