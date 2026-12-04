"""Exact fixed-path error classification; custody never means financial PASS."""
from . import error_catalog_v2 as c, error_provenance_v2 as p
from .requests import ROOT
from .source_traceback_plan import build


def live_plan(pins, *, worker_functions=None):
    if worker_functions is None:
        from .night_native import _run, invoke
        worker_functions = (_run, invoke)
    if type(worker_functions) is not tuple or len(worker_functions) != 2:
        raise ValueError("exact executing worker functions required")
    from quantbt.endpoint import QuantBTEndpoint
    from quantbt.backends.financial_order_adapter import run_native_financial_orders
    from quantbt.core.financial_replay import run_financial_replay
    plan = build(pins, functions=(*worker_functions, QuantBTEndpoint.simulate, QuantBTEndpoint.backtest,
        run_native_financial_orders, run_financial_replay))
    if plan.unproved:
        raise ValueError("live native-error source binding failed: "+str(plan.unproved))
    return plan


def reason(message):
    table = c.LiteralTable(p.ARGUMENT_ENCLOSURE, p.SOURCE_PINS, ())
    row = c.parse_message(message, literals=table)
    valid = (row["variant"] in c.NO_ARGUMENT_CODES
        or row["variant"] == "InvalidInput" and row["arguments"][0] in p.INVALID_INPUT_LITERALS
        or row["variant"] == "NumericContract" and row["arguments"] in p.NUMERIC_CONTRACT_PAIRS)
    if not valid or row["message_bytes"] > 168:
        raise c.Uncertified("financial error outside the pinned constructor domain")
    return row, table


def capture(error, *, pins, worker_functions=None):
    proof = p.qualify(ROOT)
    if not proof.get("source_closed"):
        raise c.Uncertified("financial error source census changed")
    _, table = reason(str(error))
    return c.capture_exception(error, plan=live_plan(pins, worker_functions=worker_functions), literals=table)
