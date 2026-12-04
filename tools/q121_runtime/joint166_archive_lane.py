"""Sealed zero-account source/cold qualification of the explicit archive dialect."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .controller_native.context import Context as Base

ROOT = Path(__file__).resolve().parents[2]
DEADLINE = datetime(2026, 11, 14, 22, 21, tzinfo=timezone.utc).timestamp()
ORDER = ("pure", "architecture")
SUPPORT_TESTS = ("tests/q12116/test_joint166_archive.py", "tests/q12116/test_joint166_archive_v2.py")
TESTS = ("tests/q12116/test_joint166_archive_v2_integrity.py",)
CONTRACT = "docs/upgrades/q121-16/JOINT_LONG_ARCHIVE_V2_SOURCE_CONTRACT.md"


class Context(Base):
    @property
    def lane(self):
        return ROOT/".maturin/q121-16-6/attempt-001/joint-archive-v2-source-06"

    @property
    def order(self):
        return ORDER

    @property
    def tests(self):
        return TESTS

    def rss_limit(self, _):
        return 512*1024**2

    def command(self, name):
        if name not in ORDER:
            raise ValueError("registered archive source command required")
        if name == "architecture":
            return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.joint166_archive_lane", "worker"]


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    roots = tuple(context.lane.parent.glob("joint-archive-v2-source-*"))
    scratch = sum(allocated(root/"scratch") for root in roots)
    retained = sum(q.retained_bytes(root) for root in roots)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(88*1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512*1024**2
            or scratch > 64*1024**2 or retained > 24*1024**2):
        raise ValueError("ARCHIVE_V2_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in ORDER}:
        raise ValueError("archive source command roster drift")
    for name, sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("archive source/evidence drift: "+name)
    return value


def seal(context):
    if context.lane.exists() or time.time()+60 >= DEADLINE:
        raise ValueError("fresh bounded archive source lane required")
    before = resources(context, entry=True)
    previous = context.lane.parent/"joint-archive-v2-source-05"
    old = json.loads((previous/"seal.json").read_bytes())
    copies = {"tools/q121_runtime/joint166_archive_lane.py":previous/"lane-before.py"}
    for name, sha in old["pins"].items():
        path = copies.get(name, ROOT/name)
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("archive predecessor custody drift: "+name)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, *SUPPORT_TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", CONTRACT,
        "docs/upgrades/q121-16/JOINT_ARCHIVE_V2_IMPORT_SUCCESSOR.md",
        "docs/upgrades/q121-16/JOINT_ARCHIVE_V2_PARTIAL_READER_SUCCESSOR.md",
        "docs/upgrades/q121-16/JOINT_ARCHIVE_ARRAY_COUNT_SUCCESSOR.md",
        "docs/upgrades/q121-16/JOINT_ARCHIVE_COUNT_COMPATIBILITY_SUCCESSOR.md",
        "docs/upgrades/q121-16/JOINT_ARCHIVE_METADATA_INTEGRITY_CONTINUATION.md",
        "docs/upgrades/q121-16/JOINT_LONG_ARCHIVE_V2_REVIEW.md",
        "docs/upgrades/q121-16/JOINT_LONG_EMITTER_TIGHTENING_REVIEW.md"], cwd=ROOT).decode().split("\0")
    receipt = json.loads((previous/"commands/pure/receipt.json").read_bytes())
    results = json.loads((previous/"commands/pure/test-results.json").read_bytes())
    if (receipt["status"] != "PASS" or not receipt["source_unchanged"]
            or q.digest(previous/"commands/pure/command.log") != receipt["log_sha256"]
            or len(results["collected"]) != 114 or len(set(results["collected"])) != 114
            or results["nonpass"] or results["collection_errors"] or results["boundary_denials"]):
        raise ValueError("source-05 exactly114source-verified PASS required")
    pins = {name:q.digest(ROOT/name) for name in names if name and (ROOT/name).is_file()}
    for suffix in ("01", "03"):
        folder = context.lane.parent/f"joint-pilot-runtime-{suffix}"/"cases"
        for path in folder.rglob("*"):
            if path.is_file():
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    wheel = context.lane.parent/"joint-audit-native-06/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
    pins[str(wheel.relative_to(ROOT))] = q.digest(wheel)
    for path in previous.rglob("*"):
        if path.is_file() and not path.is_relative_to(previous/"scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir(parents=True)
    q.save(context.lane/"seal.json", dict(schema="quantbt.joint166.archive_v2_source.v1",
        start=time.time(), deadline=DEADLINE, pins=pins, commands={n:context.command(n) for n in ORDER},
        reused=dict(nodes=results["collected"], source_lane=str(previous.relative_to(ROOT)),
                    reason="CODEC_CAPTURE_AND_BOTH_PREVIOUS_TEST_MODULES_UNCHANGED"),
        prior_command_seconds=old.get("prior_command_seconds", 0)+sum(
            json.loads(path.read_bytes())["wall_seconds"]
            for path in (previous/"commands").glob("*/receipt.json"))
            +json.loads((previous/"authored-fixtures.json").read_bytes())["wall_seconds"],
        tests=list(TESTS), resources=before, limits=dict(command_seconds=600, command_max_seconds=180,
            rss_bytes=512*1024**2, scratch_bytes=64*1024**2, retained_bytes=24*1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        financial_invocations=0, native_imports=0))
    return dict(status="SEALED_SOURCE_ONLY", pins=len(pins))


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker":
        verify(context)
        from .packet_native.worker import pure
        raise SystemExit(pure(context))
    if sys.argv[1] == "seal":
        value = seal(context)
    else:
        from .controller_native import run
        debit = lambda ctx:spent(ctx)+verify(ctx)["prior_command_seconds"]
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, debit
        run.available_seconds = lambda ctx:min(180, 600-debit(ctx)-60, DEADLINE-time.time()-60)
        value = run.run(sys.argv[1], context)
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
