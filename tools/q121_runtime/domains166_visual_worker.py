"""No-execution cold public plot worker with durable per-request figure debit."""
import json
import os
from pathlib import Path
import shutil
import sys

from . import qualify as q
from . import domains166_visual_lane as lane


def setup(context):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary,execution_name
    from .packet_a_source import NoNative,no_runtime_io
    from .domains166_worker import COLD_MODULES
    from .visual166_runtime import PDFINFO
    if context.mode == "runtime":
        target = Path(os.environ["MPLCONFIGDIR"])/lane.FONT.name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(lane.FONT,target)
    isolated_packages(context.root)
    class ColdBoundary(SourceExecutionBoundary):
        def find_spec(self,name,path=None,target=None):
            return None if name in COLD_MODULES else super().find_spec(name,path,target)

        def verify_loaded(self):
            for name,module in tuple(sys.modules.items()):
                if execution_name(name) and name not in COLD_MODULES and getattr(module,"__file__",None) is not None:
                    raise ValueError("unregistered execution module in cold public plot: "+name)
    native,execution = NoNative(),ColdBoundary()
    sys.meta_path[:0] = [native,execution]
    def io_guard(event,args):
        if context.mode == "runtime" and event == "subprocess.Popen" and args[0] == str(PDFINFO):
            from .domains166_render import pdf_argv
            if pdf_argv(args[1],context.lane/"requests"): return
        no_runtime_io(event,args)
    sys.addaudithook(io_guard)
    return native,execution


def plan(context):
    from .domains166_inputs import load,validate_view
    from .domains166_render import render_plan,build_domain_view
    sources,_pins = load(context.root)
    for source in sources.values():
        validate_view(build_domain_view(source["result"],preset=source["preset"]),source["result"])
    value = render_plan(sources)
    original = json.loads((lane.INPUT_LANE/"input-views.json").read_bytes())["sources"]
    for job in value["jobs"]:
        row = original[job["role"]]
        if job["view_digest"] != row["view_digest"] or job["pages"] != row["pages_per_theme"][f"{job['width']}x{job['height']}"]:
            raise ValueError("current cold view/page plan differs from input-source qualification")
    if (value["logical_requests"],value["figure_instances"],value["expected_export_files"]) != (12,190,392):
        raise ValueError("actual roster exceeds frozen12/190/392 admission")
    reused = {}
    for path in (lane.PREVIOUS_RUNTIME/"requests").glob("*/result.json"):
        row = json.loads(path.read_bytes())
        job = next(j for j in value["jobs"] if j["id"] == path.parent.name)
        if row["status"] != "PASS_ACTUAL_NATIVE_COLD_PUBLIC_PLOT_AND_EXPORTS" or row["job"] != job:
            raise ValueError("original public plot success identity changed")
        for output in row["outputs"]:
            if q.digest(context.root/output["path"]) != output["sha256"]:
                raise ValueError("original complete public plot export drift")
        reused[job["id"]] = dict(path=str(path.relative_to(context.root)),sha256=q.digest(path))
    if set(reused) != {"triangle-light-1440x1000"}:
        raise ValueError("exact one original completed request required; no implicit rerun")
    value["batches"] = [remaining for batch in value["batches"] if (remaining := [n for n in batch if n not in reused])]
    value["reused_results"] = reused
    value["fresh_figure_instances"] = sum(j["pages"] for j in value["jobs"] if j["id"] not in reused)
    if value["fresh_figure_instances"] != 172: raise ValueError("exact172missing Figure pages required")
    q.save(context.lane/"plan.json",value)
    return dict(status="PASS_FROZEN_ACTUAL_PUBLIC_PLOT_PLAN_NOT_RENDERED",**{k:v for k,v in value.items() if k not in {"jobs","batches"}})


def batch(context,name):
    from .domains166_inputs import load
    from .domains166_render import render_job
    from .visual166_custody import FigureBudget
    from .visual166_worker import record_allocation
    plan = json.loads((lane.Context("source").lane/"plan.json").read_bytes())
    names = plan["batches"][int(name.split("-")[1])-1]
    jobs = [next(j for j in plan["jobs"] if j["id"] == n) for n in names]
    required = sum(j["pages"] for j in jobs)
    seal = lane.verify(context)
    used = seal["prior_runtime"]["figure_debits"]+sum(int(json.loads(p.read_bytes())["allowed"]) for p in context.lane.glob("commands/*/allocations/*.json"))
    limit = seal["figure_limit"]
    if not 0 < required <= 32 or required+used > limit or len(jobs) > 4:
        raise ValueError("remaining registered whole-request Figure allowance insufficient")
    sources,_pins = load(context.root)
    def record(index,allowed):
        record_allocation(context.lane/"commands"/name/"allocations",index,allowed,prior_figures=used)
    with FigureBudget(required,on_attempt=record) as budget:
        for job in jobs:
            row = render_job(context,job,sources[job["role"]])
            print("QUALIFIED_NATIVE_PUBLIC_PLOT "+job["id"],flush=True)
            q.save(context.lane/"commands"/name/(job["id"]+".json"),row)
    q.save(context.lane/"commands"/name/"figures.json",dict(attempted=budget.attempted,started=budget.started,
        completed=budget.completed,prior_figures=used,maximum_cumulative=limit))
    if budget.started != budget.completed or budget.completed != required:
        raise ValueError("actual Figure construction differs from saved complete pages")
    return dict(status="PASS_NATIVE_COLD_PUBLIC_PLOT_BATCH",requests=len(jobs),figures=required,financial_invocations=0)


def reconcile(context):
    plan = json.loads((lane.Context("source").lane/"plan.json").read_bytes())
    rows = []
    for job in plan["jobs"]:
        reused = plan["reused_results"].get(job["id"])
        path = context.root/reused["path"] if reused else context.lane/"requests"/job["id"]/"result.json"
        if reused and q.digest(path) != reused["sha256"]: raise ValueError("original successful receipt changed")
        value = json.loads(path.read_bytes())
        if value["status"] != "PASS_ACTUAL_NATIVE_COLD_PUBLIC_PLOT_AND_EXPORTS" or value["job"] != job:
            raise ValueError("every complete public plot request required")
        for output in value["outputs"]:
            if q.digest(context.root/output["path"]) != output["sha256"]:
                raise ValueError("qualified public plot export custody changed")
        rows.append(value)
    figures,files = sum(len(r["pages"]) for r in rows),sum(len(r["outputs"]) for r in rows)
    if (figures,files) != (plan["figure_instances"],plan["expected_export_files"]):
        raise ValueError("incomplete full public export census")
    value = dict(status="PASS_THREE_ACTUAL_NATIVE_COLD_PUBLIC_ROLES",requests=rows,figure_instances=figures,
        physical_export_files=files,financial_invocations=0,live_native_owner_restored=False,installed_proof=False)
    q.save(context.lane/"result.json",value)
    return dict(status=value["status"],figures=figures,exports=files,financial_invocations=0)


if __name__ == "__main__":
    context = lane.Context(os.environ["Q121_DOMAIN_VISUAL_MODE"])
    lane.verify(context)
    native,execution = setup(context)
    name = sys.argv[1]
    try:
        if name == "pure":
            from .packet_native.worker import pure
            raise SystemExit(pure(context))
        result = plan(context) if name == "plan" else reconcile(context) if name == "reconcile" else batch(context,name)
    finally:
        from .packet_a_source import IO_DENIALS
        execution.verify_loaded()
        matplotlib = [n for n in sys.modules if n == "matplotlib" or n.startswith("matplotlib.")]
        q.save(context.lane/"commands"/name/"boundary.json",dict(native=native.denied,execution=execution.denied,
            io=IO_DENIALS,matplotlib_imported=bool(matplotlib),financial_invocations=0))
        if native.denied or execution.denied or IO_DENIALS or context.mode == "source" and matplotlib:
            raise ValueError("cold public plot crossed source/execution boundary")
    print(json.dumps(result,sort_keys=True),flush=True)
