"""One cold twelve-Figure options geometry diagnosis; never a PASS substitute."""
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
from types import SimpleNamespace

from . import qualify as q
from . import final166_visual_lane as lane


def bounds(figure):
    from .visual166_geometry import drawn_tick_labels
    renderer = figure.canvas.get_renderer()
    axes = [a for a in figure.axes if hasattr(a,"quantbt_source_key")]
    texts,overlaps = [],[]
    for owner in [None,*axes]:
        values = figure.texts if owner is None else [owner._left_title,owner.title,*owner.texts]
        if owner is not None and owner.axison:
            values += [owner.xaxis.label,owner.yaxis.label,owner.xaxis.get_offset_text(),owner.yaxis.get_offset_text()]
            values += drawn_tick_labels(owner.xaxis)+drawn_tick_labels(owner.yaxis)
        for text in values:
            if not text.get_text(): continue
            box = text.get_window_extent(renderer)
            row = dict(owner=None if owner is None else owner.quantbt_source_key,text=text.get_text(),
                visible=text.get_visible(),bounds=list(map(float,box.bounds)))
            texts.append(row)
            for other in axes:
                if other is owner: continue
                crossing = box.intersection(box,other.get_window_extent(renderer))
                if crossing is not None and crossing.width > 2 and crossing.height > 2:
                    overlaps.append(dict(**row,other=other.quantbt_source_key,
                        intersection=list(map(float,crossing.bounds))))
    return dict(page=figure.quantbt_page_number,texts=texts,overlaps=overlaps,
        axes=[dict(key=a.quantbt_source_key,bounds=list(map(float,a.get_window_extent(renderer).bounds))) for a in axes])


def main():
    from .owner import runtime_owner
    from .domains166_visual_worker import setup
    root = lane.BASE/"final166-geometry-diagnostic-02"; root.mkdir()
    context = SimpleNamespace(root=lane.ROOT,lane=root,mode="runtime")
    work = root/"scratch/pytest"; work.mkdir(parents=True)
    (root/"allocations").mkdir()
    os.environ["MPLCONFIGDIR"] = str(work)
    before = lane.verify(lane.Context("runtime")); lane.resources(lane.Context("runtime"),entry=True)
    q.save(root/"entry.json",dict(start=time.time(),source_seal_sha256=q.digest(lane.Context("runtime").lane/"seal.json"),
        limits=dict(figures=12,command_seconds=120,rss_bytes=1024**3,retained_bytes=2*1024**2),
        original_runtime_deadline=before["deadline"],financial_invocations=0,
        cleanup_inventory=[str(work.relative_to(lane.ROOT))]))
    started = time.monotonic(); failure,first,rows = None,None,[]
    try:
        with runtime_owner(lane.ROOT/".maturin/q121-runtime-owner.lock",phase="Q121-options-geometry-cold-diagnostic",command=__file__):
            native,execution = setup(context)
            from .final166_visual_inputs import load
            from quantbt.viz.domain_views import build_domain_view
            from quantbt.viz.domain_renderer import render_domain_view
            from .visual166_custody import FigureBudget
            from .visual166_geometry import validate_geometry
            from .visual166_runtime import no_render_calls
            from .visual166_inputs import view_digest
            public = load()["options"]["result"]; view = build_domain_view(public,preset="options")
            q.save(root/"view.json",dict(identity=view_digest(view),preset=view.preset,scope=view.scope))
            def record(index,allowed):
                q.save(root/"allocations"/f"attempt-{index:03d}.json",dict(index=index,allowed=allowed,
                    prior_figures=28,evidence="DIAGNOSTIC_NOT_QUALIFIED_EXPORT"))
            denied = []; sys.setprofile(no_render_calls(denied))
            with FigureBudget(12,on_attempt=record) as budget:
                first = render_domain_view(view,theme="light",figsize=(14.4,10.))
                for figure in first.quantbt_pages:
                    value = bounds(figure)
                    try: validate_geometry(figure); value["geometry"] = "PASS_DIAGNOSTIC_ONLY"
                    except ValueError as error: value["geometry"] = str(error)
                    q.save(root/f"page-{figure.quantbt_page_number:03d}.json",value); rows.append(value)
            sys.setprofile(None)
            from .packet_a_source import IO_DENIALS
            execution.verify_loaded()
            if native.denied or execution.denied or IO_DENIALS or denied: raise ValueError("diagnostic crossed execution boundary")
            if time.monotonic()-started > 120 or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024 > 1024**3:
                raise ValueError("diagnostic time/RSS cap exceeded")
            q.save(root/"diagnosis.json",dict(status="COLD_GEOMETRY_DIAGNOSIS_NOT_QUALIFIED_RENDER",pages=rows,
                figures=budget.started,financial_invocations=0,denials=denied))
    except BaseException:
        failure = traceback.format_exc()
    finally:
        sys.setprofile(None)
        if first is not None:
            for figure in first.quantbt_pages: figure.clear()
        q.save(root/"receipt.json",dict(status="DIAGNOSIS_RETAINED" if failure is None else "FAIL_RETAINED",
            error=failure,wall_seconds=time.monotonic()-started,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            pages=len(rows),financial_invocations=0))
    print(json.dumps(dict(error=failure,pages=len(rows),overlaps=[dict(page=r["page"],items=r["overlaps"]) for r in rows if r["overlaps"]]),sort_keys=True))
    return int(failure is not None)


if __name__ == "__main__": raise SystemExit(main())
