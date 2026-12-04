"""Reuse cold gates and qualify pending Rust after the unrun predicate fix."""
import json
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import native_work167 as original
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent

ROOT, BASE, DEADLINE = original.ROOT, original.BASE, original.DEADLINE
PREVIOUS = (BASE / "native-work-owner-01", BASE / "native-work-owner-02")
ORDER = ("architecture", "rust-engine", "rust-ffi")
RUST_FIXTURE = "rust/crates/quantbt-engine/tests/q121_actual_work.rs"


class Context(original.Context):
    @property
    def lane(self): return BASE / "native-work-owner-03"

    @property
    def order(self): return ORDER

    @property
    def roots(self):
        return tuple(root / "scratch" / name for root in (self.lane, *PREVIOUS)
                     for name in ("cargo", "ffi-tests", "import", "pytest"))

    def command(self, name):
        if name not in ORDER: raise ValueError("only pending native-work Rust/architecture gates admitted")
        return super().command(name)


def reuse():
    for root in PREVIOUS:
        old = json.loads((root / "seal.json").read_bytes())
        for name, sha in old["pins"].items():
            path = ROOT / name
            if name == RUST_FIXTURE: path = PREVIOUS[1] / "rust-fixture-before.rs"
            if root == PREVIOUS[0] and name == original.TESTS[1]: path = root / "contract-before.py"
            if q.digest(path) != sha: raise ValueError("native-work cold reuse dependency drift: " + name)
    old = (PREVIOUS[1] / "rust-fixture-before.rs").read_text()
    new = (ROOT / RUST_FIXTURE).read_text()
    before = "place.revision_id = 0;"
    if old.count(before) != 1 or old.replace(before, "place.demand = OrderDemandV1::Lots(0);") != new:
        raise ValueError("only exact unrun negative fixture field correction allowed")
    nodes, seconds = [], 0.0
    for index, root in enumerate(PREVIOUS):
        receipt = json.loads((root / "commands/pure/receipt.json").read_bytes())
        if (receipt["status"] != ("FAIL_RETAINED" if index == 0 else "PASS")
                or not receipt["source_unchanged"] or q.digest(root / "commands/pure/command.log") != receipt["log_sha256"]):
            raise ValueError("original native-work cold receipt custody required")
        tests = json.loads((root / "commands/pure/test-results.json").read_bytes())
        passed = {row["nodeid"] for row in tests["reports"] if row["when"] == "call" and row["outcome"] == "passed"}
        if len(passed) != (84 if index == 0 else 6) or tests["collection_errors"]:
            raise ValueError("exact84+6coldPASS required")
        nodes.extend(node for node in tests["collected"] if node in passed)
        seconds += receipt["wall_seconds"]
    if len(set(nodes)) != 90: raise ValueError("disjoint complete90cold nodes required")
    return dict(reused_node_ids=nodes, prior_command_seconds=seconds,
        original_failure_retained=True, rust_fixture_changed_before_execution=True)


def spent(context, *, permit_failure=False):
    return lane_spent(context, permit_failure=permit_failure) + reuse()["prior_command_seconds"]


def resources(context, *, entry=False):
    value = original.resources(context, entry=entry)
    value["scratch_bytes"] += sum(allocated(root / "scratch") for root in PREVIOUS)
    value["retained_bytes"] += sum(q.retained_bytes(root) for root in PREVIOUS)
    if value["scratch_bytes"] > 4 * 1024**3 or value["retained_bytes"] > 32 * 1024**2:
        raise ValueError("combined native-work source/Rust resource cap")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired native-work Rust continuation required")
    reused = reuse()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *original.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/NATIVE_WORK_OWNER_ADMISSION.md",
        "docs/upgrades/q121-16/NATIVE_WORK_FIXTURE_SUCCESSOR.md",
        "docs/upgrades/q121-16/NATIVE_WORK_UNRUN_NEGATIVE_FIXTURE_REVIEW.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for folder in PREVIOUS:
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder / "scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    old = json.loads((PREVIOUS[1] / "seal.json").read_bytes())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.native_work_pending_rust.v1", pins=pins,
        absolute_pins=old["absolute_pins"], start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T04:42:20Z", runtime=old["runtime"],
        commands={name: context.command(name) for name in ORDER}, tests=(), resources=before,
        rust_named_witnesses=original.WITNESSES, command_seconds=1800, source_command_seconds=600,
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        python_financial_invocations=0, optimizer_proposals=0, wheel_builds=0))
    q.save(context.lane / "reuse.json", reused)
    return dict(status="SEALED_PENDING_NATIVE_WORK_RUST", reused_nodes=90, resources=before)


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
