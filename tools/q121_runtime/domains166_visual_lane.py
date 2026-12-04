"""Separate finite source and runtime lanes for actual native cold plotting."""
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
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .visual166_runtime import inventory

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
INPUT_LANE = BASE/"domain166-source-03"
FONT = Path("/root/.cache/matplotlib/fontlist-v390.json")
TESTS = ("tests/q12116/test_domain166_signal.py",)
REUSED_TESTS = ("tests/q12116/test_domain166_render_plan.py","tests/q12116/test_domain166_nav_axis.py")
PREVIOUS = BASE/"domain166-render-source-01"
PREVIOUS_SOURCE = (PREVIOUS,BASE/"domain166-render-source-02")
PREVIOUS_RUNTIME = BASE/"domain166-render-runtime-01"
SOURCE_ORDER = ("pure","plan","architecture")
SOURCE_DEADLINE = datetime(2026,11,15,1,55,tzinfo=timezone.utc).timestamp()


class Context(Base):
    def __init__(self,mode):
        super().__init__()
        if mode not in {"source","runtime"}: raise ValueError("exact cold visual mode required")
        object.__setattr__(self,"mode",mode)

    @property
    def lane(self):
        return BASE/f"domain166-render-{self.mode}-{'03' if self.mode == 'source' else '02'}"

    @property
    def tests(self):
        return TESTS

    @property
    def order(self):
        if self.mode == "source": return SOURCE_ORDER
        plan = json.loads((Context("source").lane/"plan.json").read_bytes())
        return tuple(f"batch-{i+1:02d}" for i in range(len(plan["batches"])))+("reconcile",)

    def command(self,name):
        if name not in self.order: raise ValueError("exact cold visual command required")
        prefix = [self.python,"-B","-X","pycache_prefix="+str(self.roots[3]/"bytecode")]
        return prefix+["tools/check_module_architecture.py"] if name == "architecture" else prefix+[
            "-m","tools.q121_runtime.domains166_visual_worker",name]

    def environment(self,name,inherited=None):
        env = super().environment(name,inherited)
        env.update(Q121_DOMAIN_VISUAL_MODE=self.mode,MPLBACKEND="Agg")
        return env

    def rss_limit(self,_):
        return 512*1024**2


def resources(context,*,entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    folders = tuple(BASE.glob("domain166-render-*-*"))
    scratch,retained = sum(allocated(p/"scratch") for p in folders),sum(q.retained_bytes(p) for p in folders)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(192*1024**2 if entry else 0) or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 144*1024**2
            or sum(q.retained_bytes(p) for p in folders if "-source-" in p.name) > 16*1024**2
            or sum(q.retained_bytes(p) for p in folders if "-runtime-" in p.name) > 128*1024**2):
        raise ValueError("DOMAIN166_RENDER_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                retained_bytes=retained,scratch_bytes=scratch)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in context.order}:
        raise ValueError("native cold visual command identity drift")
    for name,sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("native cold visual dependency changed: "+name)
    if value["runtime"]["interpreter"] != str(Path(context.python).resolve()) or value["runtime"]["python_version"] != sys.version:
        raise ValueError("native cold visual interpreter changed")
    return value


def completed_input_source():
    changed = {"src/quantbt/viz/domain_renderer.py":"renderer-before.py",
               "tools/q121_runtime/visual166_oracle.py":"oracle-before.py"}
    old = json.loads((INPUT_LANE/"seal.json").read_bytes())
    for name,sha in old["pins"].items():
        path = PREVIOUS/changed[name] if name in changed else ROOT/name
        if not path.is_file() or q.digest(path) != sha:
            raise ValueError("input projection original source custody drift: "+name)
    for name,variable in (("src/quantbt/viz/domain_renderer.py","absolute_nav"),
                           ("tools/q121_runtime/visual166_oracle.py","absolute")):
        before = ast.parse((PREVIOUS/changed[name]).read_text())
        after = ast.parse((ROOT/name).read_text())
        for tree in (before,after):
            nodes = [n for n in ast.walk(tree) if isinstance(n,ast.Assign)
                     and any(isinstance(t,ast.Name) and t.id == variable for t in n.targets)]
            if len(nodes) != 1: raise ValueError("exact named absolute-axis assignment required")
            expression = ast.unparse(nodes[0].value)
            expected = "panel.key in {'equity', 'native_history:nav'} or panel.key.endswith((':unit', ':physical'))" if tree is after else "panel.key == 'equity' or panel.key.endswith((':unit', ':physical'))"
            if expression != expected: raise ValueError("axis predicate change exceeds exact native NAV key")
            nodes[0].value = ast.Constant(value=None)
        if ast.dump(before,include_attributes=False) != ast.dump(after,include_attributes=False):
            raise ValueError("source change exceeds native NAV absolute predicate")
    for name in ("pure","inputs","architecture"):
        value = json.loads((INPUT_LANE/"commands"/name/"receipt.json").read_bytes())
        if value["status"] != "PASS" or not value["source_unchanged"]:
            raise ValueError("current native projection source gates required")
    if json.loads((INPUT_LANE/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
        raise ValueError("current projection source host cleanup required")


def previous_source():
    changed = {"tools/q121_runtime/domains166_visual_lane.py":"lane-before.py",
               "tools/q121_runtime/domains166_visual_worker.py":"worker-before.py",
               "src/quantbt/viz/domain_renderer.py":"renderer-before.py",
               "tools/q121_runtime/visual166_oracle.py":"oracle-before.py"}
    seconds = 0.
    for folder,count in zip(PREVIOUS_SOURCE,(58,16),strict=True):
        value = json.loads((folder/"seal.json").read_bytes())
        for name,sha in value["pins"].items():
            candidates = [p/changed[name] for p in PREVIOUS_SOURCE] if name in changed else []
            if not any(path.is_file() and q.digest(path) == sha for path in (ROOT/name,*candidates)):
                raise ValueError("visual predecessor source custody drift: "+name)
        pure = json.loads((folder/"commands/pure/test-results.json").read_bytes())
        if pure["exit_code"] or pure["nonpass"] or pure["collection_errors"] or len(pure["collected"]) != count:
            raise ValueError("exact58+16unchanged source PASS required")
        cleanup = json.loads((folder/"cleanup/receipt.json").read_bytes())
        if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP": raise ValueError("predecessor cleanup required")
        seconds += spent(type("Prior",(),{"lane":folder})())+cleanup["wall_seconds"]
    return dict(passed=74,fresh=False,seconds=seconds,
        basis="EXACT_TEST_DEPENDENCY_HASHES_RENDERER_ORACLE_NAV_ONLY_AST_DELTA")


def prior_runtime():
    path = PREVIOUS_RUNTIME/"commands/batch-02/interruption-reconciliation.json"
    value = json.loads(path.read_bytes())
    if value["status"] != "INTERRUPTED_UNCERTIFIED_RETAINED" or value["conservative_command_debit_seconds"] != 300:
        raise ValueError("terminal interruption custody required")
    for name,sha in value["pins"].items():
        if q.digest(ROOT/name) != sha: raise ValueError("original interruption custody drift")
    cleanup = json.loads((PREVIOUS_RUNTIME/"cleanup/receipt.json").read_bytes())
    if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP": raise ValueError("interrupted lane host cleanup required")
    first = json.loads((PREVIOUS_RUNTIME/"commands/batch-01/receipt.json").read_bytes())
    if first["status"] != "PASS" or not first["source_unchanged"]: raise ValueError("first completed request required")
    original = json.loads((PREVIOUS_RUNTIME/"seal.json").read_bytes())
    return dict(seconds=first["wall_seconds"]+300+cleanup["wall_seconds"],deadline=original["deadline"],
        figure_debits=36,qualified_figures=18,actual_interrupted_seconds=None,
        interrupted_cost_basis="CONSERVATIVE_FULL300S_TIMEOUT_NOT_MEASURED_WALL")


def seal(context):
    if context.lane.exists(): raise ValueError("fresh cold public visual lane required")
    completed_input_source()
    if context.mode == "runtime":
        source = Context("source"); verify(source)
        for name in SOURCE_ORDER:
            value = json.loads((source.lane/"commands"/name/"receipt.json").read_bytes())
            if value["status"] != "PASS" or not value["source_unchanged"]:
                raise ValueError("whole source/plan/architecture PASS required before render")
        if json.loads((source.lane/"cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("source host cleanup required before render")
    start = time.time()
    prior = prior_runtime()
    deadline = SOURCE_DEADLINE if context.mode == "source" else prior["deadline"]
    if start+60 >= deadline: raise ValueError("cold visual admission expired")
    names = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,*REUSED_TESTS,"contracts/module_ownership.json","tools/check_module_architecture.py",
        "pyproject.toml","uv.lock","docs/upgrades/q121-16/DOMAIN_VISUAL_RENDER_ADMISSION.md",
        "docs/upgrades/q121-16/DOMAIN_NAV_AUTOSCALE_SUCCESSOR.md",
        "docs/upgrades/q121-16/DOMAIN_RENDER_INTERRUPTION_SUCCESSOR.md"],cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    from .domains166_inputs import input_pins
    pins.update(input_pins(ROOT))
    reuse = previous_source()
    folders = (INPUT_LANE,*PREVIOUS_SOURCE,PREVIOUS_RUNTIME)
    if context.mode == "runtime": folders += (Context("source").lane,)
    for folder in folders:
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    runtime = inventory(context.python,FONT)
    pins.update(runtime["pins"]); pins[str(FONT)] = q.digest(FONT)
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    before = resources(context,entry=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121166.native_visual.v1",mode=context.mode,
        start=start,deadline=deadline,pins=pins,commands={n:context.command(n) for n in context.order},
        runtime=runtime,resources=before,tests=TESTS,financial_invocations=0,reused_source=reuse,prior_runtime=prior,
        figure_limit=0 if context.mode == "source" else 208,
        limits=dict(command_seconds=600 if context.mode == "source" else 1800,per_command_seconds=180 if context.mode == "source" else 300,
            rss_bytes=512*1024**2,scratch_bytes=64*1024**2,retained_bytes=16*1024**2 if context.mode == "source" else 128*1024**2),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_NATIVE_COLD_VISUAL_"+context.mode.upper(),pins=len(pins))


if __name__ == "__main__":
    context = Context(sys.argv[1])
    if sys.argv[2] == "seal": value = seal(context)
    else:
        from .controller_native import run
        run.ORDER,run.WITNESSES,run.verify,run.resources,run.spent = context.order,(),verify,resources,spent
        run.available_seconds = lambda c:min(180 if c.mode == "source" else 300,
            verify(c)["limits"]["command_seconds"]-spent(c)-verify(c)["reused_source" if c.mode == "source" else "prior_runtime"]["seconds"]-30,
            verify(c)["deadline"]-time.time()-30)
        from .domains166_signal import run_guarded
        value = run_guarded(lambda:run.run(sys.argv[2],context))
    print(json.dumps(value,sort_keys=True),flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
