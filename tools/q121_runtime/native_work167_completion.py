"""Exact engine-prefix reuse, callback drain and terminal-only FFI work reads."""
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import tomllib

from . import qualify as q
from . import native_work167 as original
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent
from .packet_native.run import rust_results

ROOT, BASE, DEADLINE = original.ROOT, original.BASE, original.DEADLINE
PREVIOUS = tuple(BASE / f"native-work-owner-{i:02d}" for i in (1, 2, 3))
ORDER = ("architecture", "rust-engine", "rust-doc", "rust-ffi")
RUST_TEST = "rust/crates/quantbt-engine/tests/q121_actual_work.rs"
FFI_CHANGED = ("rust/native_event/src/feedback_financial.rs", "rust/native_event/src/feedback_session.rs")
SKIPS = ("retries_and_partial_fills_are_distinct_physical_units_in_every_retention",
    "rejected_callback_boundary_counts_attempts_but_not_fills",
    "bad_static_command_still_has_attempt_custody_before_rejection",
    "popped_submission_survives_a_preceding_observation_grid_failure")


def targets():
    manifest = tomllib.loads((ROOT / "rust/crates/quantbt-engine/Cargo.toml").read_text())
    if manifest.get("test") or manifest["package"].get("autotests") is False:
        raise ValueError("explicit Cargo test target changes need admission")
    folder = ROOT / "rust/crates/quantbt-engine/tests"
    names = sorted([p.stem for p in folder.glob("*.rs")] + [p.parent.name for p in folder.glob("*/main.rs")])
    if len(names) != len(set(names)) or "q121_actual_work" not in names:
        raise ValueError("exact distinct automatic engine integration targets required")
    functions = [name for path in folder.rglob("*.rs") for name in re.findall(r"(?m)^fn (\w+)\(", path.read_text())]
    if any([name for name in functions if skip in name] != [skip] for skip in SKIPS):
        raise ValueError("passed-case skip would overlap an unqualified test")
    return names


class Context(original.Context):
    @property
    def lane(self): return BASE / "native-work-owner-04"

    @property
    def order(self): return ORDER

    @property
    def roots(self):
        shared = PREVIOUS[2] / "scratch/cargo"
        first = (shared, self.lane / "scratch/ffi-tests", self.lane / "scratch/import", self.lane / "scratch/pytest")
        rest = tuple(root / "scratch" / name for root in PREVIOUS
            for name in ("cargo", "ffi-tests", "import", "pytest") if root / "scratch" / name != shared)
        return first + rest

    def command(self, name):
        if name not in ORDER: raise ValueError("registered pending work qualification command required")
        if name == "architecture": return super().command(name)
        argv = [str(original.TOOLCHAIN / "cargo"), "test", "--offline", "--locked", "--manifest-path", "rust/Cargo.toml"]
        if name == "rust-doc": return argv + ["-p", "quantbt-engine", "--doc", "--", "--test-threads=1"]
        if name == "rust-ffi": return super().command(name)
        return argv + ["-p", "quantbt-engine", *[v for target in targets() for v in ("--test", target)],
            "--", "--test-threads=1", *[v for skip in SKIPS for v in ("--skip", skip)]]


def reuse():
    for index, root in enumerate(PREVIOUS):
        old = json.loads((root / "seal.json").read_bytes())
        for name, sha in old["pins"].items():
            path = ROOT / name
            if name == RUST_TEST:
                path = (PREVIOUS[1] / "rust-fixture-before.rs" if index < 2 else PREVIOUS[2] / "q121_actual_work.rs.before")
            if name in FFI_CHANGED: path = PREVIOUS[2] / (Path(name).name + ".before")
            if index == 0 and name == original.TESTS[1]: path = root / "contract-before.py"
            if q.digest(path) != sha: raise ValueError("native-work prefix dependency drift: " + name)
    before = (PREVIOUS[2] / "q121_actual_work.rs.before").read_text()
    after = (ROOT / RUST_TEST).read_text()
    old = "    assert!(owner.advance_to_order_decision(5).unwrap().is_none());"
    new = "    let mut observations = 0;\n    while owner.advance_to_order_decision(5).unwrap().is_some() {\n        observations += 1;\n        assert!(observations <= 16);\n        owner.submit_order_commands(&[]).unwrap();\n    }"
    if before.count(old) != 1 or before.replace(old, new) != after:
        raise ValueError("only the failed callback-drain test can change in engine dependency closure")
    cold = json.loads((PREVIOUS[2] / "reuse.json").read_bytes())
    if len(cold["reused_node_ids"]) != 90: raise ValueError("complete90cold nodes required")
    engine = PREVIOUS[2] / "commands/rust-engine"
    receipt = json.loads((engine / "receipt.json").read_bytes())
    if (receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"]
            or q.digest(engine / "command.log") != receipt["log_sha256"]):
        raise ValueError("failed engine batch custody required")
    log = (engine / "command.log").read_text()
    prefix, integration = log.split("     Running tests/q121_actual_work.rs", 1)
    library = rust_results(prefix, original.WITNESSES)
    passed = re.findall(r"^test (\S+) \.\.\. ok$", integration, re.M)
    if library["passed"] != 503 or set(passed) != set(SKIPS) or len(passed) != 4:
        raise ValueError("exact503library/4integration PASS prefix required")
    seconds = 0.0
    for root in PREVIOUS:
        for path in (root / "commands").glob("*/receipt.json"):
            seconds += json.loads(path.read_bytes())["wall_seconds"]
    return dict(reused_cold_node_ids=cold["reused_node_ids"], reused_library=library,
        reused_integration_node_ids=passed, prior_command_seconds=seconds,
        engine_targets=targets(), original_failures_retained=True)


def spent(context, *, permit_failure=False):
    return lane_spent(context, permit_failure=permit_failure) + reuse()["prior_command_seconds"]


def resources(context, *, entry=False):
    value = original.resources(context, entry=False)
    value["scratch_bytes"] += sum(allocated(root / "scratch") for root in PREVIOUS)
    value["retained_bytes"] += sum(q.retained_bytes(root) for root in PREVIOUS)
    if (value["scratch_bytes"] > 4 * 1024**3 or value["retained_bytes"] > 32 * 1024**2
            or entry and value["free_bytes"] < 5 * 1024**3 + max(0, 4 * 1024**3 - value["scratch_bytes"])
                + max(0, 32 * 1024**2 - value["retained_bytes"])):
        raise ValueError("combined native-work completion resource guard")
    return value


def seal(context):
    if context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired native-work completion lane required")
    reused = reuse()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *original.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/NATIVE_WORK_OWNER_ADMISSION.md", "docs/upgrades/q121-16/NATIVE_WORK_FIXTURE_SUCCESSOR.md",
        "docs/upgrades/q121-16/NATIVE_WORK_UNRUN_NEGATIVE_FIXTURE_REVIEW.md",
        "docs/upgrades/q121-16/NATIVE_WORK_CALLBACK_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {name: q.digest(ROOT / name) for name in names if name and (ROOT / name).is_file()}
    for folder in PREVIOUS:
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder / "scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    old = json.loads((PREVIOUS[2] / "seal.json").read_bytes())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.native_work_callback_completion.v1", pins=pins,
        absolute_pins=old["absolute_pins"], start=time.time(), deadline=DEADLINE,
        first_main_read="2026-11-15T04:42:20Z", runtime=old["runtime"],
        commands={name: context.command(name) for name in ORDER}, tests=(), resources=before,
        command_seconds=1800, source_command_seconds=600,
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots],
        python_financial_invocations=0, optimizer_proposals=0, wheel_builds=0))
    q.save(context.lane / "reuse.json", reused)
    return dict(status="SEALED_NATIVE_WORK_PREFIX_COMPLETION", reused_library=503, reused_integration=4,
        reused_cold=90, engine_targets=len(targets()), resources=before)


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES = ORDER, ()
        run.verify, run.resources, run.spent = original.verify_all, resources, spent
        run.available_seconds = lambda c: min(900, 1800 - spent(c) - 60, original.verify_all(c)["deadline"] - time.time() - 30)
        value = run_guarded(lambda: run.run(sys.argv[1], context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
