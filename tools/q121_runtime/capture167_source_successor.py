"""Qualified prepared delegate boundary and cold fixture metadata continuation."""
import json
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import capture167_source as original
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent

ROOT, BASE, ORDER, DEADLINE = original.ROOT, original.BASE, original.ORDER, original.DEADLINE
PREVIOUS = BASE / "capture-source-01"
TESTS = ("tests/q12116/test_work_capture_wiring.py",)
CHANGED = {"src/quantbt/walkforward.py", "src/quantbt/strategies/wfo_prepared.py", *TESTS}


class Context(original.Context):
    @property
    def lane(self): return BASE / "capture-source-02"

    @property
    def tests(self): return TESTS

    @property
    def roots(self):
        names = ("cargo", "ffi-tests", "import", "pytest")
        return tuple(root / "scratch" / name for root in (self.lane, PREVIOUS) for name in names)

    def command(self, name):
        if name not in ORDER:
            raise ValueError("registered actual-work source successor command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.capture167_source_successor", "worker", name]


def reuse():
    old = json.loads((PREVIOUS / "seal.json").read_bytes())
    for name, expected in old["pins"].items():
        if name not in CHANGED and q.digest(ROOT / name) != expected:
            raise ValueError("unaffected actual-work source dependency changed: " + name)
    test = PREVIOUS / "wiring-before.py"
    if q.digest(test) != old["pins"][TESTS[0]]:
        raise ValueError("original failed wiring test preimage custody mismatch")
    receipt = json.loads((PREVIOUS / "commands/pure/receipt.json").read_bytes())
    if (receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"]
            or q.digest(PREVIOUS / "commands/pure/command.log") != receipt["log_sha256"]):
        raise ValueError("original source FAIL custody required")
    tests = json.loads((PREVIOUS / "commands/pure/test-results.json").read_bytes())
    passed = {row["nodeid"] for row in tests["reports"] if row["when"] == "call" and row["outcome"] == "passed"}
    if len(passed) != 158 or len(tests["collected"]) != 164 or tests["collection_errors"]:
        raise ValueError("original 158 PASS / one fixture FAIL source roster required")
    reused = [node for node in tests["collected"] if node in passed and not node.startswith(TESTS[0] + "::")]
    if any(not node.startswith(("tests/q12116/test_work_capture.py::", "tests/q12116/test_work_telemetry.py::"))
           for node in reused):
        raise ValueError("only unchanged foundation/reducer nodes can be reused")
    return dict(reused_node_ids=reused, historical_passed_nodes=158,
        invalidated_passed_nodes=sorted(passed - set(reused)),
        prior_command_seconds=receipt["wall_seconds"], original_failure_retained=True)


def spent(context, *, permit_failure=False):
    return lane_spent(context, permit_failure=permit_failure) + reuse()["prior_command_seconds"]


def resources(context, *, entry=False):
    value = original.resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PREVIOUS / "scratch")
    value["retained_bytes"] += q.retained_bytes(PREVIOUS)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 16 * 1024**2:
        raise ValueError("combined actual-work source resources exceeded")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired actual-work capture successor required")
    reused = reuse()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *original.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/ACTUAL_WORK_CAPTURE_SOURCE_ADMISSION.md",
        "docs/upgrades/q121-16/ACTUAL_WORK_CAPTURE_FIXTURE_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.capture_source_successor.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T04:22:30Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        limits=dict(command_seconds=600, rss_bytes=512 * 1024**2,
                    scratch_bytes=64 * 1024**2, retained_bytes=16 * 1024**2),
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        financial_invocations=0, optimizer_proposals=0, installed_proof=False))
    q.save(context.lane / "reuse.json", reused)
    return dict(status="SEALED_ACTUAL_WORK_CAPTURE_SOURCE_SUCCESSOR", reused_nodes=len(reused["reused_node_ids"]),
        invalidated_historical_passed_nodes=len(reused["invalidated_passed_nodes"]), resources=before)


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker":
        raise SystemExit(original.worker(context, sys.argv[2]))
    if sys.argv[1] == "seal":
        value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES = ORDER, ()
        run.verify, run.resources, run.spent = original.verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 60, original.verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
