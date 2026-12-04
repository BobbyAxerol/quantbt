"""Pure/public cold projection with explicit no-execution/no-render boundary."""
import json
import sys

from . import qualify as q
from . import domains166_lane as lane

COLD_MODULES = frozenset(("quantbt.backends.financial_observations","quantbt.backends.financial_replay_adapter",
                          "quantbt.backends._risk_reporting","quantbt.backends._package_reporting"))


def setup(context):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary,execution_name
    from .packet_a_source import NoNative,no_runtime_io
    isolated_packages(context.root)
    class ColdBoundary(SourceExecutionBoundary):
        def find_spec(self,name,path=None,target=None):
            return None if name in COLD_MODULES else super().find_spec(name,path,target)

        def verify_loaded(self,modules=None):
            for name,module in tuple((sys.modules if modules is None else modules).items()):
                if execution_name(name) and name not in COLD_MODULES and getattr(module,"__file__",None) is not None:
                    raise ValueError("unregistered execution module in cold visual source: "+name)
    native,execution = NoNative(),ColdBoundary()
    sys.meta_path[:0] = [native,execution]
    sys.addaudithook(no_runtime_io)
    denied = []
    def guard(frame,event,arg):
        if event == "call" and frame.f_globals.get("__name__","").startswith("quantbt.") and frame.f_code.co_name in {
            "simulate","backtest","optimize_params","full_report","run_financial_replay","run_native_financial_replay",
            "run_native_financial_orders","render_domain_view","normalize","reduce_account","path_metrics","scan_drawdown"}:
            denied.append(frame.f_code.co_name)
            raise ValueError("domain source cannot execute, render or recalculate account metrics")
    sys.setprofile(guard)
    return native,execution,denied


def inputs(context):
    from dataclasses import replace
    from quantbt.viz.domain_views import build_domain_view
    from quantbt.viz.domain_layout import plan_pages
    from .domains166_inputs import load,validate_view
    from .visual166_inputs import view_digest
    sources,pins = load(context.root)
    rows = {}
    for name,source in sources.items():
        result = source["result"]
        view = build_domain_view(result,preset=source["preset"])
        value = validate_view(view,result)
        alias = build_domain_view(result,preset="replay")
        if view_digest(replace(alias,preset=source["preset"])) != view_digest(view):
            raise ValueError("explicit native replay panel alias drift")
        sizes = {f"{w}x{h}":len(plan_pages(view,(w/100,h/100))) for w,h in ((1440,1000),(720,1100))}
        value.update(source_manifest_sha256=source["manifest_sha256"],public_class=type(result).__module__+"."+type(result).__qualname__,
            scope=source["scope"],preset=source["preset"],view_digest=view_digest(view),pages_per_theme=sizes,
            panel_keys=[p.key for p in view.panels],financial_invocations=0,figures=0)
        q.save(context.lane/(name+"-view.json"),value)
        rows[name] = value
    q.save(context.lane/"input-views.json",dict(status="PASS_THREE_ACTUAL_COLD_PUBLIC_PROJECTIONS_NOT_RENDERED",
        sources=rows,pins=pins,financial_invocations=0,figures=0,render_admission=False))
    return dict(status="PASS_THREE_ACTUAL_COLD_PUBLIC_PROJECTIONS_NOT_RENDERED",sources=len(rows),financial_invocations=0)


if __name__ == "__main__":
    context = lane.Context()
    lane.verify(context)
    native,execution,denied = setup(context)
    name = sys.argv[1]
    try:
        if name == "pure":
            from .packet_native.worker import pure
            raise SystemExit(pure(context))
        result = inputs(context)
    finally:
        sys.setprofile(None)
        from .packet_a_source import IO_DENIALS
        matplotlib = [n for n in sys.modules if n == "matplotlib" or n.startswith("matplotlib.")]
        q.save(context.lane/"commands"/name/"boundary.json",dict(native=native.denied,execution=execution.denied,
            io=IO_DENIALS,execution_calls=denied,matplotlib_modules=matplotlib))
        execution.verify_loaded()
        if native.denied or execution.denied or IO_DENIALS or denied or matplotlib:
            raise ValueError("domain source/cold boundary violated")
    print(json.dumps(result,sort_keys=True),flush=True)
