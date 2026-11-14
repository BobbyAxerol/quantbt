"""Source-canonical traceback proof; runtime must separately bind live code."""
import hashlib
from pathlib import Path
import sys
import traceback
from types import FunctionType

from . import error_catalog_v2 as c
from .requests import ROOT

FUNCTIONS = (
    ("tools/q121_runtime/packet_public/night_native.py", "_run"),
    ("tools/q121_runtime/packet_public/night_native.py", "invoke"),
    ("src/quantbt/endpoint.py", "QuantBTEndpoint.simulate"),
    ("src/quantbt/endpoint.py", "QuantBTEndpoint.backtest"),
    ("src/quantbt/backends/financial_order_adapter.py", "run_native_financial_orders"),
    ("src/quantbt/core/financial_replay.py", "run_financial_replay"),
)


def build(pins, *, functions=None):
    sources = {name: (ROOT/name).read_bytes() for name, _ in FUNCTIONS}
    selected = {name: pins[name] for name in sources}
    for name, raw in sources.items():
        if hashlib.sha256(raw).hexdigest() != selected[name]:
            raise ValueError("traceback source authority changed: "+name)
    if functions is None:
        compiled = {name: {code.co_qualname: code for code in c._codes(compile(raw,
            str(ROOT/name), "exec", dont_inherit=True, optimize=sys.flags.optimize))}
            for name, raw in sources.items()}
        # Function objects are inspected only. No module/function code executes.
        functions = tuple(FunctionType(compiled[name][qualified], {}) for name, qualified in FUNCTIONS)
    if type(functions) is not tuple or len(functions) != len(FUNCTIONS):
        raise ValueError("complete live or source-canonical six-frame roster required")
    frames = tuple(c.FrameBinding(name, function) for (name, _), function in zip(FUNCTIONS, functions, strict=True))
    formatter = Path(traceback.__file__).read_bytes()
    return c.bind_traceback(frames, sources=sources, pins=selected, formatter_source=formatter)


def report(pins, *, message_bytes):
    plan = build(pins)
    result = plan.bound(message_bytes)
    result.update(schema="quantbt.packet_a.source_canonical_traceback.v1", binding="SOURCE_CANONICAL_NOT_LIVE",
        runtime_live_binding_required_before_finance=True, source_pins=dict(plan.source_pins),
        formatter_sha256=plan.formatter_sha256, native_execution_authorized=False)
    return result
