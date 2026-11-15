"""Exact-wheel identity and admission for two bounded public lineage controls."""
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
from .controller_native.context import Context as Base, TOOLCHAIN
from .controller_controls_source import allocated

ROOT = Path(__file__).resolve().parents[2]
OLD = ".maturin/q121-16-7/attempt-001/native-work-public-01"
CASES = ()
GRANTS = {}
ORDER = ("pure", "architecture")
TEST_FILES = tuple("tests/q12116/test_lineage_public_"+name+".py" for name in ("controls","attachment","recovery","replays"))
TESTS = TEST_FILES
FIXTURE = "tests/financial_wfo_q121163/test_public_runtime.py"
ADMISSION = "docs/upgrades/q121-16/WFO_LINEAGE_PUBLIC_ADMISSION.md"
SUCCESSOR = "docs/upgrades/q121-16/WFO_LINEAGE_PUBLIC_SUCCESSOR.md"
PRIOR = ".maturin/q121-16-7/attempt-001/financial-lineage-public-01"
FAILED = ".maturin/q121-16-7/attempt-001/financial-lineage-public-02"
COLD_FAILED = ".maturin/q121-16-7/attempt-001/financial-lineage-public-03"
AST_FAILED = ".maturin/q121-16-7/attempt-001/financial-lineage-public-04"
PREFIX_FAILED = ".maturin/q121-16-7/attempt-001/financial-lineage-public-05"
IMPORT_FAILED = ".maturin/q121-16-7/attempt-001/financial-lineage-public-06"
CLOCK_FAILED = ".maturin/q121-16-7/attempt-001/financial-lineage-public-07"
RECOVERY = "docs/upgrades/q121-16/WFO_LINEAGE_ATTACHMENT_RECOVERY.md"
DEADLINE = datetime(2026, 11, 15, 8, 13, 49, tzinfo=timezone.utc).timestamp()
WHEEL_SHA256 = "e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903"


class Context(Base):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/financial-lineage-public-08"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    @property
    def wheels(self): return self.root / OLD / "wheels"
    @property
    def native_receipt(self): return self.root / OLD / "commands/native-build/receipt.json"
    @property
    def native_pins(self): return self.native_receipt.with_name("rust-pins.json")

    def command(self, name):
        if name not in ORDER: raise ValueError("registered public lineage command required; no build")
        if name == "architecture": return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.lineage167_public_lane", "worker", name]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(RAYON_NUM_THREADS="1", BLIS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", OMP_THREAD_LIMIT="1")
        if name not in ("pure", "architecture", "cold-prefix", "stage"):
            env["PYTHONPATH"] = os.pathsep.join(map(str, (self.roots[2], self.root / "src", self.root)))
        return env

    def rss_limit(self, name): return (512 if name in ("pure", "architecture","cold-prefix") else 2048) * 1024**2


def lanes(context):
    return (context.root / PRIOR, context.root / FAILED,context.root/COLD_FAILED,context.root/AST_FAILED,
        context.root/PREFIX_FAILED,context.root/IMPORT_FAILED,context.root/CLOCK_FAILED,context.lane)


def known_attachment_failure(context,entry,row):
    if entry==context.root/CLOCK_FAILED/"commands/cold-prefix/entry.json":
        return (row["status"]=="FAIL_RETAINED" and row["source_unchanged"] is True
            and row["exit_code"]==1 and row["python_financial_calls"]==0
            and row["log_sha256"]==q.digest(entry.with_name("command.log"))
            and "public lineage oracle: exact source financial window/retention" in entry.with_name("command.log").read_text())
    if entry==context.root/IMPORT_FAILED/"commands/cold-prefix/entry.json":
        return (row["status"]=="FAIL_RETAINED" and row["source_unchanged"] is True
            and row["exit_code"]==1 and row["python_financial_calls"]==0
            and row["log_sha256"]==q.digest(entry.with_name("command.log"))
            and "cannot import name 'ResearchDecisionReport' from 'quantbt.diagnostics'" in entry.with_name("command.log").read_text())
    if entry==context.root/PREFIX_FAILED/"commands/pure/entry.json":
        return (row["status"]=="FAIL_RETAINED" and row["source_unchanged"] is True
            and row["exit_code"]==1 and row["python_financial_calls"]==0
            and row["log_sha256"]==q.digest(entry.with_name("command.log"))
            and "zip() argument 5 is longer than arguments 1-4" in entry.with_name("command.log").read_text())
    if entry==context.root/AST_FAILED/"commands/pure/entry.json":
        return (row["status"]=="FAIL_RETAINED" and row["source_unchanged"] is True
            and row["exit_code"]==1 and row["python_financial_calls"]==0
            and row["log_sha256"]==q.digest(entry.with_name("command.log"))
            and "one lineage mapping assignment" in entry.with_name("command.log").read_text()
            and "82 passed" in entry.with_name("command.log").read_text())
    if entry==context.root/COLD_FAILED/"commands/pure/entry.json":
        return (row["status"]=="FAIL_RETAINED" and row["source_unchanged"] is True
            and row["exit_code"]==1 and row["python_financial_calls"]==0
            and row["log_sha256"]==q.digest(entry.with_name("command.log"))
            and "ModuleNotFoundError: No module named 'test_lineage_public_controls'" in entry.with_name("command.log").read_text())
    if entry != context.root/FAILED/"commands/control-public-fixed/entry.json":return False
    failure=json.loads((context.root/FAILED/"cases/public-fixed/failure.json").read_bytes())
    return (row["status"]=="FAIL_RETAINED" and row["source_unchanged"] is True
        and row["observed_financial_bridge_invocations"]==row["observed_financial_bridge_dispatch_attempts"]==5
        and row["log_sha256"]==q.digest(entry.with_name("command.log"))
        and failure["exception_type"]=="builtins.TypeError"
        and "dict() got multiple values for keyword argument 'scope'" in "".join(failure["traceback"]))


def spent(context, *, permit_failure=False):
    seconds = 0.0
    for entry in (entry for lane in lanes(context) for entry in (lane / "commands").glob("*/entry.json")):
        receipt = entry.with_name("receipt.json")
        if not receipt.is_file(): raise ValueError("nonterminal lineage command; no implicit retry")
        row = json.loads(receipt.read_bytes())
        wall = row["wall_seconds"]
        if type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0:
            raise ValueError("invalid retained command debit")
        if not permit_failure and (row["status"] != "PASS" or not row["source_unchanged"]) \
                and not known_attachment_failure(context,entry,row):
            raise ValueError("lineage failure retained; stop before another command")
        seconds += wall
    return seconds


def resources(context, *, entry=False):
    fs = os.statvfs(context.root)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch = sum(allocated(lane / "scratch") for lane in lanes(context))
    retained = sum(q.retained_bytes(lane) for lane in lanes(context))
    forecast = max(0, 512 * 1024**2 - scratch) + max(0, 32 * 1024**2 - retained) if entry else 0
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > 512 * 1024**2 or retained > 32 * 1024**2):
        raise ValueError("PUBLIC_LINEAGE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def source_pins(context):
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TEST_FILES, FIXTURE, ADMISSION, SUCCESSOR, RECOVERY, "contracts/module_ownership.json",
        "pyproject.toml", "uv.lock"], cwd=context.root).decode().split("\0")
    paths = {context.root / name for name in names if name and (context.root / name).is_file()}
    paths.update(path for path in context.native_receipt.parent.rglob("*") if path.is_file())
    paths.update(context.wheels.glob("*.whl"))
    paths.add(context.root / OLD / "seal.json")
    paths.update(path for prior in (PRIOR,FAILED,COLD_FAILED,AST_FAILED,PREFIX_FAILED,IMPORT_FAILED,CLOCK_FAILED) for path in (context.root / prior).rglob("*")
        if path.is_file() and not path.is_relative_to(context.root / prior / "scratch"))
    if any(path.is_symlink() for path in paths): raise ValueError("symlink source/evidence rejected")
    return {str(path.relative_to(context.root)): q.digest(path) for path in sorted(paths)}


def native_identity(context):
    row = json.loads(context.native_receipt.read_bytes())
    wheels = list(context.wheels.glob("*.whl"))
    if (row["status"] != "PASS" or row["source_unchanged"] is not True or row["exit_code"] != 0
            or q.digest(context.native_receipt.with_name("command.log")) != row["log_sha256"]
            or q.digest(context.native_pins) != row["rust_pins_sha256"]
            or json.loads(context.native_pins.read_bytes()) != q.pins(rust_only=True)
            or len(wheels) != 1 or wheels[0].is_symlink() or q.digest(wheels[0]) != WHEEL_SHA256
            or row["output_wheels"] != {str(wheels[0].relative_to(context.root)): WHEEL_SHA256}):
        raise ValueError("unchanged PASS native build, current Rust pins and exact retained wheel required")


def verify(context):
    value = json.loads((context.lane / "seal.json").read_bytes())
    if (value["commands"] != {name: context.command(name) for name in ORDER}
            or value["deadline"] != DEADLINE or value["financial_attempt_grants"] != GRANTS
            or value["tests"] != list(TESTS)
            or value["runtime"] != dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version)):
        raise ValueError("public lineage source, command, grant or interpreter drift")
    # Cold workers keep their no-subprocess audit hook installed through exit.
    for name, sha in value["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("public lineage source/evidence drift: " + name)
    for name, sha in value["absolute_pins"].items():
        if q.digest(Path(name)) != sha: raise ValueError("public lineage toolchain drift")
    return value


def seal(context):
    if context.lane.exists() or context.lane.is_symlink() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh unexpired public lineage lane required")
    native_identity(context)
    pins = source_pins(context)
    required = (*TEST_FILES, FIXTURE, ADMISSION, SUCCESSOR, RECOVERY, *("tools/q121_runtime/lineage167_public_" + name + ".py"
        for name in ("lane", "run", "inputs", "capture", "oracle", "worker","recovery")))
    if not all(name in pins for name in required): raise ValueError("all writers must finish before sealing")
    before = resources(context, entry=True)
    absolute = {str(path): q.digest(path) for path in (TOOLCHAIN / "cargo", TOOLCHAIN / "rustc",
        TOOLCHAIN / "rustdoc", Path(context.python).resolve())}
    revision = hashlib.sha256(json.dumps({k: v for k, v in pins.items() if k.startswith("src/")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))],
        cwd=context.root, check=True)
    context.lane.mkdir(parents=True, exist_ok=False)
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.financial_lineage_public.v1", pins=pins,
        absolute_pins=absolute, start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T07:13:49Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, cases=CASES, resources=before,
        python_producer_revision=revision, financial_attempt_grants=GRANTS, financial_attempt_slots=9,
        limits=dict(command_seconds=900, source_command_seconds=600, control_seconds=120,
            source_rss_bytes=512 * 1024**2, rss_bytes=2 * 1024**3,
            scratch_bytes=512 * 1024**2, retained_bytes=32 * 1024**2),
        cleanup_inventory=[str(path.relative_to(context.root)) for path in context.roots],
        predecessors=[PRIOR,FAILED,COLD_FAILED,AST_FAILED,PREFIX_FAILED,IMPORT_FAILED,CLOCK_FAILED], prior_command_seconds=spent(context),
        reused_nodes=[],
        previous_actual_native_invocations=5, released_unused_reserved_slots=2,
        reused_native_build=True, native_build_authorized=False, optimizer_proposals=0, installed_core_proof=False))
    verify(context)
    return dict(status="SEALED_PUBLIC_LINEAGE_EXACT_WHEEL_NINE_ATTEMPTS", resources=before)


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
        for prior in (PRIOR,FAILED,COLD_FAILED,AST_FAILED,PREFIX_FAILED,IMPORT_FAILED,CLOCK_FAILED):
            class Previous(Context):
                @property
                def lane(self): return self.root / prior
            previous = cleanup(Previous(),verify_seal=lambda _:verify(context),
                resource_state=lambda _:resources(context),
                debit=lambda *_args,**_kwargs:spent(context,permit_failure=True))
            if previous["status"] != "PASS_HOST_VERIFIED_CLEANUP":
                raise SystemExit(json.dumps(previous,sort_keys=True))
        value = cleanup(context,verify_seal=verify,resource_state=resources,debit=spent)
    elif sys.argv[1] == "seal": value = seal(context)
    else:
        from .lineage167_public_run import run
        from .domains166_signal import run_guarded
        value = run_guarded(lambda: run(context, sys.argv[1]))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
