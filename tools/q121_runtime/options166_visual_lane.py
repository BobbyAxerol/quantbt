"""Qualified neighbor-label patch and only missing option export continuation."""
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
OLD_SOURCE = BASE/"final166-visual-source-02"
OLD_RUNTIME = BASE/"final166-visual-runtime-02"
PREIMAGE = BASE/"options166-label-preimages-01/domain_geometry-before.py"
FONT = Path("/root/.cache/matplotlib/fontlist-v390.json")
TESTS = ("tests/q12116/test_options166_ylabel.py",)
SOURCE_ORDER = ("pure","plan","architecture")
DEADLINE = datetime(2026,11,15,3,24,45,tzinfo=timezone.utc).timestamp()


class Context(Base):
    def __init__(self,mode):
        super().__init__()
        if mode not in {"source","runtime"}: raise ValueError("exact option geometry mode required")
        object.__setattr__(self,"mode",mode)

    @property
    def lane(self): return BASE/f"options166-label-{self.mode}-01"

    @property
    def tests(self): return TESTS

    @property
    def order(self):
        if self.mode == "source": return SOURCE_ORDER
        value = json.loads((Context("source").lane/"plan.json").read_bytes())
        return tuple(f"batch-{i+1:02d}" for i in range(len(value["batches"])))+("reconcile",)

    def command(self,name):
        if name not in self.order: raise ValueError("registered option geometry command required")
        base = [self.python,"-B"]
        return base+["tools/check_module_architecture.py"] if name == "architecture" else base+[
            "-m","tools.q121_runtime.options166_visual_worker",name]

    def environment(self,name,inherited=None):
        value = super().environment(name,inherited)
        value.update(Q121_OPTIONS_VISUAL_MODE=self.mode,MPLBACKEND="Agg")
        return value

    def rss_limit(self,_): return (512 if self.mode == "source" else 1024)*1024**2


def resources(context,*,entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    folders = (*BASE.glob("final166-visual-*-*"),*BASE.glob("options166-label-*-*"))
    scratch = sum(allocated(p/"scratch") for p in folders)
    retained = sum(q.retained_bytes(p) for p in folders)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(136*1024**2 if entry else 0) or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 72*1024**2
            or q.retained_bytes(Context("source").lane) > 8*1024**2):
        raise ValueError("OPTIONS166_LABEL_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                scratch_bytes=scratch,retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in context.order}: raise ValueError("option geometry command drift")
    for name,sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("option geometry source/evidence drift: "+name)
    return value


def prior_work():
    value = json.loads((OLD_RUNTIME/"seal.json").read_bytes())
    for name,sha in value["pins"].items():
        path = PREIMAGE if name == "src/quantbt/viz/domain_geometry.py" else ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("original qualified public evidence/source drift: "+name)
    paths = [*(BASE.glob("final166-visual-*-*/commands/*/receipt.json")),
             *(BASE.glob("final166-visual-*-*/cleanup/receipt.json")),
             *(BASE.glob("final166-geometry-diagnostic-*/receipt.json")),
             *(BASE.glob("final166-geometry-diagnostic-*/cleanup/receipt.json"))]
    seconds = sum(json.loads(p.read_bytes())["wall_seconds"] for p in paths)
    allocations = [*(BASE.glob("final166-visual-runtime-*/commands/*/allocations/*.json")),
                   *(BASE.glob("final166-geometry-diagnostic-*/allocations/*.json"))]
    figures = sum(int(json.loads(p.read_bytes())["allowed"]) for p in allocations)
    if figures != 40: raise ValueError("exact40prior Figure debits required, not a reset")
    for folder in (OLD_SOURCE,OLD_RUNTIME):
        if json.loads((folder/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("all immediate predecessor scratch must be host-cleaned")
    return dict(seconds=seconds,figures=figures,deadline=value["deadline"],
        source_invalidation="ONLY_DOMAIN_GEOMETRY_NEIGHBOR_LABEL_REPAIR_NATIVE_AND_FINANCE_UNCHANGED")


def seal(context):
    if context.lane.exists(): raise ValueError("fresh option geometry lane required")
    prior = prior_work()
    deadline = DEADLINE if context.mode == "source" else prior["deadline"]
    if time.time()+60 >= deadline: raise ValueError("option geometry admission expired")
    if context.mode == "runtime":
        source = Context("source"); verify(source)
        for name in SOURCE_ORDER:
            row = json.loads((source.lane/"commands"/name/"receipt.json").read_bytes())
            if row["status"] != "PASS" or not row["source_unchanged"]: raise ValueError("all label source gates required")
        if json.loads((source.lane/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("label source host cleanup required")
        prior["seconds"] += sum(json.loads(p.read_bytes())["wall_seconds"] for p in source.lane.glob("commands/*/receipt.json"))
        prior["seconds"] += json.loads((source.lane/"cleanup/receipt.json").read_bytes())["wall_seconds"]
        prior["figures"] += json.loads((source.lane/"source-figures.json").read_bytes())["started"]
    names = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,"contracts/module_ownership.json","tools/check_module_architecture.py",
        "pyproject.toml","uv.lock","docs/upgrades/q121-16/OPTIONS_LABEL_SOURCE_AND_RENDER_ADMISSION.md",
        "docs/upgrades/q121-16/OPTIONS_GEOMETRY_DIAGNOSIS_AND_FIX_DESIGN.md"],cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    pins[str(PREIMAGE.relative_to(ROOT))] = q.digest(PREIMAGE)
    for folder in (OLD_SOURCE,OLD_RUNTIME,BASE/"domain166-producer-runtime-01",Context("source").lane):
        if folder == context.lane: continue
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    from .visual166_runtime import inventory
    runtime = inventory(context.python,FONT); pins.update(runtime["pins"]); pins[str(FONT)] = q.digest(FONT)
    before = resources(context,entry=True)
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121166.options_label_successor.v1",mode=context.mode,
        first_main_read="2026-11-15T02:54:45Z",start=time.time(),deadline=deadline,pins=pins,prior=prior,
        runtime=runtime,commands={n:context.command(n) for n in context.order},tests=TESTS,resources=before,
        figure_limit=8 if context.mode == "source" else 128,financial_invocations=0,
        limits=dict(command_seconds=600 if context.mode == "source" else 1800,rss_bytes=context.rss_limit(None),
            scratch_bytes=64*1024**2,combined_retained_bytes=72*1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_OPTIONS_LABEL_"+context.mode.upper(),pins=len(pins),prior=prior)


if __name__ == "__main__":
    context = Context(sys.argv[1])
    if sys.argv[2] == "seal": result = seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER,run.WITNESSES,run.verify,run.resources,run.spent = context.order,(),verify,resources,spent
        run.available_seconds = lambda c:min(180 if c.mode == "source" else 300,
            verify(c)["limits"]["command_seconds"]-spent(c)-60-30-verify(c)["prior"]["seconds"],
            verify(c)["deadline"]-time.time()-30)
        result = run_guarded(lambda:run.run(sys.argv[2],context))
    print(json.dumps(result,sort_keys=True),flush=True)
    raise SystemExit(result["status"].startswith("FAIL"))
