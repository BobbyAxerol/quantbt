"""Continue unchanged native-owner qualification after the cold FX fixture fix."""
import json
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import native_work167 as original
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent

ROOT, BASE, ORDER, DEADLINE = original.ROOT, original.BASE, original.ORDER, original.DEADLINE
PREVIOUS = BASE / "native-work-owner-01"
TESTS = ("tests/q12116/test_native_work_contract.py",)


class Context(original.Context):
    @property
    def lane(self): return BASE / "native-work-owner-02"

    @property
    def tests(self): return TESTS

    @property
    def roots(self):
        return tuple(root / "scratch" / name for root in (self.lane, PREVIOUS)
                     for name in ("cargo", "ffi-tests", "import", "pytest"))

    def command(self, name):
        if name == "pure":
            return [self.python, "-B", "-m", "tools.q121_runtime.native_work167_successor", "worker", name]
        return super().command(name)


def reuse():
    old = json.loads((PREVIOUS / "seal.json").read_bytes())
    for name, sha in old["pins"].items():
        path = PREVIOUS / "contract-before.py" if name == TESTS[0] else ROOT / name
        if q.digest(path) != sha:
            raise ValueError("native-work original source/evidence drift: " + name)
    receipt = json.loads((PREVIOUS / "commands/pure/receipt.json").read_bytes())
    if (receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"]
            or q.digest(PREVIOUS / "commands/pure/command.log") != receipt["log_sha256"]):
        raise ValueError("original cold fixture failure custody required")
    result = json.loads((PREVIOUS / "commands/pure/test-results.json").read_bytes())
    passed = {row["nodeid"] for row in result["reports"] if row["when"] == "call" and row["outcome"] == "passed"}
    if (len(passed) != 84 or result["collection_errors"]
            or any(not node.startswith(original.TESTS[0] + "::") for node in passed)):
        raise ValueError("exact84unchanged transport nodes required")
    return dict(reused_node_ids=[node for node in result["collected"] if node in passed],
        prior_command_seconds=receipt["wall_seconds"], original_failure_retained=True)


def spent(context, *, permit_failure=False):
    return lane_spent(context, permit_failure=permit_failure) + reuse()["prior_command_seconds"]


def resources(context, *, entry=False):
    value = original.resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PREVIOUS / "scratch")
    value["retained_bytes"] += q.retained_bytes(PREVIOUS)
    if value["scratch_bytes"] > 4 * 1024**3 or value["retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined native-work owner resource cap")
    if entry and value["free_bytes"] < 5 * 1024**3 + max(0, 4 * 1024**3 - value["scratch_bytes"]) + max(
            0, 32 * 1024**2 - value["retained_bytes"]):
        raise ValueError("combined native-work peak admission")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired native-work successor required")
    reused = reuse()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *original.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/NATIVE_WORK_OWNER_ADMISSION.md",
        "docs/upgrades/q121-16/NATIVE_WORK_FIXTURE_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    old = json.loads((PREVIOUS / "seal.json").read_bytes())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.native_work_owner_successor.v1", pins=pins,
        absolute_pins=old["absolute_pins"], start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T04:42:20Z", runtime=old["runtime"],
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, resources=before,
        rust_named_witnesses=original.WITNESSES, command_seconds=1800, source_command_seconds=600,
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        python_financial_invocations=0, optimizer_proposals=0, wheel_builds=0))
    q.save(context.lane / "reuse.json", reused)
    return dict(status="SEALED_NATIVE_WORK_OWNER_FX_FIXTURE_SUCCESSOR", reused_nodes=84, resources=before)


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(original.worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES = ORDER, original.WITNESSES
        run.verify, run.resources, run.spent = original.verify_all, resources, spent
        run.available_seconds = lambda c: min(900, 1800 - spent(c) - 60, original.verify_all(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
