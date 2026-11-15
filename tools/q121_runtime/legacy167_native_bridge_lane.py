"""Registered source/cold native-work consumption; no native or account calls."""
from datetime import datetime, timezone
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from . import qualify as q
from .legacy_bridge167_source import Context as Base, TESTS as PRIOR_TESTS
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure", "architecture")
TESTS = (*PRIOR_TESTS, "tests/q12116/test_legacy_native_work.py",
    "tests/q12116/test_legacy_native_bridge.py", "tests/q12116/test_legacy167_native_bridge_lane.py")
TEST_IMPORTS = ("tests/q12116/__init__.py",)
ADMISSION = "docs/upgrades/q121-16/LEGACY_NATIVE_BRIDGE_ADMISSION.md"
PREIMAGES = ROOT / ".maturin/q121-16-7/attempt-001/legacy-native-bridge-preimages-01"
SOURCE = {"legacy_work_capture.py": "b137d26b5ed746edd2392d6c57872f32ad5c3def6cb831e71fa7121998366cfa",
    "native_vectorized.py": "1ae7e14a7a66e31cab362be8cc8ecd9c1ea12db7450ad3918b68a64231dfe22e"}
DEADLINE = datetime(2026, 11, 15, 19, 35, tzinfo=timezone.utc).timestamp()


def python_dependencies():
    pins, versions, pending = {}, {}, ["numpy", "pytest", "numba", "pandas"]
    while pending:
        name = canonicalize_name(pending.pop())
        if name in versions: continue
        dist = distribution(name)
        if not dist.files: raise ValueError("qualification dependency requires a file manifest: " + name)
        versions[name] = dist.version
        for entry in dist.files:
            if "__pycache__" in entry.parts or entry.suffix == ".pyc": continue
            path = dist.locate_file(entry).resolve(strict=True)
            if path.is_file(): pins[str(path)] = q.digest(path)
        for value in dist.requires or ():
            requirement = Requirement(value)
            if requirement.marker is not None and not requirement.marker.evaluate({"extra": ""}): continue
            dependency = distribution(requirement.name)
            if requirement.url or dependency.version not in requirement.specifier:
                raise ValueError("qualification dependency does not meet its declared requirement")
            pending.append(requirement.name)
    return dict(pins=pins, versions=versions)


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/legacy-native-bridge-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered source/cold bridge command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.legacy167_native_bridge_lane", "worker", name]
    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env["PYTHONPYCACHEPREFIX"] = str(self.roots[2] / "pycache")
        return env


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch = allocated(context.lane / "scratch")
    retained = q.retained_bytes(context.lane) + allocated(PREIMAGES)
    forecast = max(0, 64 * 1024**2 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 64 * 1024**2 or retained > 32 * 1024**2):
        raise ValueError("LEGACY_NATIVE_BRIDGE_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired bridge lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, *TEST_IMPORTS, ADMISSION,
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    if not all(n in pins for n in (*TESTS, *TEST_IMPORTS, ADMISSION)):
        raise ValueError("complete bridge source/test roster required")
    for name, expected in SOURCE.items():
        path = PREIMAGES / name
        if path.is_symlink() or q.digest(path) != expected: raise ValueError("bridge preimage changed")
        pins[str(path.relative_to(ROOT))] = expected
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    dependencies = python_dependencies()
    pins.update(dependencies["pins"])
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.legacy_native_bridge_source.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T17:35:00Z", all_writers_done=True, resources=before,
        python_dependencies=dependencies["versions"],
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(command_seconds=600, per_command_seconds=180, rss_bytes=512 * 1024**2,
            scratch_bytes=64 * 1024**2, retained_bytes=32 * 1024**2),
        financial_invocations=0, optimizer_proposals=0, native_calls=0, builds=0,
        exact_wheel_qualified=False, whole_phase_qualified=False))
    return dict(status="SEALED_LEGACY_NATIVE_BRIDGE_SOURCE_COLD", pins=len(pins), resources=before)


def worker(context, name):
    verify(context)
    entry = context.lane / "commands" / name / "entry.json"
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name != "pure" or not entry.is_file() or entry.with_name("receipt.json").exists() or time.time() >= DEADLINE
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live source/cold bridge admission required")
    from .lineage167_source import worker as pure_worker
    return pure_worker(context, name)


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
