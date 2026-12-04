"""Review recovery with unchanged scalar/reducer proof and preserved first seal."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import financial_work167_source as original
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent

ROOT, BASE, ORDER, DEADLINE = original.ROOT, original.BASE, original.ORDER, original.DEADLINE
PREVIOUS = original.Context().lane
TESTS = ("tests/q12116/test_financial_work_capture.py", "tests/q12116/test_work_capture.py",
         "tests/q12116/test_work_capture_wiring.py")
CHANGED = ("src/quantbt/optimization/financial_work_capture.py", "src/quantbt/optimization/work_capture.py",
           "src/quantbt/backends/financial_order_adapter.py", TESTS[0])


class Context(original.Context):
    @property
    def lane(self): return BASE / "financial-work-bridge-02"

    @property
    def tests(self): return TESTS

    @property
    def roots(self):
        return tuple(folder / "scratch" / name for folder in (self.lane, PREVIOUS)
                     for name in ("cargo", "ffi-tests", "import", "pytest"))

    def command(self, name):
        if name not in ORDER: raise ValueError("registered bridge successor command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.financial_work167_successor", "worker", name]


def reuse():
    seal = json.loads((PREVIOUS / "seal.json").read_bytes())
    preimages = json.loads((PREVIOUS / "review-preimages.json").read_bytes())
    if set(preimages) != set(CHANGED): raise ValueError("exact four review preimages required")
    for name, sha in seal["pins"].items():
        if name in CHANGED:
            before = preimages[name]
            if before["sha256"] != sha or hashlib.sha256(before["text"].encode()).hexdigest() != sha:
                raise ValueError("review preimage drift: " + name)
        elif q.digest(ROOT / name) != sha:
            raise ValueError("unchanged financial bridge dependency drift: " + name)
    receipt = json.loads((PREVIOUS / "commands/pure/receipt.json").read_bytes())
    result = json.loads((PREVIOUS / "commands/pure/test-results.json").read_bytes())
    if (receipt["status"] != "PASS" or not receipt["source_unchanged"] or result["nonpass"]
            or len(result["collected"]) != 712
            or q.digest(PREVIOUS / "commands/pure/command.log") != receipt["log_sha256"]):
        raise ValueError("initial712source PASS custody required")
    reused = [name for name in result["collected"] if name.startswith((
        "tests/q12116/test_native_work_snapshot.py::", "tests/q12116/test_work_telemetry.py::"))]
    return dict(reused_node_ids=reused, prior_command_seconds=receipt["wall_seconds"],
        initial_passes_not_double_counted=True, review_gaps_retained=True)


def spent(context, *, permit_failure=False):
    return lane_spent(context, permit_failure=permit_failure) + reuse()["prior_command_seconds"]


def resources(context, *, entry=False):
    value = original.resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PREVIOUS / "scratch")
    value["retained_bytes"] += q.retained_bytes(PREVIOUS)
    if value["scratch_bytes"] > 64 * 1024**2 or value["retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined bridge successor resource cap")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired bridge review lane required")
    reused = reuse()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *original.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/FINANCIAL_WORK_BRIDGE_SOURCE_ADMISSION.md",
        "docs/upgrades/q121-16/FINANCIAL_WORK_BRIDGE_REVIEW_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.financial_bridge_review.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T05:31:22Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        limits=dict(command_seconds=600, rss_bytes=512 * 1024**2, scratch_bytes=64 * 1024**2,
                    retained_bytes=32 * 1024**2), cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        financial_invocations=0, optimizer_proposals=0, installed_proof=False))
    q.save(context.lane / "reuse.json", reused)
    return dict(status="SEALED_BRIDGE_REVIEW_SUCCESSOR", reused_nodes=len(reused["reused_node_ids"]), resources=before)


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(original.worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), original.verify, resources, spent
        run.available_seconds = lambda c: min(180, 600 - spent(c) - 60, original.verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
