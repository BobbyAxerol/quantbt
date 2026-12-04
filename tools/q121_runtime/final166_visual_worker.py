"""No-account typed-result plan and bounded public chart worker."""
import json
import os
import sys

from . import qualify as q
from . import final166_visual_lane as lane


def plan(context):
    from .final166_visual_inputs import load,plan as census
    value = census(load()); q.save(context.lane/"plan.json",value)
    return dict(status="PASS_ACTUAL_PUBLIC_RESULT_PAGE_CENSUS_NOT_RENDERED",
        **{k:v for k,v in value.items() if k not in {"status","jobs","batches"}})


def batch(context,name):
    from .final166_visual_inputs import load
    from .final166_visual_render import render_job
    from .visual166_custody import FigureBudget
    from .visual166_worker import record_allocation
    plan = json.loads((lane.Context("source").lane/"plan.json").read_bytes())
    names = plan["batches"][int(name.split("-")[1])-1]
    jobs = [next(j for j in plan["jobs"] if j["id"] == n) for n in names]
    required = sum(j["pages"] for j in jobs)
    used = sum(int(json.loads(p.read_bytes())["allowed"]) for p in context.lane.glob("commands/*/allocations/*.json"))
    if not 0 < required <= 32 or used+required > lane.verify(context)["figure_limit"]:
        raise ValueError("registered remaining public Figure allowance insufficient")
    sources = load()
    def record(index,allowed):
        record_allocation(context.lane/"commands"/name/"allocations",index,allowed,prior_figures=used)
    with FigureBudget(required,on_attempt=record) as budget:
        for job in jobs:
            render_job(context,job,sources[job["role"]]); print("QUALIFIED_PUBLIC_RESULT_PLOT "+job["id"],flush=True)
    q.save(context.lane/"commands"/name/"figures.json",dict(attempted=budget.attempted,started=budget.started,
        completed=budget.completed,prior_figures=used))
    if budget.started != budget.completed or budget.completed != required: raise ValueError("actual public Figure census differs")
    return dict(status="PASS_ACTUAL_PUBLIC_RESULT_PLOT_BATCH",requests=len(jobs),figures=required,financial_invocations=0)


def reconcile(context):
    plan = json.loads((lane.Context("source").lane/"plan.json").read_bytes()); rows = []
    for job in plan["jobs"]:
        row = json.loads((context.lane/"requests"/job["id"]/"result.json").read_bytes())
        if row["status"] != "PASS_ACTUAL_PUBLIC_RESULT_COLD_PLOT_AND_EXPORTS" or row["job"] != job:
            raise ValueError("every registered public result plot request required")
        for output in row["outputs"]:
            if q.digest(context.root/output["path"]) != output["sha256"]: raise ValueError("qualified public export drift")
        rows.append(row)
    figures,files = sum(len(r["pages"]) for r in rows),sum(len(r["outputs"]) for r in rows)
    if (figures,files) != (plan["figure_instances"],plan["expected_export_files"]): raise ValueError("incomplete public export census")
    value = dict(status="PASS_TWO_ACTUAL_PUBLIC_RESULT_VISUALS",requests=rows,figure_instances=figures,
        physical_export_files=files,financial_invocations=0,installed_proof=False)
    q.save(context.lane/"result.json",value)
    return dict(status=value["status"],figures=figures,exports=files,financial_invocations=0)


if __name__ == "__main__":
    context = lane.Context(os.environ["Q121_FINAL_VISUAL_MODE"]); lane.verify(context)
    from .domains166_visual_worker import setup
    native,execution = setup(context); action = sys.argv[1]
    try:
        if action == "pure":
            from .packet_native.worker import pure
            raise SystemExit(pure(context))
        value = plan(context) if action == "plan" else reconcile(context) if action == "reconcile" else batch(context,action)
    finally:
        from .packet_a_source import IO_DENIALS
        execution.verify_loaded()
        q.save(context.lane/"commands"/action/"boundary.json",dict(native=native.denied,execution=execution.denied,
            io=IO_DENIALS,financial_invocations=0,matplotlib_imported="matplotlib" in sys.modules))
        if native.denied or execution.denied or IO_DENIALS or context.mode == "source" and "matplotlib" in sys.modules:
            raise ValueError("final public visual source/execution boundary violated")
    print(json.dumps(value,sort_keys=True),flush=True)
