"""Controlled catch boundary for a separately approved future native consumer.

Defining this function is not execution authority. Source/pure qualification
never calls it or constructs an endpoint. Unknown Python/OS failures are outside
the known native ValueError domain, not silently normalized to successful output.
"""
import ast
from pathlib import Path

from .wire_schema import need

# invoke -> simulate -> backtest -> run_native_financial_orders ->
# run_financial_replay -> PyO3 batch. Caller frames cannot enter a caught tb.
FRAME_COUNT = 5
FILENAME_BYTES, FUNCTION_BYTES, SOURCE_SPAN_BYTES = 192, 64, 768
NATIVE_ERROR_BYTES = 1024
TRACEBACK_BYTES = FRAME_COUNT*(FILENAME_BYTES+FUNCTION_BYTES+SOURCE_SPAN_BYTES+64)+NATIVE_ERROR_BYTES+128
SITES = (("tools/q121_runtime/limited165/combined_invocation.py", "capture_supported_call", "simulate"),
         ("src/quantbt/endpoint.py", "QuantBTEndpoint.simulate", "backtest"),
         ("src/quantbt/endpoint.py", "QuantBTEndpoint.backtest", "run_native_financial_orders"),
         ("src/quantbt/backends/financial_order_adapter.py", "run_native_financial_orders", "run_financial_replay"),
         ("src/quantbt/core/financial_replay.py", "run_financial_replay", "run_financial_account_v1"))


def _span_bound(path, qualified_name, target, *, firstlineno=None):
    lines = path.read_text().splitlines()
    tree = ast.parse("\n".join(lines), filename=str(path))
    parts = qualified_name.split(".")
    need(all(part.isidentifier() for part in parts), "supported invocation qualified name")
    scope = tree
    for owner in parts[:-1]:
        owners = [n for n in scope.body if isinstance(n, ast.ClassDef) and n.name == owner]
        need(len(owners) == 1, "unique invocation owner")
        scope = owners[0]
    functions = [n for n in scope.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name == parts[-1]]
    need(len(functions) == 1, "unique invocation function")
    function = functions[0]
    start = min([function.lineno] + [n.lineno for n in function.decorator_list])
    need(firstlineno is None or firstlineno == start, "invocation source location")
    calls = [n for n in ast.walk(function) if isinstance(n, ast.Call)
             and (getattr(n.func, "id", None) or getattr(n.func, "attr", None)) == target]
    need(len(calls) == 1, "unique native route callsite")
    call = calls[0]
    bound = 2*sum(len(s.encode()) for s in lines[call.lineno-1:call.end_lineno]) + 32
    need(bound <= SOURCE_SPAN_BYTES, "source span exceeds invocation domain")
    return bound


def source_preflight(root):
    return tuple(dict(path=p, function=f, target=t, source_span_bytes=_span_bound(Path(root)/p, f, t))
                 for p, f, t in SITES)


def _frame_preflight(code, qualified_name, target):
    need(code.co_qualname == qualified_name and code.co_name == qualified_name.split(".")[-1],
         "invocation code qualified name")
    need(len(code.co_filename.encode()) <= FILENAME_BYTES
         and len(code.co_name.encode()) <= FUNCTION_BYTES, "invocation frame bound")
    return _span_bound(Path(code.co_filename), qualified_name, target, firstlineno=code.co_firstlineno)


def failure_domain():
    return dict(schema="quantbt.q121165.caught_native_error_domain.v1",
        frames=FRAME_COUNT, filename_bytes=FILENAME_BYTES,
        function_bytes=FUNCTION_BYTES, rendered_source_span_bytes=SOURCE_SPAN_BYTES,
        message_bytes=NATIVE_ERROR_BYTES, traceback_bytes=TRACEBACK_BYTES,
        fits=TRACEBACK_BYTES <= 8192,
        invocation="tools.q121_runtime.limited165.combined_invocation.capture_supported_call",
        arbitrary_python_or_os_exception_certified=False,
        runtime_origin_and_source_span_preflight_required=True)


def capture_supported_call(endpoint, request, *, case_id):
    """Future authorized harness only: catch before propagation adds frames."""
    from quantbt.endpoint import QuantBTEndpoint
    from quantbt.backends.financial_order_adapter import run_native_financial_orders
    from quantbt.core.financial_replay import run_financial_replay
    from .combined_requests import qualify_input
    need(type(endpoint) is QuantBTEndpoint, "exact public endpoint required")
    qualify_input(case_id, request)
    config = endpoint.config
    need(config.mode == "orders" and config.backend == "native_event" and config.native_backend == "rust"
         and config.report_level == "audit"
         and config.metadata.get("event_accounting_backend") == "native_currency_v1"
         and config.metadata.get("financial_order_input_mode") == "orders"
         and config.metadata.get("financial_family_spec") is None, "fixed financial public route")
    functions = (capture_supported_call, QuantBTEndpoint.simulate, QuantBTEndpoint.backtest,
                 run_native_financial_orders, run_financial_replay)
    for function, (_, qualified_name, target) in zip(functions, SITES, strict=True):
        # This rejects unsupported staging/origin/code layouts before mutation.
        _frame_preflight(function.__code__, qualified_name, target)
    try:
        result = endpoint.simulate(financial_request=request)
    except ValueError as error:
        # No traceback rewriting, chaining, retries, repr/pickle or truncation.
        return None, error
    return result, None
