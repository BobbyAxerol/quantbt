"""No-execution remaining-preset source gates and actual cold exports."""
import json
import os
import sys

from . import qualify as q
from . import preset166_lane as lane


def plan(context):
    from .preset166_inputs import load,plan as census
    sources,pins = load(context.root); value = census(sources)
    q.save(context.lane/"plan.json",value)
    q.save(context.lane/"input-evidence.json",dict(pins=pins,sources={name:dict(preset=s["preset"],
        manifest_sha256=s["manifest_sha256"],scope=s["scope"],entrypoint_kind=s["entrypoint_kind"])
        for name,s in sources.items()},financial_invocations=0))
    return dict(status="PASS_FOUR_PRESET_ACTUAL_INPUT_PAGE_CENSUS_NOT_RENDERED",
        **{k:v for k,v in value.items() if k not in {"status","jobs","batches"}})


def batch(context,name):
    from .preset166_inputs import load
    from .preset166_render import render_job
    from .visual166_custody import FigureBudget
    from .visual166_worker import record_allocation
    value = json.loads((lane.Context("source").lane/"plan.json").read_bytes())
    names = value["batches"][int(name.split("-")[1])-1]
    jobs = [next(j for j in value["jobs"] if j["id"] == n) for n in names]
    required = sum(j["pages"] for j in jobs)
    used = sum(int(json.loads(p.read_bytes())["allowed"]) for p in context.lane.glob("commands/*/allocations/*.json"))
    if not 0 < required <= 32 or used+required > 128: raise ValueError("remaining preset Figure budget exhausted")
    sources,_ = load(context.root)
    def record(index,allowed):
        record_allocation(context.lane/"commands"/name/"allocations",index,allowed,prior_figures=used)
    with FigureBudget(required,on_attempt=record) as budget:
        for job in jobs:
            render_job(context,job,sources[job["role"]]); print("QUALIFIED_REMAINING_PRESET "+job["id"],flush=True)
    q.save(context.lane/"commands"/name/"figures.json",dict(started=budget.started,completed=budget.completed,prior_figures=used))
    if budget.started != budget.completed or budget.completed != required: raise ValueError("incomplete preset Figure census")
    return dict(status="PASS_REMAINING_PRESET_BATCH",figures=required,financial_invocations=0)


def reconcile(context):
    value = json.loads((lane.Context("source").lane/"plan.json").read_bytes()); rows = []
    for job in value["jobs"]:
        row = json.loads((context.lane/"requests"/job["id"]/"result.json").read_bytes())
        if row["status"] != "PASS_REMAINING_PRESET_COLD_ARTISTS_AND_EXPORTS" or row["job"] != job:
            raise ValueError("all16preset requests required")
        for output in row["outputs"]:
            if q.digest(context.root/output["path"]) != output["sha256"]: raise ValueError("qualified preset export changed")
        rows.append(row)
    figures,files = sum(len(r["pages"]) for r in rows),sum(len(r["outputs"]) for r in rows)
    if (len(rows),figures,files) != (16,value["figure_instances"],value["expected_export_files"]):
        raise ValueError("full four-preset page/export census incomplete")
    result = dict(status="PASS_FOUR_REMAINING_PRESET_COLD_VIEWS_AND_EXPORTS",requests=rows,
        figure_instances=figures,physical_export_files=files,financial_invocations=0,installed_proof=False,
        data_origins=["N05_PCT_EQUITY_TARGET_FIELD_ADAPTER","NATIVE_SHARED_ACCOUNT_COLD_WRAPPER"],
        new_event_or_reactive_financial_producer=False,all_twelve_acceptance=False)
    q.save(context.lane/"result.json",result)
    return dict(status=result["status"],figures=figures,exports=files,financial_invocations=0)


if __name__ == "__main__":
    context = lane.Context(os.environ["Q121_PRESET_MODE"]); lane.verify(context)
    from .domains166_visual_worker import setup
    native,execution = setup(context); name = sys.argv[1]
    try:
        if name == "pure":
            from .packet_native.worker import pure
            raise SystemExit(pure(context))
        result = plan(context) if name == "plan" else reconcile(context) if name == "reconcile" else batch(context,name)
    finally:
        from .packet_a_source import IO_DENIALS
        execution.verify_loaded()
        q.save(context.lane/"commands"/name/"boundary.json",dict(native=native.denied,execution=execution.denied,
            io=IO_DENIALS,financial_invocations=0,matplotlib_imported="matplotlib" in sys.modules))
        if native.denied or execution.denied or IO_DENIALS or context.mode == "source" and "matplotlib" in sys.modules:
            raise ValueError("remaining preset execution/source boundary violated")
    print(json.dumps(result,sort_keys=True),flush=True)
