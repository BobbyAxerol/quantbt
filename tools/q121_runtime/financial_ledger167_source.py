"""Bounded source gates and retained-ledger reduction; no financial execution."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import lineage167_source, qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .final166_visual_lane import verify

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / ".maturin/q121-16-7/attempt-001"
ORDER = ("pure", "architecture", "cold-reduce")
TESTS = (*lineage167_source.TESTS, "tests/q12116/test_work_counter_reducer.py",
         "tests/q12116/test_financial_work_ledger.py")
ADMISSION = "docs/upgrades/q121-16/FINANCIAL_WORK_LEDGER_SOURCE_ADMISSION.md"
DEADLINE = datetime(2026, 11, 15, 9, 23, 41, tzinfo=timezone.utc).timestamp()
PROTECTED = (BASE / "financial-lineage-public-02", BASE / "financial-lineage-completion-01")
BUILD = BASE / "native-work-public-01"
WHEEL_SHA256 = "e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903"


class Context(Base):
    @property
    def lane(self): return BASE / "financial-ledger-source-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER

    def command(self, name):
        if name not in ORDER: raise ValueError("registered ledger source command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.financial_ledger167_source", "worker", name]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(RAYON_NUM_THREADS="1", BLIS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", OMP_THREAD_LIMIT="1")
        return env

    def rss_limit(self, _): return 512 * 1024**2


def spent(context, *, permit_failure=False):
    seconds = 0.0
    for entry in (context.lane / "commands").glob("*/entry.json"):
        receipt = entry.with_name("receipt.json")
        if not receipt.is_file(): raise ValueError("nonterminal ledger command; no implicit retry")
        row = json.loads(receipt.read_bytes())
        wall = row["wall_seconds"]
        if type(wall) not in (int, float) or not 0 <= wall < float("inf"):
            raise ValueError("invalid ledger command debit")
        if not permit_failure and (row["status"] != "PASS" or row["source_unchanged"] is not True):
            raise ValueError("ledger failure retained; stop before another command")
        seconds += wall
    return seconds


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane)
    forecast = max(0, 64 * 1024**2 - scratch) + max(0, 16 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 64 * 1024**2 or retained > 16 * 1024**2):
        raise ValueError("FINANCIAL_LEDGER_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained,
                new_forecast_bytes=forecast)


def seal(context, *, writers_done=False):
    if writers_done is not True: raise ValueError("all writers must finish before sealing")
    if context.lane.exists() or context.lane.is_symlink() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired ledger source lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"],
        cwd=ROOT).decode().split("\0")
    paths = {ROOT / name for name in names if name and (ROOT / name).is_file()}
    for folder in (*PROTECTED, BUILD / "commands/native-build", BUILD / "wheels"):
        if not folder.is_dir(): raise ValueError("retained evidence directory required: " + str(folder))
        paths.update(p for p in folder.rglob("*") if p.is_file() and not p.is_relative_to(folder / "scratch"))
    paths.add(BUILD / "seal.json")
    if any(path.is_symlink() for path in paths): raise ValueError("symlink source/evidence rejected")
    pins = {str(path.relative_to(ROOT)): q.digest(path) for path in sorted(paths)}
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    required = (*TESTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
                "tools/q121_runtime/financial_ledger167_cold.py", "src/quantbt/optimization/financial_work_ledger.py")
    if not all(name in pins for name in required): raise ValueError("complete writer output and test roster required")
    receipt = BUILD / "commands/native-build/receipt.json"
    build = json.loads(receipt.read_bytes())
    wheels = list((BUILD / "wheels").glob("*.whl"))
    if (build["status"] != "PASS" or build["source_unchanged"] is not True or build["exit_code"] != 0
            or q.digest(receipt.with_name("command.log")) != build["log_sha256"]
            or q.digest(receipt.with_name("rust-pins.json")) != build["rust_pins_sha256"]
            or len(wheels) != 1 or q.digest(wheels[0]) != WHEEL_SHA256
            or build["output_wheels"] != {str(wheels[0].relative_to(ROOT)): WHEEL_SHA256}):
        raise ValueError("exact retained PASS build and e18239 wheel proof required")
    prior = {str(folder.relative_to(ROOT)): sum(json.loads(p.read_bytes())["wall_seconds"]
             for p in (folder / "commands").glob("*/receipt.json")) for folder in PROTECTED}
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True, exist_ok=False)
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.financial_ledger_source.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T08:23:41Z", all_main_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        limits=dict(command_seconds=600, command_max_seconds=180, rss_bytes=512 * 1024**2,
                    scratch_bytes=64 * 1024**2, retained_bytes=16 * 1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        protected_previous_command_seconds=prior, protected_build_command_seconds=build["wall_seconds"],
        prior_costs_recharged=False, financial_invocations=0, optimizer_proposals=0,
        native_build_authorized=False, original_source_clock_qualified=False, whole_phase_qualified=False))
    verify(context)
    return dict(status="SEALED_FINANCIAL_LEDGER_SOURCE", pins=len(pins), resources=before)


def worker(context, name):
    context.command(name)
    verify(context)
    if name == "pure": return lineage167_source.worker(context, "pure")
    if name != "cold-reduce": raise ValueError("registered ledger worker required")
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary, execution_name
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    isolated_packages(ROOT)
    class Boundary(SourceExecutionBoundary):
        def find_spec(self, fullname, path=None, target=None):
            return None if fullname.startswith("quantbt.optimization.") else super().find_spec(fullname, path, target)

        def verify_loaded(self):
            for module_name, module in tuple(sys.modules.items()):
                if (execution_name(module_name) and not module_name.startswith("quantbt.optimization.")
                        and getattr(module, "__file__", None)):
                    raise ValueError("unexpected cold ledger execution import: " + module_name)
    native, execution = NoNative(), Boundary()
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    try:
        from .financial_ledger167_cold import run
        result = run(context)
        verify(context)
        if not result["status"].startswith("PASS"): raise ValueError("cold ledger reduction did not pass")
        return 0
    finally:
        execution.verify_loaded()
        q.save(context.lane / "commands" / name / "boundary.json",
               dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        if native.denied or execution.denied or IO_DENIALS: raise ValueError("cold ledger source boundary violated")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif sys.argv[1] == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 30, verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
