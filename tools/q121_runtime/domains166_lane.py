"""Finite source/cold admission for remaining domain visual projection."""
from datetime import datetime,timezone
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_ingress_native import spent
from .controller_controls_source import allocated

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
PREVIOUS = BASE/"domain166-source-01"
PREVIOUS_LANES = (PREVIOUS,BASE/"domain166-source-02")
ORDER = ("pure","inputs","architecture")
TESTS = ("tests/q12116/test_native_financial_history_views.py","tests/q12116/test_native_financial_packages.py")
DEADLINE = datetime(2026,11,15,1,35,tzinfo=timezone.utc).timestamp()


class Context(Base):
    @property
    def lane(self):
        return BASE/"domain166-source-03"

    @property
    def tests(self):
        return (TESTS[1],)

    def command(self,name):
        if name not in ORDER:
            raise ValueError("registered source/cold domain command required")
        prefix = [self.python,"-B","-X","pycache_prefix="+str(self.roots[3]/"bytecode")]
        return prefix+["tools/check_module_architecture.py"] if name == "architecture" else prefix+[
            "-m","tools.q121_runtime.domains166_worker",name]

    def rss_limit(self,_):
        return 512*1024**2


def resources(context,*,entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))
    folders = (*PREVIOUS_LANES,context.lane)
    scratch,retained = sum(allocated(p/"scratch") for p in folders),sum(q.retained_bytes(p) for p in folders)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(96*1024**2 if entry else 0) or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 32*1024**2):
        raise ValueError("DOMAIN166_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                scratch_bytes=scratch,retained_bytes=retained)


def verify(context):
    seal = json.loads((context.lane/"seal.json").read_bytes())
    if seal["commands"] != {n:context.command(n) for n in ORDER}:
        raise ValueError("domain source command drift")
    for name,sha in seal["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("domain source/input pin drift: "+name)
    return seal


def prior_source():
    changed = {"tools/q121_runtime/domains166_lane.py":"lane-before.py",
               TESTS[1]:"package-tests-before.py",
               "src/quantbt/viz/domain_financial_packages.py":"packages-before.py"}
    seconds = 0.
    for folder in PREVIOUS_LANES:
        old = json.loads((folder/"seal.json").read_bytes())
        for name,sha in old["pins"].items():
            candidates = [p/changed[name] for p in PREVIOUS_LANES] if name in changed else []
            if not any(path.is_file() and q.digest(path) == sha for path in (ROOT/name,*candidates)):
                raise ValueError("original domain source custody drift: "+name)
        cleanup = json.loads((folder/"cleanup/receipt.json").read_bytes())
        if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("predecessor host cleanup required")
        seconds += spent(type("Prior",(),{"lane":folder})(),permit_failure=True)+cleanup["wall_seconds"]
    receipt = json.loads((PREVIOUS/"commands/pure/receipt.json").read_bytes())
    result = json.loads((PREVIOUS/"commands/pure/test-results.json").read_bytes())
    boundary = json.loads((PREVIOUS/"commands/pure/boundary.json").read_bytes())
    passed = [r["nodeid"] for r in result["reports"] if r["when"] == "call" and r["outcome"] == "passed"]
    failed = [r for r in result["reports"] if r["outcome"] != "passed"]
    if (receipt["status"] != "FAIL_RETAINED" or not receipt["source_unchanged"]
            or len(passed) != 193 or len(failed) != 1 or failed[0]["when"] != "call"
            or not failed[0]["nodeid"].endswith("::test_leg_fields_and_completion_stay_in_original_units_without_pnl")
            or result["collection_errors"] or result["boundary_denials"] or any(boundary.values())):
        raise ValueError("exact193PASS/one fixtureFAIL and clean source boundary required")
    passed = [n for n in passed if n.startswith(TESTS[0]+"::")]
    if len(passed) != 192:
        raise ValueError("exact192unchanged history/dispatch nodes required")
    second = json.loads((PREVIOUS_LANES[-1]/"commands/pure/receipt.json").read_bytes())
    if second["status"] != "PASS" or not second["source_unchanged"] or second["result"]["passed"] != 15:
        raise ValueError("source02original15PASS required, package coverage now invalidated")
    return dict(passed=passed,remaining=[TESTS[1]],seconds=seconds,
                basis="UNCHANGED_HISTORY_AND_DISPATCH_HASHES_PACKAGE_FILE_REQUALIFIED_IN_FULL")


def seal(context):
    from .domains166_inputs import input_pins
    if context.lane.exists() or time.time()+60 >= DEADLINE:
        raise ValueError("fresh bounded source lane required before deadline")
    names = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,"tools/check_module_architecture.py",
        "contracts/module_ownership.json","pyproject.toml","uv.lock",
        "docs/upgrades/q121-16/DOMAIN_VISUAL_COMPLETION_SOURCE_ADMISSION.md",
        "docs/upgrades/q121-16/DOMAIN_PACKET_ROSTER_SUCCESSOR.md",
        "docs/upgrades/q121-16/DOMAIN_PACKAGE_SELECTOR_SUCCESSOR.md",
        "docs/upgrades/q121-16/DOMAIN_PACKAGE_SCHEMA_SUCCESSOR.md"],cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    if any(not (ROOT/n).is_file() for n in TESTS):
        raise ValueError("complete authored test roster required before seal")
    pins.update(input_pins(ROOT))
    reuse = prior_source()
    for folder in PREVIOUS_LANES:
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    previous = BASE/"domain166-source-01-prelaunch"
    for path in previous.iterdir():
        pins[str(path.relative_to(ROOT))] = q.digest(path)
    prior = json.loads((previous/"failure.json").read_bytes())["tool_reported_wall_seconds"]+reuse["seconds"]
    python = Path(context.python).resolve()
    pins[str(python)] = q.digest(python)
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    before = resources(context,entry=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121166.domain_source.v1",start=time.time(),deadline=DEADLINE,
        pins=pins,commands={n:context.command(n) for n in ORDER},tests=context.tests,reused_source=reuse,resources=before,
        limits=dict(command_seconds=600,per_command_seconds=180,rss_bytes=512*1024**2,
                    scratch_bytes=64*1024**2,retained_bytes=32*1024**2),
        financial_invocations=0,figure_allocations=0,prior_prelaunch_seconds=prior,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_ZERO_FINANCE_DOMAIN_SOURCE",pins=len(pins))


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "seal":
        result = seal(context)
    else:
        from .controller_native import run
        run.ORDER,run.WITNESSES,run.verify,run.resources,run.spent = ORDER,(),verify,resources,spent
        run.available_seconds = lambda c:min(180,600-spent(c)-verify(c)["prior_prelaunch_seconds"]-30,
                                            verify(c)["deadline"]-time.time()-30)
        result = run.run(sys.argv[1],context)
    print(json.dumps(result,sort_keys=True),flush=True)
    raise SystemExit(result["status"].startswith("FAIL"))
