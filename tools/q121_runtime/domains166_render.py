"""Finite cold public rendering from accepted native packet projections."""
import gc
import json
from pathlib import Path
import sys
import time

from quantbt.viz.domain_views import build_domain_view
from quantbt.viz.domain_layout import plan_pages

from . import qualify as q
from .visual166_inputs import view_digest
from .visual166_runtime import PDFINFO

ROLES = ("triangle","basket","shared")


def render_plan(sources):
    if set(sources) != set(ROLES) or any(not {"result","preset","manifest_sha256"} <= set(sources[r]) for r in ROLES):
        raise ValueError("exact three-role retained source roster required")
    jobs,batches,current,used = [],[],[],0
    for role in ROLES:
        source = sources[role]
        view = build_domain_view(source["result"],preset=source["preset"])
        for width,height in ((1440,1000),(720,1100)):
            pages = len(plan_pages(view,(width/100,height/100)))
            if not 1 <= pages <= 32:
                raise ValueError("whole-request page count exceeds finite32Figure admission")
            for theme in ("light","dark"):
                job = dict(id=f"{role}-{theme}-{width}x{height}",role=role,preset=source["preset"],
                    theme=theme,width=width,height=height,pages=pages,view_digest=view_digest(view),
                    source_manifest_sha256=source["manifest_sha256"])
                if current and (used+pages > 32 or len(current) == 4):
                    batches.append(current); current,used = [],0
                current.append(job["id"]); used += pages; jobs.append(job)
    if current: batches.append(current)
    return dict(jobs=jobs,batches=batches,logical_requests=len(jobs),figure_instances=sum(j["pages"] for j in jobs),
        expected_export_files=sum(2*j["pages"]+1 for j in jobs))


def pdf_argv(argv,root):
    if (type(argv) not in (list,tuple) or len(argv) != 7 or argv[0] != str(PDFINFO)
            or list(argv[1:5]) != ["-box","-f","1","-l"] or type(argv[5]) is not str
            or not argv[5].isdigit() or not 1 <= int(argv[5]) <= 32 or type(argv[6]) is not str):
        return False
    path = Path(argv[6])
    return (path.is_absolute() and path.suffix == ".pdf" and path.is_file() and not path.is_symlink()
            and path.resolve() == path and path.is_relative_to(root))


def render_job(context,job,source):
    from matplotlib import rc_context
    from quantbt.viz.domain_renderer import export_pages
    from .visual166_worker import file_facts
    from .visual166_custody import export_custody
    from .visual166_oracle import validate_page,validate_coverage
    from .visual166_runtime import no_render_calls
    view = build_domain_view(source["result"],preset=job["preset"])
    before = view_digest(view)
    if before != job["view_digest"] or source["manifest_sha256"] != job["source_manifest_sha256"]:
        raise ValueError("exact source view and financial manifest identity required")
    out = context.lane/"requests"/job["id"]; out.mkdir(parents=True,exist_ok=False)
    q.save(out/"intent.json",dict(job=job,started_at=time.time(),financial_invocations=0,automatic_retry=False))
    first,denied = None,[]
    try:
        sys.setprofile(no_render_calls(denied))
        with export_custody(out) as stages,rc_context({"figure.dpi":100}):
            first = source["result"].quick_plot(view="canonical",preset=job["preset"],theme=job["theme"],
                figsize=(job["width"]/100,job["height"]/100),export=out/"plot.png")
            pages = first.quantbt_pages
            paths = dict(png=tuple(first.quantbt_export_paths))
            q.save(out/"published-png.json",dict(files=[dict(path=str(p.relative_to(context.root)),sha256=q.digest(p)) for p in paths["png"]]))
            if len(pages) != job["pages"]:
                raise ValueError("complete rendered pages differ from frozen actual plan")
            for ext in ("svg","pdf"): paths[ext] = export_pages(pages,out/("plot."+ext))
            q.save(out/"published-all.json",dict(files=[dict(path=str(p.relative_to(context.root)),sha256=q.digest(p))
                for files in paths.values() for p in files]))
            if any(view_digest(page.quantbt_view) != before for page in pages):
                raise ValueError("public quick_plot rebuilt different source facts")
            facts = [validate_page(page,source_view=view) for page in pages]
            if any((r["width"],r["height"]) != (job["width"],job["height"]) for r in facts):
                raise ValueError("rendered canvas dimensions changed")
            validate_coverage(pages,view)
            outputs = file_facts(paths,width=job["width"],height=job["height"],pages=len(pages))
            if len(stages) != sum(len(p) for p in paths.values()) or any(r["status"] != "COMPLETE_WRITER_STAGE"
                    or q.digest(Path(r["path"])) != r["sha256"] or q.digest(Path(r["destination"])) != r["sha256"] for r in stages):
                raise ValueError("saved writer stages differ from complete published exports")
        if denied or view_digest(view) != before:
            raise ValueError("render changed inputs or crossed execution boundary")
        value = dict(status="PASS_ACTUAL_NATIVE_COLD_PUBLIC_PLOT_AND_EXPORTS",job=job,pages=facts,outputs=outputs,
            entrypoint="NativeFinancialReplayResult.quick_plot",financial_invocations=0,
            evidence_scope=source["scope"],live_native_owner_restored=False,installed_proof=False,
            pdf_scope="PINNED_PDFINFO_ALL_PAGE_COUNTS_AND_DIMENSIONS_NOT_RASTER_COMPARISON")
        q.save(out/"result.json",value)
        return value
    finally:
        sys.setprofile(None)
        if first is not None:
            for figure in first.quantbt_pages: figure.clear()
        gc.collect()
