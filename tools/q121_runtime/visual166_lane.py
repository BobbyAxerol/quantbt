"""Serial source/plan and prospective cold-render batches with durable custody."""
from datetime import datetime, timezone
import ast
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
from .visual166_runtime import inventory

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
SOURCE_ORDER = ("pure", "plan", "architecture")
SOURCE_DEADLINE = datetime(2026, 11, 15, 0, 55, tzinfo=timezone.utc).timestamp()
FONT = Path("/root/.cache/matplotlib/fontlist-v390.json")
TESTS = ("tests/q12116/test_visual166_legend.py",)
REUSED_TESTS = ("tests/q12116/test_visual166_oracle.py", "tests/q12116/test_visual166_runtime.py", "tests/q12116/test_visual166_plan.py", "tests/q12116/test_visual166_ylabel.py")
PREVIOUS = tuple(BASE/f"visual-completion-source-{i:02}" for i in (1, 2, 3, 4, 5, 6))
OLD_RUNTIME = BASE/"visual-completion-runtime-01"
PREVIOUS_RUNTIME = tuple(BASE/f"visual-completion-runtime-{i:02}" for i in (1, 2))


class Context(Base):
    def __init__(self, mode):
        super().__init__()
        if mode not in {"source", "runtime"}:
            raise ValueError("registered visual lane mode required")
        object.__setattr__(self, "mode", mode)

    @property
    def lane(self):
        return BASE/f"visual-completion-{self.mode}-{'07' if self.mode == 'source' else '03'}"

    @property
    def roots(self):
        return tuple(self.lane/"scratch"/n for n in ("cargo", "ffi-tests", "native", "pytest"))

    @property
    def tests(self):
        return TESTS

    @property
    def order(self):
        if self.mode == "source":
            return SOURCE_ORDER
        plan = json.loads((Context("source").lane/"plan.json").read_bytes())
        return tuple(f"batch-{i+1:02d}" for i in range(len(plan["batches"])))+("reconcile",)

    def command(self, name):
        if name not in self.order:
            raise ValueError("registered visual command required")
        prefix = [self.python, "-B", "-X", "pycache_prefix="+str(self.roots[3]/"bytecode")]
        return prefix+["tools/check_module_architecture.py"] if name == "architecture" else prefix+[
            "-m", "tools.q121_runtime.visual166_worker", name]

    def rss_limit(self, _):
        return 512*1024**2

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(Q121_VISUAL_MODE=self.mode, MPLBACKEND="Agg")
        return env


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    folders = tuple(BASE.glob("visual-completion-*-*"))
    scratch, retained = sum(allocated(p/"scratch") for p in folders), sum(q.retained_bytes(p) for p in folders)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(192*1024**2 if entry else 0)
            or fs.f_favail < 10000 or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 128*1024**2):
        raise ValueError("VISUAL_COMPLETION_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, retained_bytes=retained, scratch_bytes=scratch)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in context.order}:
        raise ValueError("visual command roster drift")
    for name, sha in value["pins"].items():
        p = ROOT/name
        if p.is_symlink() or not p.is_file() or q.digest(p) != sha:
            raise ValueError("visual source/input/runtime drift: "+name)
    runtime = value["runtime"]
    if str(Path(context.python).resolve()) != runtime["interpreter"] or sys.version != runtime["python_version"]:
        raise ValueError("visual interpreter identity drift")
    return value


def prior_source():
    preimages = {"tools/q121_runtime/visual166_oracle.py":"oracle-before.py",
        "tools/q121_runtime/visual166_lane.py":"lane-before.py",
        "tools/q121_runtime/visual166_worker.py":"worker-before.py",
        "tools/q121_runtime/visual166_geometry.py":"geometry-before.py",
        "src/quantbt/viz/domain_renderer.py":"domain_renderer-before.py",
        "src/quantbt/viz/domain_geometry.py":"domain_geometry-before.py",
        "tests/q12116/test_visual166_oracle.py":"tests-before.py",
        "tests/q12116/test_visual166_runtime.py":"runtime-tests-before.py"}
    seconds, count = 0., 0
    for folder in PREVIOUS:
        old = json.loads((folder/"seal.json").read_bytes())
        for name, sha in old["pins"].items():
            candidates = [p/preimages[name] for p in (folder, *reversed(PREVIOUS))] if name in preimages else []
            if not any(p.is_file() and q.digest(p) == sha for p in [*candidates, ROOT/name]):
                raise ValueError("original visual source custody drift: "+name)
        receipt = json.loads((folder/"commands/pure/receipt.json").read_bytes())
        figures = json.loads((folder/"pure-figures.json").read_bytes())
        if receipt["status"] != ("FAIL_RETAINED" if folder in PREVIOUS[:2] else "PASS"):
            raise ValueError("exact failed predecessor required")
        count += figures["synthetic_figures"]
        for row in figures["exports"]:
            if q.digest(ROOT/row["path"]) != row["sha256"]:
                raise ValueError("original visual figure custody drift")
        cleanup = json.loads((folder/"cleanup/receipt.json").read_bytes())
        if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("predecessor host cleanup required")
        seconds += spent(type("Prior", (), {"lane":folder})(), permit_failure=True)+cleanup["wall_seconds"]
    return seconds, count


def reused_source():
    previous = PREVIOUS[-1]
    old = json.loads((previous/"seal.json").read_bytes())
    paths = [f"tools/q121_runtime/visual166_{name}.py" for name in ("geometry", "oracle", "inputs", "custody", "runtime")]
    for name in (*paths, *REUSED_TESTS):
        if q.digest(ROOT/name) != old["pins"][name]:
            raise ValueError("89-node source reuse invalidated: "+name)
    def functions(path):
        return {n.name:ast.dump(n, include_attributes=False) for n in ast.parse(path.read_text()).body
                if isinstance(n, ast.FunctionDef)}
    before = functions(previous/"worker-before.py")
    after = functions(ROOT/"tools/q121_runtime/visual166_worker.py")
    for name in ("record_allocation", "setup", "pure", "file_facts", "render_job", "batch", "reconcile", "canonical_plan"):
        if before[name] != after[name]:
            raise ValueError("qualified worker helper changed: "+name)
    receipt = json.loads((previous/"commands/pure/receipt.json").read_bytes())
    base = json.loads((BASE/"visual-completion-source-04/commands/pure/receipt.json").read_bytes())
    dto = json.loads((BASE/"visual-completion-source-05/commands/pure/receipt.json").read_bytes())
    if any(r["status"] != "PASS" or r["result"]["passed"] != n for r,n in ((receipt,3),(dto,3),(base,83))):
        raise ValueError("exact 83+3+3 source receipts required")
    old_renderer = ast.parse((BASE/"visual-completion-source-05/domain_renderer-before.py").read_text())
    current = ast.parse((ROOT/"src/quantbt/viz/domain_renderer.py").read_text())
    for node in current.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_render_page":
            removed = [n for n in node.body if isinstance(n, ast.ImportFrom) and n.module == "domain_geometry"
                or isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name)
                and n.value.func.id == "fit_ylabel_margins"]
            if len(removed) != 2:
                raise ValueError("exact measured ylabel helper call required")
            node.body = [n for n in node.body if n not in removed]
    if ast.dump(current, include_attributes=False) != ast.dump(old_renderer, include_attributes=False):
        raise ValueError("renderer patch exceeds conditional ylabel helper")
    return dict(passed=89, fresh=False, receipt_sha256=q.digest(previous/"commands/pure/receipt.json"),
                geometry_receipt_sha256=q.digest(BASE/"visual-completion-source-04/commands/pure/receipt.json"),
                basis="UNCHANGED_HASHES_HELPER_ASTS_AND_EXACT_CONDITIONAL_RENDERER_DELTA")


def seal(context):
    if context.lane.exists():
        raise ValueError("fresh immutable visual lane required")
    if context.mode == "runtime":
        source = Context("source"); verify(source)
        for name in SOURCE_ORDER:
            row = json.loads((source.lane/"commands"/name/"receipt.json").read_bytes())
            if row["status"] != "PASS" or not row["source_unchanged"]:
                raise ValueError("full visual source/plan/architecture gate required")
    start = time.time()
    deadline = SOURCE_DEADLINE if context.mode == "source" else json.loads((OLD_RUNTIME/"seal.json").read_bytes())["deadline"]
    if start+60 >= deadline:
        raise ValueError("visual admission expired")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, *REUSED_TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "docs/upgrades/q121-16/VISUAL_BATCH_COMPLETION_ADMISSION.md",
        "docs/upgrades/q121-16/VISUAL_SOURCE_SUCCESSOR_PROPOSAL.md",
        "docs/upgrades/q121-16/VISUAL_DEBIT_DIRECTORY_SUCCESSOR.md",
        "docs/upgrades/q121-16/VISUAL_DRAWN_TICK_SUCCESSOR.md",
        "docs/upgrades/q121-16/VISUAL_PLAN_JSON_SUCCESSOR.md",
        "docs/upgrades/q121-16/VISUAL_YLABEL_SUCCESSOR.md",
        "docs/upgrades/q121-16/VISUAL_LEGEND_SUCCESSOR.md"], cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    for folder in (BASE/"joint-economics-01/analysis/canonical", BASE/"joint-economics-02",
                   Context("source").lane if context.mode == "runtime" else BASE/"joint-economics-01/commands"):
        for p in folder.rglob("*"):
            if p.is_file() and not p.is_relative_to(folder/"scratch"):
                pins[str(p.relative_to(ROOT))] = q.digest(p)
    metadata = BASE/"packet-b-grid-source-02/retained-visual-plan.json"
    old = json.loads(metadata.read_bytes())
    for entry in old["inputs"]:
        for pin in entry["pins"]:
            path = Path(pin["path"])
            if not path.is_relative_to(ROOT) or q.digest(path) != pin["sha256"]:
                raise ValueError("actual retained visual input pin changed")
            pins[str(path.relative_to(ROOT))] = pin["sha256"]
    pins[str(metadata.relative_to(ROOT))] = q.digest(metadata)
    for p in (BASE/"joint-economics-01/analysis/documents.json", FONT):
        pins[str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)] = q.digest(p)
    if json.loads(FONT.read_bytes())["_version"] != 390:
        raise ValueError("exact compatible local font cache required")
    runtime = inventory(context.python, FONT)
    pins.update(runtime["pins"])
    prior_seconds, prior_figures = prior_source()
    for folder in (*PREVIOUS, *PREVIOUS_RUNTIME):
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))] = q.digest(path)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json", dict(schema="quantbt.q121166.visual_lane.v1", mode=context.mode,
        start=start, deadline=deadline, pins=pins, commands={n:context.command(n) for n in context.order},
        runtime=runtime, prior_source_seconds=prior_seconds, prior_synthetic_figures=prior_figures,
        reused_source=reused_source(),
        prior_runtime_seconds=sum(spent(type("Prior", (), {"lane":p})(), permit_failure=True)
            +json.loads((p/"cleanup/receipt.json").read_bytes())["wall_seconds"] for p in PREVIOUS_RUNTIME),
        limits=dict(command_seconds=600 if context.mode == "source" else 1800,
                    per_command=180 if context.mode == "source" else 300,
                    rss_bytes=context.rss_limit(None), figures_per_batch=24, runtime_figures=128),
        resources=resources(context, entry=True), tests=TESTS, financial_invocations=0))
    return dict(status="SEALED_COLD_VISUAL_"+context.mode.upper(), pins=len(pins))


if __name__ == "__main__":
    context = Context(sys.argv[1])
    if sys.argv[2] == "seal":
        value = seal(context)
    else:
        from .controller_native import run
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = context.order, (), verify, resources, spent
        limit = 600 if context.mode == "source" else 1800
        run.available_seconds = lambda c:min(180 if c.mode == "source" else 300,
            limit-spent(c)-verify(c)["prior_source_seconds" if c.mode == "source" else "prior_runtime_seconds"]-30,
            verify(c)["deadline"]-time.time()-30)
        value = run.run(sys.argv[2], context)
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
