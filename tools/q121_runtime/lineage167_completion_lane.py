"""Bounded completion context; retained public attempts are protected, not rerun."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_controls_source import allocated
from .controller_native.context import TOOLCHAIN
from .lineage167_public_lane import (
    Context as BaseContext, TEST_FILES as PUBLIC_TEST_FILES, FIXTURE,
    native_identity, source_pins as public_source_pins,
)

LANE = ".maturin/q121-16-7/attempt-001/financial-lineage-completion-01"
PREDECESSORS = tuple(
    f".maturin/q121-16-7/attempt-001/financial-lineage-public-{number:02d}"
    for number in range(1, 9)
)
ORDER = ("pure", "architecture", "cold-prefix", "stage", "surface",
         "control-selected-only", "control-exact-alias", "reconcile")
CASES = ("selected-only", "exact-alias")
GRANTS = {"control-" + name: 2 for name in CASES}
TEST_FILES = (*PUBLIC_TEST_FILES, "tests/q12116/test_lineage_completion_context.py",
              "tests/q12116/test_lineage_retained_clock_assessment.py")
TESTS = TEST_FILES
ADMISSION = "docs/upgrades/q121-16/WFO_LINEAGE_COMPLETION_ADMISSION.md"
PRIOR_INDEX = "docs/upgrades/q121-16/wfo_public_lineage_prefix_result.json"
FIRST_MAIN_READ = "2026-11-15T08:09:40Z"
DEADLINE = datetime(2026, 11, 15, 9, 9, 40, tzinfo=timezone.utc).timestamp()
PRIOR_COMMAND_SECONDS = 59.457496497780085
PRIOR_CLEANUP_SECONDS = 10.24530835612677
LIMITS = dict(command_seconds=900, source_command_seconds=600, control_seconds=120,
              source_rss_bytes=512 * 1024**2, rss_bytes=2 * 1024**3,
              scratch_bytes=512 * 1024**2, retained_bytes=32 * 1024**2,
              protected_previous_bytes=15 * 1024**2, new_native_invocations=4,
              previous_actual_native_invocations=5, maximum_combined_native_invocations=9)


class Context(BaseContext):
    @property
    def lane(self): return self.root / LANE
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS

    def command(self, name):
        if name not in ORDER:
            raise ValueError("registered completion command required; no build or retry")
        if name == "architecture":
            return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.lineage167_completion_lane", "worker", name]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env["PYTHONPATH"] = str(self.root) if name in (
            "pure", "architecture", "cold-prefix", "stage"
        ) else os.pathsep.join(map(str, (self.roots[2], self.root / "src", self.root)))
        return env

    def rss_limit(self, name):
        self.command(name)
        return LIMITS["source_rss_bytes" if name in ("pure", "architecture", "cold-prefix") else "rss_bytes"]


def lanes(context):
    return (context.lane,)


def spent(context, *, permit_failure=False):
    seconds = 0.0
    for entry in (context.lane / "commands").glob("*/entry.json"):
        receipt = entry.with_name("receipt.json")
        if not receipt.is_file():
            raise ValueError("nonterminal completion command; no implicit retry")
        row = json.loads(receipt.read_bytes())
        wall = row["wall_seconds"]
        if type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0:
            raise ValueError("invalid completion command debit")
        if not permit_failure and (row["status"] != "PASS" or row["source_unchanged"] is not True):
            raise ValueError("completion failure retained; stop before another command")
        seconds += wall
    return seconds


def resources(context, *, entry=False):
    fs = os.statvfs(context.root)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch = allocated(context.lane / "scratch")
    retained = q.retained_bytes(context.lane)
    previous = sum(q.retained_bytes(context.root / name) for name in PREDECESSORS)
    forecast = (max(0, LIMITS["scratch_bytes"] - scratch)
                + max(0, LIMITS["retained_bytes"] - retained)) if entry else 0
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > LIMITS["scratch_bytes"]
            or retained > LIMITS["retained_bytes"] or previous > LIMITS["protected_previous_bytes"]):
        raise ValueError("COMPLETION_LINEAGE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained,
                protected_previous_bytes=previous, new_forecast_bytes=forecast)


def source_pins(context):
    pins = public_source_pins(context)
    names = subprocess.check_output([
        "git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", "tests", ADMISSION, PRIOR_INDEX,
    ], cwd=context.root).decode().split("\0")
    paths = {context.root / name for name in names if name and (context.root / name).is_file()}
    for name in PREDECESSORS:
        lane = context.root / name
        paths.update(path for path in lane.rglob("*")
                     if path.is_file() and not path.is_relative_to(lane / "scratch"))
    for path in sorted(paths):
        if path.is_symlink():
            raise ValueError("symlink completion source/evidence rejected")
        pins[str(path.relative_to(context.root))] = q.digest(path)
    return pins


def prior_cost(context):
    path = context.root / PRIOR_INDEX
    value = json.loads(path.read_bytes())
    if (value["commands_seconds"] != PRIOR_COMMAND_SECONDS
            or value["cleanup_seconds"] != PRIOR_CLEANUP_SECONDS
            or value["financial_invocations"] != 5
            or value["original_deployment_span_clock"] != "UNQUALIFIED_PRESENTATION_INDEX_JAN1_NOT_ACTUAL_FEB1"
            or value["original_public_control"] != "FAIL_RETAINED_POST_FINANCE_ATTACHMENT"
            or len(value["cleanup_receipts"]) != 8
            or any(row["status"] != "PASS_HOST_VERIFIED_CLEANUP" for row in value["cleanup_receipts"])):
        raise ValueError("original five-account costs and eight cleanup receipts required")
    return dict(index=PRIOR_INDEX, index_sha256=q.digest(path),
                command_seconds=value["commands_seconds"], cleanup_seconds=value["cleanup_seconds"],
                original_deployment_span_clock=value["original_deployment_span_clock"],
                original_public_control=value["original_public_control"], recharged=False)


def verify(context):
    value = json.loads((context.lane / "seal.json").read_bytes())
    if (value["commands"] != {name: context.command(name) for name in ORDER}
            or value["deadline"] != DEADLINE or value["first_main_read"] != FIRST_MAIN_READ
            or value["financial_attempt_grants"] != GRANTS or value["tests"] != list(TESTS)
            or value["limits"] != LIMITS or value["all_main_writers_done"] is not True
            or value["previous_actual_native_invocations"] != 5
            or value["new_native_invocations"] != 4
            or value["financial_attempt_slots"] != 9
            or value["original_source_clock_qualified"] is not False
            or value["original_public_return_qualified"] is not False
            or value["runtime"] != dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version)):
        raise ValueError("completion source, command, grant, limits or interpreter drift")
    # The cold worker's audit hook forbids subprocesses through process exit.
    for name, sha in value["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("completion source/evidence drift: " + name)
    for name, sha in value["absolute_pins"].items():
        path = Path(name)
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("completion toolchain drift: " + name)
    if value["prior_cost"] != prior_cost(context):
        raise ValueError("protected prior cost drift")
    return value


def seal(context, *, writers_done=False):
    if writers_done is not True:
        raise ValueError("main must confirm all writers finished before sealing")
    if context.lane.exists() or context.lane.is_symlink() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired completion lane required")
    native_identity(context)
    pins = source_pins(context)
    required = (*TEST_FILES, FIXTURE, ADMISSION, PRIOR_INDEX,
                "tools/q121_runtime/lineage167_completion_lane.py",
                *("tools/q121_runtime/lineage167_public_" + name + ".py"
                  for name in ("lane", "run", "inputs", "capture", "oracle", "worker", "recovery")),
                *(name + "/cleanup/receipt.json" for name in PREDECESSORS))
    if not all(name in pins for name in required):
        raise ValueError("all main writers and protected cleanup receipts required before seal")
    cost, before = prior_cost(context), resources(context, entry=True)
    absolute = {str(path): q.digest(path) for path in (
        TOOLCHAIN / "cargo", TOOLCHAIN / "rustc", TOOLCHAIN / "rustdoc", Path(context.python).resolve())}
    revision = hashlib.sha256(json.dumps({k: v for k, v in pins.items() if k.startswith("src/")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))],
                   cwd=context.root, check=True)
    context.lane.mkdir(parents=True, exist_ok=False)
    q.save(context.lane / "seal.json", dict(
        schema="quantbt.q121167.financial_lineage_completion.v1", pins=pins, absolute_pins=absolute,
        start=time.time(), deadline=DEADLINE, first_main_read=FIRST_MAIN_READ, all_main_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, cases=CASES, resources=before,
        python_producer_revision=revision, financial_attempt_grants=GRANTS, financial_attempt_slots=9,
        limits=LIMITS, cleanup_inventory=[str(path.relative_to(context.root)) for path in context.roots],
        predecessors=PREDECESSORS, prior_cost=cost, prior_command_seconds=cost["command_seconds"],
        prior_cleanup_seconds=cost["cleanup_seconds"], new_command_seconds=0,
        previous_actual_native_invocations=5, new_native_invocations=4, reused_nodes=[],
        original_source_clock_qualified=False, original_public_return_qualified=False,
        previous_cleanups_reused=True, reused_native_build=True, native_build_authorized=False,
        optimizer_proposals=0, installed_core_proof=False, whole_phase_qualified=False))
    verify(context)
    return dict(status="SEALED_COMPLETION_LINEAGE_EXACT_WHEEL_FOUR_NEW_ATTEMPTS", resources=before)


def run(context, name):
    from . import lineage167_public_run as shared
    for key in ("GRANTS", "ORDER", "lanes", "resources", "spent", "verify"):
        setattr(shared, key, globals()[key])
    return shared.run(context, name)


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker":
        context.command(sys.argv[2])
        verify(context)
        from .lineage167_public_worker import main
        code = main(context, sys.argv[2])
        verify(context)
        raise SystemExit(code)
    if sys.argv[1] == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    elif sys.argv[1] == "seal":
        value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    else:
        from .domains166_signal import run_guarded
        value = run_guarded(lambda: run(context, sys.argv[1]))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
