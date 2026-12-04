"""Truthful function-versus-method dispatch for the four cold preset sources."""
import gc
from pathlib import Path
import sys
import time

from . import qualify as q
from .visual166_inputs import view_digest

KINDS = frozenset(("PUBLIC_CANONICAL_FUNCTION","NATIVE_COLD_PUBLIC_METHOD"))


def dispatch_plot(source,**options):
    kind = source["entrypoint_kind"]
    if kind == "PUBLIC_CANONICAL_FUNCTION":
        from quantbt.viz.domain_api import plot_domain_result
        return plot_domain_result(source["result"],**options)
    if kind == "NATIVE_COLD_PUBLIC_METHOD": return source["result"].quick_plot(**options)
    raise ValueError("registered cold preset entrypoint required")


def render_job(context,job,source):
    from matplotlib import rc_context
    from quantbt.viz.domain_views import build_domain_view
    from quantbt.viz.domain_renderer import export_pages
    from .visual166_worker import file_facts
    from .visual166_custody import export_custody
    from .visual166_oracle import validate_page,validate_coverage
    from .visual166_runtime import no_render_calls
    from .final166_projection_guard import projection_guard
    kind = source["entrypoint_kind"]
    if kind not in KINDS: raise ValueError("registered cold preset entrypoint required")
    public = source["result"]; view = build_domain_view(public,preset=job["preset"])
    before = view_digest(view)
    if before != job["view_digest"] or source["manifest_sha256"] != job["source_manifest_sha256"]:
        raise ValueError("actual preset view/manifest identity changed")
    out = context.lane/"requests"/job["id"]; out.mkdir(parents=True,exist_ok=False)
    q.save(out/"intent.json",dict(job=job,started_at=time.time(),financial_invocations=0,
        entrypoint_kind=kind,automatic_retry=False))
    first,denied,permitted = None,[],[]
    try:
        guard = no_render_calls(denied)
        if kind == "PUBLIC_CANONICAL_FUNCTION": guard,permitted = projection_guard(public,denied)
        sys.setprofile(guard)
        with export_custody(out) as stages,rc_context({"figure.dpi":100}):
            first = dispatch_plot(source,view="canonical",preset=job["preset"],theme=job["theme"],
                figsize=(job["width"]/100,job["height"]/100),export=out/"plot.png")
            pages = first.quantbt_pages; paths = dict(png=tuple(first.quantbt_export_paths))
            q.save(out/"published-png.json",dict(files=[dict(path=str(p.relative_to(context.root)),sha256=q.digest(p)) for p in paths["png"]]))
            if len(pages) != job["pages"]: raise ValueError("full preset page census differs")
            for ext in ("svg","pdf"): paths[ext] = export_pages(pages,out/("plot."+ext))
            q.save(out/"published-all.json",dict(files=[dict(path=str(p.relative_to(context.root)),sha256=q.digest(p))
                for files in paths.values() for p in files]))
            if any(view_digest(page.quantbt_view) != before for page in pages): raise ValueError("preset source facts changed")
            facts = [validate_page(page,source_view=view) for page in pages]
            if any((row["width"],row["height"]) != (job["width"],job["height"]) for row in facts):
                raise ValueError("preset canvas dimensions changed")
            validate_coverage(pages,view)
            outputs = file_facts(paths,width=job["width"],height=job["height"],pages=len(pages))
            if len(stages) != sum(len(p) for p in paths.values()) or any(row["status"] != "COMPLETE_WRITER_STAGE"
                    or q.digest(Path(row["path"])) != row["sha256"] or q.digest(Path(row["destination"])) != row["sha256"] for row in stages):
                raise ValueError("complete preset writer custody mismatch")
        if denied or len(permitted) != (1 if kind == "PUBLIC_CANONICAL_FUNCTION" else 0) or view_digest(view) != before:
            raise ValueError("preset crossed source/execution/projection boundary")
        value = dict(status="PASS_REMAINING_PRESET_COLD_ARTISTS_AND_EXPORTS",job=job,pages=facts,outputs=outputs,
            entrypoint=("quantbt.viz.domain_api.plot_domain_result" if kind == "PUBLIC_CANONICAL_FUNCTION"
                else "NativeFinancialReplayResult.quick_plot"),entrypoint_kind=kind,evidence_scope=source["scope"],
            allowed_canonical_projection_calls=permitted,financial_invocations=0,installed_proof=False,
            live_native_owner_restored=False,original_public_account_instance_restored=False)
        q.save(out/"result.json",value); return value
    finally:
        sys.setprofile(None)
        if first is not None:
            for figure in first.quantbt_pages: figure.clear()
        gc.collect()
