"""Exact retained chart inputs and page census, never financial execution."""
from hashlib import sha256
import json

from . import qualify as q

ROLES = ("joint", "wfo", "account", "financial")
CANVASES = ((1440, 1000), (720, 1100))
THEMES = ("light", "dark")


def view_digest(view):
    view.validate_snapshot()
    h = sha256()
    def text(value):
        h.update(json.dumps(value, sort_keys=True, ensure_ascii=True).encode())
    text((view.domain, view.preset, view.scope, view.metadata, view.warnings))
    for panel in view.panels:
        text((panel.key, panel.title, panel.unit, panel.status, panel.reason, panel.facts))
        for series in panel.series:
            text((series.key, series.label, series.unit, series.role, series.kind, series.clock,
                  series.labels, series.projected, series.entity))
            for array in (series.x, series.y, series.valid):
                text((array.dtype.str, array.shape)); h.update(array.tobytes())
    return h.hexdigest()


def load(root):
    from quantbt.diagnostics.apf.results import APFResult
    from quantbt.mode5.dossier.records import Record
    from quantbt.viz.domain_views import build_domain_view
    from .apf166_visual_inputs import read_actual_inputs, build_input_view
    from .joint166_documents import read_document
    base = root/".maturin/q121-16-6/attempt-001/joint-economics-01"
    refs = json.loads((base/"analysis/documents.json").read_bytes())
    result = APFResult(Record.of(read_document(base/"analysis/canonical",
        manifest_sha256=refs["documents"]["canonical"]["manifest_sha256"], binding=refs["binding"])))
    if result.identity != "e082af0470067b53d050089e65f720b6ae32e5fd439e8d0754f6c8f72cae641d":
        raise ValueError("exact qualified joint-account report required")
    values = dict(joint=dict(result=result, view=build_domain_view(result, preset="apf"),
        pins={str((base/"analysis/documents.json").relative_to(root)):q.digest(base/"analysis/documents.json")},
        role="ACTUAL_JOINT_CANONICAL_SOURCE_RESULT_NOT_INSTALLED_PROOF"))
    for source in read_actual_inputs(root):
        if source.view_data is None:
            raise ValueError("registered retained role unavailable: "+source.role)
        values[source.role] = dict(result=source.view_data, view=build_input_view(source),
            pins={p.path:p.sha256 for p in source.pins},
            role="ACTUAL_RETAINED_COLD_DATA_ADAPTER_NOT_RESTORED_PUBLIC_RESULT")
    if set(values) != set(ROLES):
        raise ValueError("exact located four-role roster required")
    return values


def batches(jobs, *, maximum=24):
    if type(maximum) is not int or maximum < 1:
        raise ValueError("positive Figure batch limit required")
    result, current, used = [], [], 0
    for row in jobs:
        count = row["pages"]
        if type(count) is not int or not 0 < count <= maximum:
            raise ValueError("whole logical request exceeds Figure batch admission")
        if current and (used+count > maximum or len(current) == 4):
            result.append(current); current, used = [], 0
        current.append(row["id"]); used += count
    if current:
        result.append(current)
    return result


def plan(inputs):
    from quantbt.viz.domain_layout import plan_pages
    if set(inputs) != set(ROLES):
        raise ValueError("exact located visual roster required")
    jobs = []
    for role in ROLES:
        view = inputs[role]["view"]
        for width, height in CANVASES:
            pages = plan_pages(view, (width/100, height/100))
            for theme in THEMES:
                jobs.append(dict(id=f"{role}-{theme}-{width}x{height}", role=role, theme=theme,
                    width=width, height=height, pages=len(pages), view_digest=view_digest(view),
                    panel_keys=[p.key for p in view.panels], evidence_role=inputs[role]["role"],
                    expected_png_files=len(pages), expected_svg_files=len(pages), expected_pdf_files=1,
                    tiles=[[(t.source_key, len(t.panel.series), len(t.facts)) for t in p.tiles] for p in pages]))
    figures = sum(row["pages"] for row in jobs)
    if figures > 128:
        raise ValueError("new visual tranche total Figure cap exceeded before render")
    return dict(schema="quantbt.q121166.visual_plan.v1", status="PLANNED_NOT_RENDERED",
        jobs=jobs, batches=batches(jobs), figure_instances=figures,
        format_page_equivalents=3*figures, physical_export_files=2*figures+len(jobs),
        financial_invocations=0, unresolved_roles=["actual-leg-arbitrage", "intrabar", "options"],
        source_inputs={role:inputs[role]["pins"] for role in ROLES})
