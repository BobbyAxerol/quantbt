"""Gated source/cold-only economics of five already captured accounts."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_controls_source import allocated
from .controller_native.context import Context as Base
from .controller_ingress_native import spent

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
ORDER = ("pure", "analysis", "architecture")
TESTS = ("tests/q12116/test_joint166_apf_inputs.py", "tests/q12116/test_joint166_footprint.py")
DEADLINE = datetime(2026, 11, 14, 23, 58, tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self):
        return BASE/"joint-economics-01"

    @property
    def roots(self):
        return tuple(self.lane/"scratch"/n for n in ("cargo", "ffi-tests", "native", "pytest"))

    @property
    def tests(self):
        return TESTS

    def command(self, name):
        if name not in ORDER:
            raise ValueError("registered cold economics command required")
        return super().command(name) if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.joint166_economics_worker", name]

    def rss_limit(self, name):
        return (2048 if name == "analysis" else 512)*1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane/"scratch"), q.retained_bytes(context.lane)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(96*1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 32*1024**2):
        raise ValueError("COLD_ECONOMICS_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, retained_bytes=retained, scratch_bytes=scratch)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in ORDER}:
        raise ValueError("cold economics command drift")
    for name, sha in value["pins"].items():
        p = ROOT/name
        if p.is_symlink() or not p.is_file() or q.digest(p) != sha:
            raise ValueError("cold economics source/financial evidence drift: "+name)
    return value


def seal(context):
    from . import joint166_long_lane as original
    original.verify(original.Context("runtime"))
    result = json.loads((BASE/"joint-long-runtime-02/result.json").read_bytes())
    if result["status"] != "PASS_FIVE_LONG_ACCOUNTS_ECONOMICS_PENDING" or context.lane.exists():
        raise ValueError("five complete accounts and fresh cold lane required")
    if time.time()+60 >= DEADLINE:
        raise ValueError("cold economics admission expired")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "docs/upgrades/q121-16/JOINT_ECONOMICS_COLD_ADMISSION.md"], cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    for folder in (BASE/"joint-long-runtime-01", BASE/"joint-long-runtime-02", BASE/"joint-long-source-03",
                   BASE/"joint-pilot-runtime-01/inputs", BASE/"joint-pilot-runtime-01/commands/prepare"):
        for p in folder.rglob("*"):
            if p.is_file() and not p.is_relative_to(folder/"scratch"):
                pins[str(p.relative_to(ROOT))] = q.digest(p)
    for p in (BASE/"packet-b-fx-f1-01/reference-pack.json", BASE/"packet-b-native-schedules-02/schedules.json"):
        pins[str(p.relative_to(ROOT))] = q.digest(p)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json", dict(schema="quantbt.joint166.cold_economics_lane.v1",
        started_at=time.time(), deadline=DEADLINE, known_at_ns=time.time_ns(), pins=pins,
        commands={n:context.command(n) for n in ORDER}, resources=resources(context, entry=True),
        financial_invocations=0, tests=TESTS, limits=dict(command_seconds=600, per_command=300)))
    return dict(status="SEALED_COLD_ONLY", pins=len(pins))


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "seal":
        value = seal(context)
    else:
        from .controller_native import run
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c:min(300, 600-spent(c)-30, verify(c)["deadline"]-time.time()-30)
        value = run.run(sys.argv[1], context)
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
