"""Create-only diagnostic continuation, retaining every completed/failed cell."""
import hashlib
import json
import subprocess
import sys
import time

from . import qualify as q
from . import mode1_helpers167_lane as original
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent

ROOT, ORDER, DEADLINE = original.ROOT, original.ORDER, original.DEADLINE
PREVIOUS = original.Context().lane
CHANGED = {"tools/q121_runtime/mode1_helpers167.py": "helper-before.json",
           "tests/tools/test_mode1_helpers167.py": "test-before-reconstructed.json"}


def reuse():
    seal = json.loads((PREVIOUS / "seal.json").read_bytes())
    for name, sha in seal["pins"].items():
        if name in CHANGED:
            before = json.loads((PREVIOUS / CHANGED[name]).read_bytes())
            if before["sha256"] != sha or hashlib.sha256(before["text"].encode()).hexdigest() != sha:
                raise ValueError("exact diagnostic preimage required: " + name)
        elif q.digest(ROOT / name) != sha:
            raise ValueError("unchanged diagnostic dependency drift: " + name)
    results = [json.loads((PREVIOUS / "commands" / name / "receipt.json").read_bytes())
               for name in ("pure", "diagnostic")]
    if [row["status"] for row in results] != ["PASS", "FAIL_RETAINED"]:
        raise ValueError("initial purePASS/diagnosticFAIL custody required")
    for name, row in zip(("pure", "diagnostic"), results, strict=True):
        if not row["source_unchanged"] or q.digest(PREVIOUS / "commands" / name / "command.log") != row["log_sha256"]:
            raise ValueError("initial diagnostic log changed")
    completed = json.loads((PREVIOUS / "commands/diagnostic/progress.json").read_bytes())
    if (len(completed) != 1 or completed[0]["helper"] != "prepare_funding" or completed[0]["rows"] != 4096
            or any(len(values) != 20 for values in completed[0]["raw_ns"].values())):
        raise ValueError("exact one completed4096funding cell required")
    output = json.loads((PREVIOUS / "commands/diagnostic/prepare_funding-4096-output.json").read_bytes())
    if output["sha256"] != completed[0]["output_sha256"]:
        raise ValueError("reused diagnostic output identity drift")
    prelaunch = json.loads((PREVIOUS / "architecture-prelaunch-rejection.json").read_bytes())
    return dict(cells=completed, prior_seconds=sum(row["wall_seconds"] for row in results)
                + prelaunch["observed_tool_wall_seconds"], reused_diagnostic_cells=1,
        uncertified_old_mask_cells=1, old_partial_cell_not_a_success=True,
        old_test_source_reconstructed_by_exact_hash=True, old_pure_nodes_requalified_not_reused=5)


class Context(original.Context):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/mode1-helper-diagnostic-02"

    @property
    def roots(self):
        return tuple(folder / "scratch" / name for folder in (self.lane, PREVIOUS)
                     for name in ("cargo", "ffi-tests", "import", "pytest"))

    @property
    def reused_cells(self): return tuple(reuse()["cells"])

    def command(self, name):
        if name not in ORDER: raise ValueError("registered helper successor gate required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.mode1_helpers167_successor", "worker", name]


def spent(context, *, permit_failure=False):
    return lane_spent(context, permit_failure=permit_failure) + reuse()["prior_seconds"]


def resources(context, *, entry=False):
    value = original.resources(context, entry=entry)
    value["scratch_bytes"] += allocated(PREVIOUS / "scratch")
    value["retained_bytes"] += q.retained_bytes(PREVIOUS)
    if value["scratch_bytes"] > 32 * 1024**2 or value["retained_bytes"] > 8 * 1024**2:
        raise ValueError("combined helper diagnostic resource cap")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired Mode1 writer recovery required")
    recovered = reuse()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *original.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/MODE1_HELPER_DIAGNOSTIC_ADMISSION.md",
        "docs/upgrades/q121-16/MODE1_HELPER_WRITER_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    old = json.loads((PREVIOUS / "seal.json").read_bytes())
    pins.update({str(path.relative_to(ROOT)):q.digest(path) for path in (original.INVENTORY,original.FACTORY)})
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.mode1_helper_writer_successor.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T05:48:26Z",
        runtime=old["runtime"], commands={name:context.command(name) for name in ORDER}, tests=original.TESTS,
        resources=before, limits=old["limits"], cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        baseline_blobs=old["baseline_blobs"], baseline_hashes=old["baseline_hashes"],
        current_helper_source=old["current_helper_source"], financial_invocations=0,
        optimizer_proposals=0, qualified_timing_samples=0, original_fail_retained=True,
        new_diagnostic_cells=7, original_completed_cells_reused=1))
    q.save(context.lane / "reuse.json", recovered)
    return dict(status="SEALED_MODE1_WRITER_SUCCESSOR", reused_cells=1, new_cells=7, resources=before)


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker": raise SystemExit(original.worker(context, sys.argv[2]))
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), original.verify, resources, spent
        run.available_seconds = lambda c: min(120, 300 - spent(c) - 30, original.verify(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda:run.run(sys.argv[1],context))
    print(json.dumps(value,sort_keys=True),flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
