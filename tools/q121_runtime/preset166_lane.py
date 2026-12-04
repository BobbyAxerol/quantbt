"""Four remaining preset identities; no new execution, source then cold render."""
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
from .final166_visual_lane import verify

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
FONT = Path("/root/.cache/matplotlib/fontlist-v390.json")
TESTS = ("tests/q12116/test_preset166_resource_caps.py",)
REUSED_TESTS = ("tests/q12116/test_preset166_inputs.py","tests/q12116/test_preset166_render_dispatch.py")
SOURCE_ORDER = ("pure","plan","architecture")
DEADLINE = datetime(2026,11,15,3,37,6,tzinfo=timezone.utc).timestamp()
OPTION_RUNTIME = BASE/"options166-label-runtime-01"
PREVIOUS = BASE/"preset166-source-01"


class Context(Base):
    def __init__(self,mode):
        super().__init__()
        if mode not in {"source","runtime"}: raise ValueError("exact preset completion mode required")
        object.__setattr__(self,"mode",mode)

    @property
    def lane(self): return BASE/f"preset166-{self.mode}-02"

    @property
    def tests(self): return TESTS

    @property
    def order(self):
        if self.mode == "source": return SOURCE_ORDER
        value = json.loads((Context("source").lane/"plan.json").read_bytes())
        return tuple(f"batch-{i+1:02d}" for i in range(len(value["batches"])))+("reconcile",)

    def command(self,name):
        if name not in self.order: raise ValueError("registered four-preset command required")
        base = [self.python,"-B"]
        return base+["tools/check_module_architecture.py"] if name == "architecture" else base+[
            "-m","tools.q121_runtime.preset166_worker",name]

    def environment(self,name,inherited=None):
        value = super().environment(name,inherited)
        value.update(Q121_PRESET_MODE=self.mode,MPLBACKEND="Agg")
        return value

    def rss_limit(self,_): return (512 if self.mode == "source" else 1024)*1024**2


def resources(context,*,entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    roots = tuple(BASE.glob("preset166-*-*"))
    scratch = sum(allocated(p/"scratch") for p in roots)
    retained = sum(q.retained_bytes(p) for p in roots)
    phase_retained = sum(q.retained_bytes(p) for p in BASE.iterdir() if p.is_dir())
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(136*1024**2 if entry else 0) or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 72*1024**2
            or sum(q.retained_bytes(p) for p in roots if "-source-" in p.name) > 8*1024**2
            or q.retained_bytes(Context("runtime").lane) > 64*1024**2
            or phase_retained > 512*1024**2):
        raise ValueError("PRESET166_COMPLETION_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                scratch_bytes=scratch,retained_bytes=retained,phase_retained_bytes=phase_retained)


def seal(context):
    if context.lane.exists(): raise ValueError("fresh four-preset lane required")
    result = json.loads((OPTION_RUNTIME/"result.json").read_bytes())
    if result["status"] != "PASS_TWO_ACTUAL_PUBLIC_RESULT_VISUALS" or result["figure_instances"] != 88:
        raise ValueError("complete option/intrabar visual reconciliation required")
    if json.loads((OPTION_RUNTIME/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("current option scratch must be cleaned before next source seal")
    deadline = DEADLINE if context.mode == "source" else time.time()+2700
    if time.time()+60 >= deadline: raise ValueError("four-preset source admission expired")
    if context.mode == "runtime":
        source = Context("source"); verify(source)
        for name in SOURCE_ORDER:
            row = json.loads((source.lane/"commands"/name/"receipt.json").read_bytes())
            if row["status"] != "PASS" or not row["source_unchanged"]: raise ValueError("all four-preset source gates required")
        if json.loads((source.lane/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("four-preset source host cleanup required")
    names = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,*REUSED_TESTS,"contracts/module_ownership.json","tools/check_module_architecture.py",
        "pyproject.toml","uv.lock","docs/upgrades/q121-16/PRESET_SOURCE_REGISTRATION.md",
        "docs/upgrades/q121-16/FINAL_PRESET_COMPLETION_ADMISSION.md",
        "docs/upgrades/q121-16/PRESET_RETAINED_FOOTPRINT_ADMISSION.md",
        "docs/upgrades/q121-16/PRESET_RUNTIME_RETENTION_GUARD_RECOVERY.md"],cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    old = json.loads((PREVIOUS/"seal.json").read_bytes())
    for name,sha in old["pins"].items():
        path = PREVIOUS/"lane-before.py" if name == "tools/q121_runtime/preset166_lane.py" else ROOT/name
        if q.digest(path) != sha: raise ValueError("original preset source/proof custody drift: "+name)
    tests = json.loads((PREVIOUS/"commands/pure/test-results.json").read_bytes())
    if tests["exit_code"] or tests["nonpass"] or tests["collection_errors"] or len(tests["collected"]) != 40:
        raise ValueError("exact unchanged40input/dispatch PASS required")
    cleanup = json.loads((PREVIOUS/"cleanup/receipt.json").read_bytes())
    if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP": raise ValueError("original preset source cleanup required")
    prior = cleanup["wall_seconds"]+sum(json.loads(p.read_bytes())["wall_seconds"] for p in PREVIOUS.glob("commands/*/receipt.json"))
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS/"scratch"): pins[str(path.relative_to(ROOT))] = q.digest(path)
    from .preset166_inputs import input_pins
    pins.update(input_pins(ROOT))
    for folder in ((OPTION_RUNTIME,Context("source").lane) if context.mode == "runtime" else (OPTION_RUNTIME,)):
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    from .visual166_runtime import inventory
    runtime = inventory(context.python,FONT); pins.update(runtime["pins"]); pins[str(FONT)] = q.digest(FONT)
    before = resources(context,entry=True)
    if before["phase_retained_bytes"]+(72*1024**2 if context.mode == "source" else 64*1024**2) > 512*1024**2:
        raise ValueError("whole-phase retained forecast does not fit512MiB before launch")
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121166.remaining_presets.v1",mode=context.mode,
        first_main_read="2026-11-15T03:07:06Z",start=time.time(),deadline=deadline,pins=pins,runtime=runtime,
        commands={n:context.command(n) for n in context.order},tests=TESTS,resources=before,
        reused_pure_nodes=40,prior_command_seconds=prior,
        figure_limit=0 if context.mode == "source" else 128,financial_invocations=0,
        limits=dict(command_seconds=600 if context.mode == "source" else 1800,rss_bytes=context.rss_limit(None),
            scratch_bytes=64*1024**2,retained_bytes=(8 if context.mode == "source" else 64)*1024**2,
            phase_retained_bytes=512*1024**2),cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_FOUR_PRESET_"+context.mode.upper(),pins=len(pins))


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
