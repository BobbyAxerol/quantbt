"""Save-first cold visual qualification on exact retained inputs."""
import gc
import json
import os
from pathlib import Path
import shutil
import sys
import time
import xml.etree.ElementTree as ET

from . import qualify as q
from . import visual166_lane as lane


def record_allocation(folder, index, allowed, **facts):
    folder.mkdir(parents=True, exist_ok=True)
    q.save(folder/f"attempt-{index:03}.json", dict(index=index, allowed=allowed, **facts))


def setup(context):
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io
    from .joint166_source_boundary import SourceExecutionBoundary
    from .visual166_runtime import PDFINFO, permitted_pdf_argv
    target = Path(os.environ["MPLCONFIGDIR"])/lane.FONT.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if q.digest(target) != q.digest(lane.FONT):
            raise ValueError("unexpected mutable local font cache")
    else:
        shutil.copyfile(lane.FONT, target)
    isolated_packages(context.root)
    native, execution = NoNative(), SourceExecutionBoundary()
    sys.meta_path[:0] = [native, execution]
    def io_guard(event, args):
        if (event == "subprocess.Popen" and context.mode == "runtime" and sys.argv[1].startswith("batch-")
                and args[0] == str(PDFINFO) and permitted_pdf_argv(args[1], context.lane/"requests")):
            return
        no_runtime_io(event, args)
    sys.addaudithook(io_guard)
    return native, execution


def pure(context):
    from .packet_native.worker import pure as run
    from .visual166_custody import FigureBudget
    prior = lane.verify(context).get("prior_synthetic_figures", 0)
    def record(index, allowed):
        record_allocation(context.lane/"commands/pure/allocations", index, allowed, prior_source_figures=prior)
    budget = FigureBudget(40-prior, on_attempt=record)
    try:
        with budget:
            code = run(context)
    finally:
        q.save(context.lane/"source-figure-allocations.json", dict(attempted=budget.attempted,
            started=budget.started, completed=budget.completed, prior=prior, maximum_cumulative=40))
    path = context.root/context.tests[0]
    modules = [m for m in tuple(sys.modules.values()) if getattr(m, "__file__", None)
               and Path(m.__file__).resolve() == path]
    if len(modules) != 1:
        raise ValueError("exact source test module/figure inventory required")
    figures = modules[0].FIGURES
    if len(figures) > 16:
        raise ValueError("synthetic Figure budget exceeded")
    if budget.started != budget.completed or budget.completed != len(figures):
        raise ValueError("unretained or hidden source Figure allocations")
    from quantbt.viz.domain_renderer import export_figure
    out = context.lane/"pure-figures"; out.mkdir()
    rows = []
    for i, figure in enumerate(figures):
        target = export_figure(figure, out/f"figure-{i+1:02}.png")
        rows.append(dict(path=str(target.relative_to(context.root)), sha256=q.digest(target), bytes=target.stat().st_size))
        figure.clear()
    q.save(context.lane/"pure-figures.json", dict(synthetic_figures=len(figures), exports=rows,
        financial_invocations=0, test_exit_code=code, role="SYNTHETIC_SOURCE_TEST_NOT_ACTUAL_REPLAY"))
    return code


def plan(context):
    from .visual166_inputs import load, plan as build, batches
    value = canonical_plan(build(load(context.root)))
    if any(n == "matplotlib" or n.startswith("matplotlib.") for n in sys.modules):
        raise ValueError("view/page planning must not import the renderer")
    reused = {}
    for path in (p for folder in lane.PREVIOUS_RUNTIME for p in (folder/"requests").glob("*/result.json")):
        row = json.loads(path.read_bytes())
        job = next(j for j in value["jobs"] if j["id"] == path.parent.name)
        if row["status"] != "PASS_ACTUAL_RETAINED_NUMERIC_ARTISTS_AND_EXPORTS" or row["job"] != job:
            raise ValueError("exact desktop reuse identity required")
        for output in row["outputs"]:
            if q.digest(context.root/output["path"]) != output["sha256"]:
                raise ValueError("qualified predecessor export changed")
        reused[job["id"]] = dict(path=str(path.relative_to(context.root)), sha256=q.digest(path),
            basis="UNCHANGED_NUMERIC_EXPORT_CHECKS_OLD_GEOMETRY_SUPERSET_IMPLIES_DRAWN_LABEL_SUBSET")
    expected = {j["id"] for j in value["jobs"]}-{f"financial-{theme}-720x1100" for theme in ("light", "dark")}
    if set(reused) != expected:
        raise ValueError("exact fourteen qualified requests required")
    fresh = [j for j in value["jobs"] if j["id"] not in reused]
    value.update(reused_results=reused, batches=batches(fresh), fresh_figure_instances=sum(j["pages"] for j in fresh))
    q.save(context.lane/"plan.json", value)
    return dict(status="PASS_EXACT_COLD_PAGE_PLAN_NOT_RENDERED", figures=value["figure_instances"],
                batches=len(value["batches"]), financial_invocations=0)


def canonical_plan(value):
    return json.loads(json.dumps(value, allow_nan=False))


def file_facts(paths, *, width, height, pages):
    from matplotlib.image import imread
    rows = []
    expected = dict(png=pages, svg=pages, pdf=1)
    for extension, files in paths.items():
        if len(files) != expected[extension]:
            raise ValueError("export file count differs from full page plan")
        for path in files:
            size = path.stat().st_size
            if not 100 < size <= 8*1024**2:
                raise ValueError("full saved export exceeds per-file measured cap")
            if extension == "png":
                image = imread(path)
                if image.shape[:2] != (round(height*1.5), round(width*1.5)) or image[:, :, :3].std() < .03:
                    raise ValueError("blank or wrong-size exported PNG")
            elif extension == "svg":
                root = ET.parse(path).getroot()
                if root.tag != "{http://www.w3.org/2000/svg}svg" or not root.get("viewBox"):
                    raise ValueError("incomplete exported SVG")
            else:
                with path.open("rb") as stream:
                    head = stream.read(5); stream.seek(max(0, size-1024)); tail = stream.read()
                if head != b"%PDF-" or b"%%EOF" not in tail:
                    raise ValueError("incomplete exported PDF publication")
                from .visual166_runtime import inspect_pdf
                structure = inspect_pdf(path, pages, width, height)
            rows.append(dict(path=str(path.relative_to(lane.ROOT)), bytes=size, sha256=q.digest(path),
                             pdf_structure=structure if extension == "pdf" else None))
    return rows


def render_job(context, job, source):
    from matplotlib import rc_context
    from quantbt.viz.domain_api import plot_domain_result
    from quantbt.viz.domain_renderer import render_domain_view, export_pages
    from .visual166_inputs import view_digest
    from .visual166_oracle import validate_page, validate_coverage
    from .visual166_custody import export_custody
    from .visual166_runtime import no_render_calls
    result, view = source["result"], source["view"]
    before = view_digest(view)
    if before != job["view_digest"]:
        raise ValueError("actual immutable view differs from frozen page plan")
    out = context.lane/"requests"/job["id"]; out.mkdir(parents=True, exist_ok=False)
    q.save(out/"intent.json", dict(job=job, financial_invocations=0, started_at=time.time(), automatic_retry=False))
    denied = []
    first = None
    try:
        sys.setprofile(no_render_calls(denied))
        size = (job["width"]/100, job["height"]/100)
        with export_custody(out) as stages, rc_context({"figure.dpi":100}):
            if job["role"] == "joint":
                first = result.plot(view="canonical", preset="apf", theme=job["theme"], figsize=size, export=out/"plot.png")
                entrypoint = "APFResult.plot"
            elif job["role"] == "wfo":
                first = plot_domain_result(result, view="canonical", preset="wfo", theme=job["theme"], figsize=size, export=out/"plot.png")
                entrypoint = "shared_public_domain_route_on_cold_WFO_data"
            else:
                first = render_domain_view(view, theme=job["theme"], figsize=size, export=out/"plot.png")
                entrypoint = "shared_renderer_on_retained_cold_adapter"
            pages = first.quantbt_pages
            paths = dict(png=tuple(first.quantbt_export_paths))
            q.save(out/"published-png.json", dict(files=[dict(path=str(p.relative_to(context.root)), sha256=q.digest(p)) for p in paths["png"]]))
            if len(pages) != job["pages"]:
                raise ValueError("actual rendered page count differs before further exports")
            for ext in ("svg", "pdf"):
                paths[ext] = export_pages(pages, out/("plot."+ext))
            q.save(out/"published-all.json", dict(files=[dict(path=str(p.relative_to(context.root)), sha256=q.digest(p))
                                                       for files in paths.values() for p in files]))
            if any(view_digest(page.quantbt_view) != before for page in pages):
                raise ValueError("public rebuilt view differs from exact frozen source")
            facts = [validate_page(page, source_view=view) for page in pages]
            if any((r["width"], r["height"]) != (job["width"], job["height"]) for r in facts):
                raise ValueError("wrong rendered canvas dimensions")
            validate_coverage(pages, view)
            outputs = file_facts(paths, width=job["width"], height=job["height"], pages=len(pages))
            if len(stages) != sum(len(p) for p in paths.values()) or any(r["status"] != "COMPLETE_WRITER_STAGE"
                    or q.digest(Path(r["path"])) != r["sha256"] or q.digest(Path(r["destination"])) != r["sha256"] for r in stages):
                raise ValueError("full staged export custody mismatch")
        if denied or view_digest(view) != before:
            raise ValueError("render changed input or crossed execution boundary")
        value = dict(status="PASS_ACTUAL_RETAINED_NUMERIC_ARTISTS_AND_EXPORTS", job=job, entrypoint=entrypoint,
            pages=facts, outputs=outputs, financial_invocations=0,
            evidence_scope=source["role"], pdf_scope="PINNED_PDFINFO_PAGE_COUNT_DIMENSIONS_NOT_RASTERIZED_COMPARISON")
        q.save(out/"result.json", value)
        return value
    finally:
        sys.setprofile(None)
        if first is not None:
            for figure in first.quantbt_pages:
                figure.clear()
        gc.collect()


def batch(context, name):
    from .visual166_inputs import load
    frozen = json.loads((lane.Context("source").lane/"plan.json").read_bytes())
    names = frozen["batches"][int(name.split("-")[1])-1]
    jobs = [next(j for j in frozen["jobs"] if j["id"] == n) for n in names]
    if sum(j["pages"] for j in jobs) > 24 or len(jobs) > 4:
        raise ValueError("whole-request Figure batch exceeded")
    from .visual166_custody import FigureBudget
    sources, rows = load(context.root), []
    used = sum(int(json.loads(p.read_bytes())["allowed"]) for folder in lane.BASE.glob("visual-completion-runtime-*")
               for p in folder.glob("commands/*/allocations/*.json"))
    limit = min(24, 128-used)
    if sum(j["pages"] for j in jobs) > limit:
        raise ValueError("remaining actual Figure allowance insufficient")
    def record(index, allowed):
        record_allocation(context.lane/"commands"/name/"allocations", index, allowed, prior_runtime_figures=used)
    with FigureBudget(limit, on_attempt=record) as budget:
        for job in jobs:
            rows.append(render_job(context, job, sources[job["role"]]))
            print("QUALIFIED_VISUAL_REQUEST "+job["id"], flush=True)
            q.save(context.lane/"commands"/name/(f"progress-{len(rows):02}.json"), rows[-1])
    q.save(context.lane/"commands"/name/"figure-counts.json", dict(attempted=budget.attempted,
        started=budget.started, completed=budget.completed, prior_runtime_figures=used))
    if budget.started != budget.completed or budget.completed != sum(j["pages"] for j in jobs):
        raise ValueError("actual Figure allocations differ from complete frozen batch")
    return dict(status="PASS_COLD_RENDER_BATCH", requests=len(rows), figures=sum(j["pages"] for j in jobs), financial_invocations=0)


def reconcile(context):
    frozen = json.loads((lane.Context("source").lane/"plan.json").read_bytes())
    rows = []
    for job in frozen["jobs"]:
        reuse = frozen.get("reused_results", {}).get(job["id"])
        path = context.root/reuse["path"] if reuse else context.lane/"requests"/job["id"]/"result.json"
        if reuse and q.digest(path) != reuse["sha256"]:
            raise ValueError("reused visual certificate changed")
        value = json.loads(path.read_bytes())
        if value["status"] != "PASS_ACTUAL_RETAINED_NUMERIC_ARTISTS_AND_EXPORTS" or value["job"] != job:
            raise ValueError("all exact frozen visual requests required")
        for record in value["outputs"]:
            if q.digest(context.root/record["path"]) != record["sha256"]:
                raise ValueError("qualified export changed")
        rows.append(value)
    value = dict(status="PASS_FOUR_LOCATED_ROLES_OTHER_DOMAIN_INPUTS_PENDING", requests=rows,
        figure_instances=frozen["figure_instances"], physical_export_files=sum(len(r["outputs"]) for r in rows),
        financial_invocations=0, unresolved_roles=frozen["unresolved_roles"], installed_public_result_proof=False)
    q.save(context.lane/"result.json", value)
    return dict(status=value["status"], figures=value["figure_instances"], exports=value["physical_export_files"], financial_invocations=0)


if __name__ == "__main__":
    context = lane.Context(os.environ["Q121_VISUAL_MODE"])
    lane.verify(context)
    native, execution = setup(context)
    name = sys.argv[1]
    try:
        if name == "pure":
            raise SystemExit(pure(context))
        value = plan(context) if name == "plan" else reconcile(context) if name == "reconcile" else batch(context, name)
    finally:
        from .packet_a_source import IO_DENIALS
        q.save(context.lane/"commands"/name/"boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        execution.verify_loaded()
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("visual source/native/I-O boundary denied")
    print(json.dumps(value, sort_keys=True), flush=True)
