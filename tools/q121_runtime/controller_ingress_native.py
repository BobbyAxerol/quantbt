"""Admitted offline FFI repair qualification; no Python financial execution."""
import json
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base, TOOLCHAIN, LIBPYTHON

ORDER = ("pure", "rust-ffi", "native-build", "stage", "surface", "architecture")
TESTS = ("tests/tools/test_controller_ingress_native.py",)
BUILD_LANE = ".maturin/q121-16-6/attempt-001/controller-ingress-native-01"


class Context(Base):
    @property
    def lane(self):
        return self.root / BUILD_LANE

    @property
    def tests(self):
        return TESTS

    def command(self, name):
        if name not in ORDER:
            raise ValueError("unregistered ingress qualification command")
        if name in {"rust-ffi", "native-build", "architecture"}:
            return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.controller_ingress_native", "worker", name]


def resources(context, *, entry=False):
    fs = __import__("os").statvfs(context.root)
    scratch, retained = q.scratch_bytes(context.lane/"scratch"), q.retained_bytes(context.lane)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    forecast = (max(0, 4*1024**3-scratch) + max(0, 32*1024**2-retained)) if entry else 0
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+forecast or fs.f_favail < 10000 or ram < 512*1024**2
            or scratch > 4*1024**3 or retained > 32*1024**2):
        raise ValueError("INGRESS_NATIVE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def verify(context):
    seal = json.loads((context.lane/"seal.json").read_bytes())
    if seal["commands"] != {n:context.command(n) for n in ORDER}:
        raise ValueError("ingress command roster drift")
    for name, sha in seal["pins"].items():
        path = context.root/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("ingress source/evidence drift: " + name)
    for name, sha in seal["absolute_pins"].items():
        if q.digest(Path(name)) != sha:
            raise ValueError("ingress toolchain drift: " + name)
    return seal


def spent(context, *, permit_failure=False):
    seconds = 0.0
    for path in (context.lane/"commands").glob("*/entry.json"):
        receipt = path.with_name("receipt.json")
        if not receipt.is_file():
            raise ValueError("nonterminal ingress command; no implicit retry")
        value = json.loads(receipt.read_bytes())
        if not permit_failure and value["status"] != "PASS":
            raise ValueError("ingress failure retained; diagnosed successor required")
        seconds += value["wall_seconds"]
    return seconds


def available(context):
    seal = verify(context)
    return min(900, 1800-spent(context)-60, seal["deadline"]-time.time()-60)


def seal(context):
    if context.lane.exists():
        raise ValueError("fresh ingress qualification lane required")
    subprocess.run(["git", "check-ignore", "-q", BUILD_LANE], cwd=context.root, check=True)
    paths = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "pyproject.toml", "contracts/module_ownership.json",
        "docs/upgrades/q121-16/CONTROLLER_INGRESS_DIAGNOSIS.md"], cwd=context.root).decode().split("\0")
    pins = {n:q.digest(context.root/n) for n in paths if n and (context.root/n).is_file()}
    previous = context.root/".maturin/q121-16-6/attempt-001/completion-controls-04"
    for path in previous.rglob("*"):
        if path.is_file() and not path.is_relative_to(previous/"scratch"):
            pins[str(path.relative_to(context.root))] = q.digest(path)
    library = context.root/".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so"
    absolute = {str(p):q.digest(p) for p in (TOOLCHAIN/"cargo", TOOLCHAIN/"rustc", TOOLCHAIN/"rustdoc",
                LIBPYTHON, Path(context.python).resolve(), library)}
    before = resources(context, entry=True)
    start = time.time()
    context.lane.mkdir(parents=True)
    q.save(context.lane/"seal.json", dict(schema="quantbt.controller_ingress.native.v1",
        start=start, deadline=start+2700, pins=pins, absolute_pins=absolute,
        commands={n:context.command(n) for n in ORDER}, tests=TESTS, resources=before,
        bootstrap_library=dict(path=str(library), sha256=q.digest(library)),
        reused_engine_dependent_tests=683, reused_not_fresh=True,
        reuse_reason="all engine/dependent Rust source unchanged; new guards live in FFI crate",
        prior_controls_status="FAIL_INGRESS_RETAINED_NO_ACCOUNT_CREATED",
        prior_cost_seconds=sum(json.loads(p.read_bytes())["wall_seconds"]
            for i in range(1,5) for p in (context.root/f".maturin/q121-16-6/attempt-001/completion-controls-{i:02d}/commands").glob("*/receipt.json")),
        limits=dict(wall_seconds=2700, command_seconds=1800, command_max_seconds=900,
                    rss_bytes=2*1024**3, scratch_bytes=4*1024**3, retained_bytes=32*1024**2),
        cleanup_inventory=[str(p.relative_to(context.root)) for p in context.roots],
        python_financial_calls_authorized=0))
    return dict(status="SEALED_NATIVE_INGRESS_QUALIFICATION", resources=before, pins=len(pins))


def configure():
    from .controller_native import run
    run.ORDER, run.WITNESSES = ORDER, ()
    run.verify, run.resources, run.spent, run.available_seconds = verify, resources, spent, available
    return run


def worker(context, name):
    verify(context)
    if name == "pure":
        from .packet_native.worker import pure
        return pure(context)
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.lane/"commands/native-build/receipt.json", receipt_path=context.candidate,
            target=context.roots[2], wheel_directory=context.wheels, require_output_seal=True,
            python=context.python, scope="CONTROLLER_SOURCE_INGRESS_QUALIFIED_NOT_ACCOUNTING_PASS")
        return 0
    if name == "surface":
        from .controller_native.worker import surface
        return surface(context)
    raise ValueError("unknown ingress worker")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker":
        raise SystemExit(worker(context, sys.argv[2]))
    value = seal(context) if sys.argv[1] == "seal" else configure().run(sys.argv[1], context)
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"] == "FAIL_RETAINED")
