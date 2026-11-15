"""Actual typed public record rendering; cold only, save every writer stage."""
import gc
import sys
import time

from . import qualify as q
from .visual166_inputs import view_digest


def render_job(context,job,source):
    from matplotlib import rc_context
    from quantbt.viz.domain_views import build_domain_view
    from quantbt.viz.domain_renderer import export_pages
    from .visual166_worker import file_facts
    from .visual166_custody import export_custody
    from .visual166_oracle import validate_page,validate_coverage
    from .final166_projection_guard import projection_guard
    from pathlib import Path
    public = source["result"]
    view = build_domain_view(public,preset=job["preset"]); before = view_digest(view)
    if before != job["view_digest"] or source["manifest_sha256"] != job["source_manifest_sha256"]:
        raise ValueError("exact public result/view/manifest identity required")
    out = context.lane/"requests"/job["id"]; out.mkdir(parents=True,exist_ok=False)
    q.save(out/"intent.json",dict(job=job,started_at=time.time(),financial_invocations=0,automatic_retry=False))
    first,denied = None,[]
    try:
        guard,permitted = projection_guard(public,denied)
        sys.setprofile(guard)
        with export_custody(out) as stages,rc_context({"figure.dpi":100}):
            first = public.quick_plot(view="canonical",preset=job["preset"],theme=job["theme"],
                figsize=(job["width"]/100,job["height"]/100),export=out/"plot.png")
            pages = first.quantbt_pages; paths = dict(png=tuple(first.quantbt_export_paths))
            q.save(out/"published-png.json",dict(files=[dict(path=str(p.relative_to(context.root)),sha256=q.digest(p)) for p in paths["png"]]))
            if len(pages) != job["pages"]: raise ValueError("actual public page count differs from frozen plan")
            for ext in ("svg","pdf"): paths[ext] = export_pages(pages,out/("plot."+ext))
            q.save(out/"published-all.json",dict(files=[dict(path=str(p.relative_to(context.root)),sha256=q.digest(p))
                for files in paths.values() for p in files]))
            if any(view_digest(page.quantbt_view) != before for page in pages):
                raise ValueError("public plot rebuilt different source facts")
            facts = [validate_page(page,source_view=view) for page in pages]
            if any((r["width"],r["height"]) != (job["width"],job["height"]) for r in facts):
                raise ValueError("actual public canvas changed")
            validate_coverage(pages,view)
            outputs = file_facts(paths,width=job["width"],height=job["height"],pages=len(pages))
            if len(stages) != sum(len(p) for p in paths.values()) or any(r["status"] != "COMPLETE_WRITER_STAGE"
                    or q.digest(Path(r["path"])) != r["sha256"] or q.digest(Path(r["destination"])) != r["sha256"] for r in stages):
                raise ValueError("complete public writer custody mismatch")
        if denied or len(permitted) != 1 or view_digest(view) != before:
            raise ValueError("cold public plot changed inputs or crossed exact projection/finance guard")
        value = dict(status="PASS_ACTUAL_PUBLIC_RESULT_COLD_PLOT_AND_EXPORTS",job=job,pages=facts,outputs=outputs,
            entrypoint=type(public).__module__+"."+type(public).__qualname__+".quick_plot",
            financial_invocations=0,evidence_scope=source["scope"],live_native_owner_restored=False,installed_proof=False,
            allowed_canonical_projection_calls=permitted,
            pdf_scope="PINNED_PDFINFO_ALL_PAGE_COUNTS_AND_DIMENSIONS_NOT_RASTER_COMPARISON")
        q.save(out/"result.json",value); return value
    finally:
        sys.setprofile(None)
        if first is not None:
            for figure in first.quantbt_pages: figure.clear()
        gc.collect()
