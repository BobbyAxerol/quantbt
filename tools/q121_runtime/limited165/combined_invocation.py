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


def _span_bound(path, function_name, target):
    lines = path.read_text().splitlines()
    tree = ast.parse("\n".join(lines), filename=str(path))
    functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name == function_name]
    need(len(functions) == 1, "unique invocation function")
    calls = [n for n in ast.walk(functions[0]) if isinstance(n, ast.Call)
             and (getattr(n.func, "id", None) or getattr(n.func, "attr", None)) == target]
    need(len(calls) == 1, "unique native route callsite")
    call = calls[0]
    bound = 2*sum(len(s.encode()) for s in lines[call.lineno-1:call.end_lineno]) + 32
    need(bound <= SOURCE_SPAN_BYTES, "source span exceeds invocation domain")
    return bound


def source_preflight(root):
    sites = (("tools/q121_runtime/limited165/combined_invocation.py", "capture_supported_call", "simulate"),
             ("src/quantbt/endpoint.py", "simulate", "backtest"),
             ("src/quantbt/endpoint.py", "backtest", "run_native_financial_orders"),
             ("src/quantbt/backends/financial_order_adapter.py", "run_native_financial_orders", "run_financial_replay"),
             ("src/quantbt/core/financial_replay.py", "run_financial_replay", "run_financial_account_v1"))
    return tuple(dict(path=p, function=f, target=t, source_span_bytes=_span_bound(Path(root)/p, f, t))
                 for p, f, t in sites)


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
    for function in functions:
        code = function.__code__
        need(len(code.co_filename.encode()) <= FILENAME_BYTES
             and len(code.co_name.encode()) <= FUNCTION_BYTES, "invocation frame bound")
        # This rejects unsupported staging/origin/code layouts before mutation.
        target = {"capture_supported_call": "simulate", "simulate": "backtest",
            "backtest": "run_native_financial_orders", "run_native_financial_orders": "run_financial_replay",
            "run_financial_replay": "run_financial_account_v1"}[code.co_name]
        _span_bound(Path(code.co_filename), code.co_name, target)
    try:
        result = endpoint.simulate(financial_request=request)
    except ValueError as error:
        # No traceback rewriting, chaining, retries, repr/pickle or truncation.
        return None, error
    return result, None
