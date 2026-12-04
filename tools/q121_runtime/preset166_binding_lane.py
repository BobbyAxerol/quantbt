"""Read-only historical route binding; no execution, Figures or installed claim."""
from datetime import datetime, timezone
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / ".maturin/q121-16-6/attempt-001"
HISTORY = ROOT / ".maturin/q121-15/attempt-001/public-final-source-v5"
REVISION = "00b3c5f92c8f8fb5ddf8be6becb1af3b0dd16dd5"
ORDER = ("pure", "proof", "architecture")
TEST_FILE = "tests/q12116/test_preset166_binding.py"
TESTS = tuple(TEST_FILE + "::" + name for name in (
    "test_handbuilt_binding_runs_real_ast_checks_and_marks_changed_apf",
    "test_current_fixed_hash_dependency_roster_and_ast_drift_are_refused",
    "test_exact_runner_phase_extension", "test_runner_rejects_other_edits"))
PREVIOUS = BASE / "preset166-binding-source-01"
DEADLINE = datetime(2026, 11, 15, 4, 5, 35, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self): return BASE / "preset166-binding-source-02"

    @property
    def tests(self): return TESTS

    @property
    def order(self): return ORDER

    @property
    def mode(self): return "source"

    def command(self, name):
        if name not in ORDER: raise ValueError("registered route binding command required")
        base = [self.python, "-B"]
        return base + ["tools/check_module_architecture.py"] if name == "architecture" else base + [
            "-m", "tools.q121_runtime.preset166_binding_lane", "worker", name]

    def rss_limit(self, _): return 512 * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    folders = tuple(BASE.glob("preset166-binding-source-*"))
    scratch = sum(allocated(p / "scratch") for p in folders)
    retained = sum(q.retained_bytes(p) for p in folders)
    phase = sum(q.retained_bytes(p) for p in BASE.iterdir() if p.is_dir())
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + (16 * 1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512 * 1024**2 or scratch > 64 * 1024**2
            or retained > 8 * 1024**2 or phase + (8 * 1024**2 if entry else 0) > 512 * 1024**2):
        raise ValueError("PRESET166_BINDING_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained,
                phase_retained_bytes=phase)


def reuse():
    original = json.loads((PREVIOUS / "seal.json").read_bytes())
    changed = {"tools/q121_runtime/preset166_binding.py": "binding-before.py",
               TEST_FILE: "tests-before.py", "tools/q121_runtime/preset166_binding_lane.py": "lane-before.py"}
    for name, expected in original["pins"].items():
        path = PREVIOUS / changed[name] if name in changed else ROOT / name
        if q.digest(path) != expected: raise ValueError("original binding custody drift: " + name)
    dump = lambda tree: ast.dump(tree, include_attributes=False)
    old = ast.parse((PREVIOUS / "binding-before.py").read_bytes())
    new = ast.parse((ROOT / "tools/q121_runtime/preset166_binding.py").read_bytes())
    additions = [n for n in new.body if isinstance(n, ast.FunctionDef) and n.name == "check_runner_delta"]
    if len(additions) != 1: raise ValueError("one exact runner checker addition required")
    new.body.remove(additions[0])
    binding = next(n for n in new.body if isinstance(n, ast.FunctionDef) and n.name == "bind_sources")
    table = next(n.value for n in binding.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "checks" for t in n.targets))
    indexes = [i for i, key in enumerate(table.keys) if isinstance(key, ast.Constant)
               and key.value == "tools/q121_runtime/pytest_runner.py"]
    if len(indexes) != 1 or dump(table.values[indexes[0]]) != dump(ast.Name(id="check_runner_delta", ctx=ast.Load())):
        raise ValueError("one exact runner dispatch addition required")
    del table.keys[indexes[0]], table.values[indexes[0]]
    if dump(old) != dump(new): raise ValueError("other binding functions changed; old node reuse refused")
    old = ast.parse((PREVIOUS / "tests-before.py").read_bytes())
    new = ast.parse((ROOT / TEST_FILE).read_bytes())
    names = {"runner", "test_exact_runner_phase_extension", "test_runner_rejects_other_edits"}
    added = [n for n in new.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in added} != names or len(added) != 3: raise ValueError("exact new runner tests required")
    new.body = [n for n in new.body if n not in added]
    fixture = next(n for n in new.body if isinstance(n, ast.FunctionDef) and n.name == "source_bundle")
    expected = ast.parse("old['tools/q121_runtime/pytest_runner.py'], current['tools/q121_runtime/pytest_runner.py'] = runner()").body[0]
    additions = [n for n in fixture.body if dump(n) == dump(expected)]
    if len(additions) != 1: raise ValueError("exact impacted fixture addition required")
    fixture.body.remove(additions[0])
    if dump(old) != dump(new): raise ValueError("other original test body/helper changed; reuse refused")
    result = json.loads((PREVIOUS / "commands/pure/test-results.json").read_bytes())
    if result["exit_code"] or result["nonpass"] or result["collection_errors"] or len(result["collected"]) != 41:
        raise ValueError("original41nodePASS required")
    impacted = TESTS[:2]
    kept = [n for n in result["collected"] if not any(n == p or n.startswith(p + "[") for p in impacted)]
    cleanup = json.loads((PREVIOUS / "cleanup/receipt.json").read_bytes())
    if len(kept) != 35 or cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("exact35unchangednodes and old host cleanup required")
    prior = cleanup["wall_seconds"] + sum(json.loads(p.read_bytes())["wall_seconds"]
        for p in PREVIOUS.glob("commands/*/receipt.json"))
    return dict(reused_node_ids=kept, original_passed_nodes=41, impacted_nodes=6,
                prior_command_seconds=prior, original_binding_failure_retained=True)


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired route binding lane required")
    rendered = BASE / "preset166-runtime-02"
    if json.loads((rendered / "result.json").read_bytes())["status"] != "PASS_FOUR_REMAINING_PRESET_COLD_VIEWS_AND_EXPORTS":
        raise ValueError("complete remaining preset render required")
    if json.loads((rendered / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("remaining preset runtime host cleanup required")
    from .preset166_binding import HISTORICAL_FILES
    original = json.loads((HISTORY / "source-pins.json").read_bytes())
    goldens = {}
    for name in HISTORICAL_FILES:
        raw = subprocess.check_output(["git", "show", REVISION + ":" + name], cwd=ROOT)
        import hashlib
        if hashlib.sha256(raw).hexdigest() != original[name]:
            raise ValueError("historical Git golden is not the V5 witnessed source: " + name)
        goldens[name] = raw.decode("utf-8")
    reused = reuse()
    before = resources(context, entry=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/PRESET_ROUTE_BINDING_REGISTRATION.md",
        "docs/upgrades/q121-16/PRESET_BINDING_RUNNER_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    for name in ("receipt.json", "source-pins.json", "command.log", "junit.xml"):
        path = HISTORY / name; pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in rendered.rglob("*"):
        if path.is_file() and not path.is_relative_to(rendered / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "goldens.json", goldens)
    pins[str((context.lane / "goldens.json").relative_to(ROOT))] = q.digest(context.lane / "goldens.json")
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121166.route_binding_source.v1",
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T03:35:35Z", pins=pins,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, resources=before,
        limits=dict(command_seconds=300, rss_bytes=512 * 1024**2, scratch_bytes=64 * 1024**2,
                    retained_bytes=8 * 1024**2, phase_retained_bytes=512 * 1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        figures=0, financial_invocations=0, installed_proof=False))
    q.save(context.lane / "reuse.json", reused)
    return dict(status="SEALED_PRESET_ROUTE_BINDING_SOURCE", pins=len(pins), goldens=len(goldens))


def worker(context, name):
    verify(context)
    from .domains166_worker import setup
    native, execution, denied = setup(context)
    try:
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        from .preset166_binding import verify as binding
        value = binding(context.root, historical_sources=json.loads((context.lane / "goldens.json").read_bytes()))
        q.save(context.lane / "result.json", value)
        print(json.dumps(value, sort_keys=True), flush=True)
        return 0
    finally:
        sys.setprofile(None)
        from .packet_a_source import IO_DENIALS
        execution.verify_loaded()
        mpl = any(n == "matplotlib" or n.startswith("matplotlib.") for n in sys.modules)
        q.save(context.lane / "commands" / name / "boundary.json", dict(native=native.denied,
            execution=execution.denied, execution_calls=denied, io=IO_DENIALS, matplotlib_imported=mpl))
        if native.denied or execution.denied or denied or IO_DENIALS or mpl:
            raise ValueError("route binding crossed source-only boundary")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(120, 300 - spent(c) - 60
                                               - json.loads((c.lane / "reuse.json").read_bytes())["prior_command_seconds"],
                                               verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
