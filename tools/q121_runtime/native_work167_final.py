"""Final source-state owner tests, preserving every prior result and cost."""
import json
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import native_work167 as original
from . import native_work167_completion as previous
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent

ROOT, BASE, DEADLINE = original.ROOT, original.BASE, original.DEADLINE
PREVIOUS = tuple(BASE / f"native-work-owner-{i:02d}" for i in (1, 2, 3, 4))
ORDER = ("architecture", "rust-engine", "rust-ffi")
CHANGED = ("rust/crates/quantbt-engine/src/account/carry/work.rs",
           "rust/crates/quantbt-engine/tests/q121_actual_work.rs")


class Context(original.Context):
    @property
    def lane(self): return BASE / "native-work-owner-05"

    @property
    def order(self): return ORDER

    @property
    def roots(self):
        shared = PREVIOUS[2] / "scratch/cargo"
        first = (shared, self.lane / "scratch/ffi-tests", self.lane / "scratch/import", self.lane / "scratch/pytest")
        return first + tuple(root / "scratch" / name for root in PREVIOUS
            for name in ("cargo", "ffi-tests", "import", "pytest") if root / "scratch" / name != shared)

    def command(self, name):
        if name not in ORDER: raise ValueError("registered final native-owner command required")
        return super().command(name)


def reuse():
    root = PREVIOUS[-1]
    seal = json.loads((root / "seal.json").read_bytes())
    for name, sha in seal["pins"].items():
        path = root / (Path(name).name + ".before") if name in CHANGED else ROOT / name
        if q.digest(path) != sha: raise ValueError("native-owner final source/custody drift: " + name)
    for name in previous.ORDER:
        receipt = json.loads((root / "commands" / name / "receipt.json").read_bytes())
        if (receipt["status"] != "PASS" or not receipt["source_unchanged"]
                or q.digest(root / "commands" / name / "command.log") != receipt["log_sha256"]):
            raise ValueError("completed owner04 receipt custody required: " + name)
    cold = json.loads((root / "reuse.json").read_bytes())["reused_cold_node_ids"]
    if len(cold) != 90: raise ValueError("exact90cold nodes required")
    seconds = sum(json.loads(path.read_bytes())["wall_seconds"] for folder in PREVIOUS
                  for path in (folder / "commands").glob("*/receipt.json"))
    return dict(reused_cold_node_ids=cold, prior_command_seconds=seconds,
        historical_engine_passed_nodes=623, historical_ffi_passed_nodes=21,
        rust_closure_requalified_not_double_counted=True, original_failures_retained=True)


def spent(context, *, permit_failure=False):
    return lane_spent(context, permit_failure=permit_failure) + reuse()["prior_command_seconds"]


def resources(context, *, entry=False):
    value = original.resources(context, entry=False)
    value["scratch_bytes"] += sum(allocated(root / "scratch") for root in PREVIOUS)
    value["retained_bytes"] += sum(q.retained_bytes(root) for root in PREVIOUS)
    if (value["scratch_bytes"] > 4 * 1024**3 or value["retained_bytes"] > 32 * 1024**2
            or entry and value["free_bytes"] < 5 * 1024**3 + max(0, 4 * 1024**3 - value["scratch_bytes"])
                + max(0, 32 * 1024**2 - value["retained_bytes"])):
        raise ValueError("combined final native-owner resource cap")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired final native-owner lane required")
    reused = reuse()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *original.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/NATIVE_WORK_OWNER_ADMISSION.md", "docs/upgrades/q121-16/NATIVE_WORK_FIXTURE_SUCCESSOR.md",
        "docs/upgrades/q121-16/NATIVE_WORK_UNRUN_NEGATIVE_FIXTURE_REVIEW.md",
        "docs/upgrades/q121-16/NATIVE_WORK_CALLBACK_SUCCESSOR.md",
        "docs/upgrades/q121-16/NATIVE_WORK_UNCONFIGURED_API_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for folder in PREVIOUS:
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder / "scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    old = json.loads((PREVIOUS[-1] / "seal.json").read_bytes())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.native_work_final_source.v1", pins=pins,
        absolute_pins=old["absolute_pins"], start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T04:42:20Z", runtime=old["runtime"],
        commands={name: context.command(name) for name in ORDER}, tests=(), resources=before,
        command_seconds=1800, source_command_seconds=600,
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        python_financial_invocations=0, optimizer_proposals=0, wheel_builds=0))
    q.save(context.lane / "reuse.json", reused)
    return dict(status="SEALED_FINAL_NATIVE_WORK_OWNER_SOURCE", reused_cold=90, resources=before)


if __name__ == "__main__":
    context = Context()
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
