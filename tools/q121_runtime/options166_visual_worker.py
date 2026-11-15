"""Synthetic label source gates and only missing actual option requests."""
import json
import os
from pathlib import Path
import shutil
import sys

from . import qualify as q
from . import options166_visual_lane as lane


def pure(context):
    from .visual166_custody import FigureBudget
    from .visual166_worker import record_allocation
    from .packet_native.worker import pure as tests
    def record(index,allowed):
        record_allocation(context.lane/"commands/pure/allocations",index,allowed,prior_figures=40)
    with FigureBudget(8,on_attempt=record) as budget:
        code = tests(context)
    q.save(context.lane/"source-figures.json",dict(attempted=budget.attempted,started=budget.started,completed=budget.completed,
        prior_figures=40,evidence="SYNTHETIC_LABEL_TEST_NOT_ACTUAL_OPTION_QUALIFICATION"))
    modules = [m for m in tuple(sys.modules.values()) if getattr(m,"__file__",None)
               and Path(m.__file__).resolve() == context.root/context.tests[0]]
    if len(modules) != 1: raise ValueError("exact label test module required")
    figures = modules[0].FIGURES
    if len(figures) != budget.completed or budget.started != budget.completed:
        raise ValueError("every synthetic label Figure must be retained and debited")
    from quantbt.viz.domain_renderer import export_figure
    folder = context.lane/"synthetic-figures"; folder.mkdir()
    rows = []
    for index,figure in enumerate(figures,1):
        path = export_figure(figure,folder/f"figure-{index:02d}.png")
        rows.append(dict(path=str(path.relative_to(context.root)),sha256=q.digest(path))); figure.clear()
    q.save(context.lane/"synthetic-exports.json",rows)
    return code


def plan(context):
    from .final166_visual_inputs import load,plan as census
    value = census(load()); old = json.loads((lane.OLD_SOURCE/"plan.json").read_bytes())
    if value != old: raise ValueError("label fix must not change actual view/page/field plan")
    reuse = {}
    for job in value["jobs"]:
        if job["role"] != "intrabar": continue
        path = lane.OLD_RUNTIME/"requests"/job["id"]/"result.json"; row = json.loads(path.read_bytes())
        if row["status"] != "PASS_ACTUAL_PUBLIC_RESULT_COLD_PLOT_AND_EXPORTS" or row["job"] != job:
            raise ValueError("exact four original accepted intrabar requests required")
        for output in row["outputs"]:
            if q.digest(context.root/output["path"]) != output["sha256"]: raise ValueError("original intrabar export changed")
        reuse[job["id"]] = dict(path=str(path.relative_to(context.root)),sha256=q.digest(path),
            basis="OLD_GEOMETRY_PASS_IMPLIES_NO_NEIGHBOR_OR_CANVAS_REPAIR_BRANCH")
    if len(reuse) != 4: raise ValueError("exact four intrabar successes must be reused")
    value["reused_results"] = reuse
    value["batches"] = [[n for n in batch if n not in reuse] for batch in value["batches"]]
    value["batches"] = [batch for batch in value["batches"] if batch]
    value["fresh_figure_instances"] = sum(j["pages"] for j in value["jobs"] if j["id"] not in reuse)
    if value["fresh_figure_instances"] != 72: raise ValueError("only72missing option Figure pages may render")
    q.save(context.lane/"plan.json",value)
    return dict(status="PASS_UNCHANGED_ACTUAL_PLAN_AND_FOUR_INTRABAR_REUSE",fresh_figures=72,financial_invocations=0)


def batch(context,name):
    from .final166_visual_inputs import load
    from .final166_visual_render import render_job
    from .visual166_custody import FigureBudget
    from .visual166_worker import record_allocation
    plan = json.loads((lane.Context("source").lane/"plan.json").read_bytes())
    names = plan["batches"][int(name.split("-")[1])-1]
    jobs = [next(j for j in plan["jobs"] if j["id"] == n) for n in names]
    required = sum(j["pages"] for j in jobs)
    used = lane.verify(context)["prior"]["figures"]+sum(int(json.loads(p.read_bytes())["allowed"])
        for p in context.lane.glob("commands/*/allocations/*.json"))
    if not 0 < required <= 32 or used+required > 128 or any(j["role"] != "options" for j in jobs):
        raise ValueError("only missing options within cumulative128Figure budget")
    sources = load()
    def record(index,allowed):
        record_allocation(context.lane/"commands"/name/"allocations",index,allowed,prior_figures=used)
    with FigureBudget(required,on_attempt=record) as budget:
        for job in jobs:
            render_job(context,job,sources[job["role"]]); print("QUALIFIED_OPTION_PLOT "+job["id"],flush=True)
    q.save(context.lane/"commands"/name/"figures.json",dict(started=budget.started,completed=budget.completed,prior_figures=used))
    if budget.started != budget.completed or budget.completed != required: raise ValueError("incomplete option Figure census")
    return dict(status="PASS_MISSING_OPTION_PLOT_BATCH",figures=required,financial_invocations=0)


def reconcile(context):
    plan = json.loads((lane.Context("source").lane/"plan.json").read_bytes()); rows = []
    for job in plan["jobs"]:
        reused = plan["reused_results"].get(job["id"])
        path = context.root/reused["path"] if reused else context.lane/"requests"/job["id"]/"result.json"
        if reused and q.digest(path) != reused["sha256"]: raise ValueError("original accepted receipt changed")
        row = json.loads(path.read_bytes())
        if row["status"] != "PASS_ACTUAL_PUBLIC_RESULT_COLD_PLOT_AND_EXPORTS" or row["job"] != job:
            raise ValueError("all public option/intrabar requests required")
        for output in row["outputs"]:
            if q.digest(context.root/output["path"]) != output["sha256"]: raise ValueError("qualified export drift")
        rows.append(row)
    figures,files = sum(len(r["pages"]) for r in rows),sum(len(r["outputs"]) for r in rows)
    if (figures,files) != (88,184): raise ValueError("full88page/184export public census required")
    value = dict(status="PASS_TWO_ACTUAL_PUBLIC_RESULT_VISUALS",requests=rows,figure_instances=figures,
        physical_export_files=files,reused_requests=4,fresh_requests=4,financial_invocations=0,installed_proof=False)
    q.save(context.lane/"result.json",value)
    return dict(status=value["status"],figures=figures,exports=files,financial_invocations=0)


if __name__ == "__main__":
    context = lane.Context(os.environ["Q121_OPTIONS_VISUAL_MODE"]); lane.verify(context)
    target = Path(os.environ["MPLCONFIGDIR"])/lane.FONT.name
    target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(lane.FONT,target)
    from .domains166_visual_worker import setup
    native,execution = setup(context); action = sys.argv[1]
    try:
        if action == "pure": raise SystemExit(pure(context))
        value = plan(context) if action == "plan" else reconcile(context) if action == "reconcile" else batch(context,action)
    finally:
        from .packet_a_source import IO_DENIALS
        execution.verify_loaded()
        q.save(context.lane/"commands"/action/"boundary.json",dict(native=native.denied,execution=execution.denied,
            io=IO_DENIALS,financial_invocations=0,matplotlib_imported="matplotlib" in sys.modules))
        if native.denied or execution.denied or IO_DENIALS: raise ValueError("option label boundary violated")
    print(json.dumps(value,sort_keys=True),flush=True)
