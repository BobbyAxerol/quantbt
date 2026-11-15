"""Separate source and finite actual-public-result cold-render admission."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .controller_ingress_native import spent

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
FONT = Path("/root/.cache/matplotlib/fontlist-v390.json")
TESTS = ("tests/q12116/test_final166_projection_guard.py",)
SOURCE_ORDER = ("pure","plan","architecture")
DEADLINE = datetime(2026,11,15,3,4,59,tzinfo=timezone.utc).timestamp()
PREVIOUS_SOURCE = BASE/"final166-visual-source-01"
PREVIOUS_RUNTIME = BASE/"final166-visual-runtime-01"


class Context(Base):
    def __init__(self,mode):
        super().__init__()
        if mode not in {"source","runtime"}: raise ValueError("exact final visual mode required")
        object.__setattr__(self,"mode",mode)

    @property
    def lane(self): return BASE/f"final166-visual-{self.mode}-02"

    @property
    def tests(self): return TESTS

    @property
    def order(self):
        if self.mode == "source": return SOURCE_ORDER
        plan = json.loads((Context("source").lane/"plan.json").read_bytes())
        return tuple(f"batch-{i+1:02d}" for i in range(len(plan["batches"])))+("reconcile",)

    def command(self,name):
        if name not in self.order: raise ValueError("registered final visual command required")
        prefix = [self.python,"-B"]
        return prefix+["tools/check_module_architecture.py"] if name == "architecture" else prefix+[
            "-m","tools.q121_runtime.final166_visual_worker",name]

    def environment(self,name,inherited=None):
        env = super().environment(name,inherited)
        env.update(Q121_FINAL_VISUAL_MODE=self.mode,MPLBACKEND="Agg")
        return env

    def rss_limit(self,_): return (512 if self.mode == "source" else 1024)*1024**2


def resources(context,*,entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    folders = tuple(BASE.glob("final166-visual-*-*"))
    scratch = sum(allocated(p/"scratch") for p in folders)
    retained = sum(q.retained_bytes(p) for p in folders)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(136*1024**2 if entry else 0) or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 72*1024**2
            or q.retained_bytes(Context("source").lane) > 8*1024**2
            or q.retained_bytes(Context("runtime").lane) > 64*1024**2):
        raise ValueError("FINAL166_PUBLIC_RENDER_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                scratch_bytes=scratch,retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in context.order}: raise ValueError("final public visual command drift")
    for name,sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("final public visual dependency changed: "+name)
    if value["runtime"]["interpreter"] != str(Path(context.python).resolve()) or value["runtime"]["python_version"] != sys.version:
        raise ValueError("final public visual interpreter drift")
    return value


def seal(context):
    if context.lane.exists(): raise ValueError("fresh final public visual lane required")
    old_runtime = json.loads((PREVIOUS_RUNTIME/"seal.json").read_bytes())
    deadline = DEADLINE if context.mode == "source" else old_runtime["deadline"]
    if time.time()+60 >= deadline: raise ValueError("final visual admission expired")
    producer = BASE/"domain166-producer-runtime-01"
    done = json.loads((producer/"result.json").read_bytes())
    if done["status"] != "PASS_TWO_PUBLIC_PRODUCERS_ACCOUNTING_AND_FULL_COLD_RESULT" or done["public_financial_invocations"] != 2:
        raise ValueError("both accepted public producers required")
    if json.loads((producer/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("producer host cleanup required")
    if context.mode == "runtime":
        source = Context("source"); verify(source)
        for name in SOURCE_ORDER:
            row = json.loads((source.lane/"commands"/name/"receipt.json").read_bytes())
            if row["status"] != "PASS" or not row["source_unchanged"]: raise ValueError("all final public source gates required")
        if json.loads((source.lane/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("final visual source host cleanup required")
    names = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,"tests/q12116/test_final166_visual_inputs.py",
        "contracts/module_ownership.json","tools/check_module_architecture.py",
        "pyproject.toml","uv.lock","docs/upgrades/q121-16/FINAL_PUBLIC_VISUAL_ADMISSION.md",
        "docs/upgrades/q121-16/FINAL_PUBLIC_PROJECTION_GUARD_RECOVERY.md"],cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    changes = {"tools/q121_runtime/final166_visual_lane.py":"lane-before.py",
               "tools/q121_runtime/final166_visual_render.py":"render-before.py"}
    old = json.loads((PREVIOUS_SOURCE/"seal.json").read_bytes())
    for name,sha in old["pins"].items():
        path = PREVIOUS_SOURCE/changes[name] if name in changes else ROOT/name
        if q.digest(path) != sha: raise ValueError("original visual source custody drift: "+name)
    prior = sum(json.loads(p.read_bytes())["wall_seconds"] for folder in (PREVIOUS_SOURCE,PREVIOUS_RUNTIME)
                for p in (folder/"commands").glob("*/receipt.json"))
    reused = json.loads((PREVIOUS_SOURCE/"commands/pure/test-results.json").read_bytes())
    if reused["exit_code"] or reused["nonpass"] or len(reused["collected"]) != 6:
        raise ValueError("six exact unchanged input/census nodes required")
    if list(PREVIOUS_RUNTIME.glob("commands/*/allocations/*.json")) or list((PREVIOUS_RUNTIME/"requests").glob("*/result.json")):
        raise ValueError("original render failure must have zero Figures/qualified requests")
    for folder in (PREVIOUS_SOURCE,PREVIOUS_RUNTIME):
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    for folder in ((producer,Context("source").lane) if context.mode == "runtime" else (producer,)):
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    from .visual166_runtime import inventory
    runtime = inventory(context.python,FONT); pins.update(runtime["pins"]); pins[str(FONT)] = q.digest(FONT)
    before = resources(context,entry=True)
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121166.final_public_visual.v1",mode=context.mode,
        first_main_read="2026-11-15T02:34:59Z",start=time.time(),deadline=deadline,pins=pins,runtime=runtime,
        resources=before,commands={n:context.command(n) for n in context.order},tests=TESTS,financial_invocations=0,
        preparation_reserve_seconds=60.,preparation_reserve_is_not_measured_cost=True,
        prior_command_seconds=prior,reused_input_nodes=6,
        figure_limit=0 if context.mode == "source" else 128,
        limits=dict(command_seconds=600 if context.mode == "source" else 1800,rss_bytes=context.rss_limit(None),
            scratch_bytes=64*1024**2,retained_bytes=(8 if context.mode == "source" else 64)*1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_FINAL_PUBLIC_VISUAL_"+context.mode.upper(),pins=len(pins))


if __name__ == "__main__":
    context = Context(sys.argv[1])
    if sys.argv[2] == "seal": value = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER,run.WITNESSES,run.verify,run.resources,run.spent = context.order,(),verify,resources,spent
        run.available_seconds = lambda c:min(180 if c.mode == "source" else 300,
            verify(c)["limits"]["command_seconds"]-spent(c)-60-30-verify(c)["prior_command_seconds"],
            verify(c)["deadline"]-time.time()-30)
        value = run_guarded(lambda:run.run(sys.argv[2],context))
    print(json.dumps(value,sort_keys=True),flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
