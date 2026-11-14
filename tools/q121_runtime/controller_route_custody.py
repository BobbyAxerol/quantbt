"""Cold failure ownership; no native invocation or production monkey patch."""
import ast
from dataclasses import dataclass
import sys
import traceback
from types import CodeType

from . import controller_fixed_profile as profile
from . import controller_output_inventory as inventory
from .packet_public.error_catalog_v2 import _same_code

ADAPTER = "src/quantbt/backends/financial_order_adapter.py"
FUNCTION = "run_native_financial_orders"


def _codes(code):
    yield code
    for child in code.co_consts:
        if type(child) is CodeType:
            yield from _codes(child)


def adapter_code(*, root=inventory.ROOT, source_pins=None):
    pins = inventory.verify_build_sources(root) if source_pins is None else source_pins
    profile._need(type(pins) is dict and ADAPTER in pins, "exact adapter source mapping required")
    raw = (root / ADAPTER).read_bytes()
    profile._need(inventory.digest(root / ADAPTER) == pins[ADAPTER], "adapter source drift")
    codes = {c.co_qualname:c for c in _codes(compile(raw, str(root / ADAPTER), "exec",
        dont_inherit=True, optimize=sys.flags.optimize))}
    code = codes[FUNCTION]
    tree = ast.parse(raw)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == FUNCTION)
    calls = [n for n in ast.walk(node) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Name) and n.func.id == "adapt_native_financial_result"]
    profile._need(len(calls) == 1, "one exact adaptation call required")
    positions = {(n.lineno,n.end_lineno,n.col_offset,n.end_col_offset) for n in calls}
    profile._need(positions <= set(code.co_positions()), "adapter call cursor source proof")
    return code, positions


@dataclass(frozen=True)
class FailureCustody:
    """Strong references preserve original failure/owner before any encoding."""
    error: BaseException
    native: object
    route: str
    owner_source: str
    evidence: tuple
    certified: bool = False


def retain_failure(error, *, root=inventory.ROOT, source_pins=None):
    """Recover only at the exact post-success adaptation call site.

    Ownership is separate from exception qualification. Unknown attributes,
    frames, chains and getters stay on the original objects, never normalized
    away to make the output pass. No exception attributes are mutated.
    """
    profile._need(isinstance(error, BaseException), "original exception required")
    code, positions = adapter_code(root=root, source_pins=source_pins)
    owners, evidence = [], []
    cursor = error.__traceback__
    while cursor is not None:
        frame = cursor.tb_frame
        if _same_code(frame.f_code, code):
            profile._need(frame.f_globals.get("__file__") == str(root / ADAPTER), "adapter frame origin")
            offset = cursor.tb_lasti
            slots = tuple(frame.f_code.co_positions())
            profile._need(type(offset) is int and offset >= 0 and offset % 2 == 0
                          and offset//2 < len(slots), "adapter traceback cursor")
            position = slots[offset//2]
            if position in positions:
                profile._need("native" in frame.f_locals, "committed native owner missing")
                owners.append(frame.f_locals["native"])
                evidence.append((ADAPTER,FUNCTION,position))
        cursor = cursor.tb_next
    profile._need(len(owners) <= 1, "ambiguous adapter native owner")
    attached = vars(error).get("quantbt_financial_partial")
    if owners:
        profile._need(owners[0] is not None, "successful native call returned no owner")
        profile._need(attached is None or attached is owners[0], "conflicting exception/native owners")
        return FailureCustody(error, owners[0], "post_success_adapter", "EXACT_ADAPTER_FRAME", tuple(evidence))
    if attached is not None:
        return FailureCustody(error, attached, "native_batch_candidate", "ORIGINAL_EXCEPTION_ATTRIBUTE", ())
    return FailureCustody(error, None, "ingress_or_unknown", "NO_OWNER_IN_AVAILABLE_EVIDENCE", ())


def packet_arguments(custody):
    """Use the shared full-output codec, preserving a late committed owner once."""
    from types import SimpleNamespace
    profile._need(type(custody) is FailureCustody, "typed failure custody required")
    profile._need(custody.certified is False, "custody is not exception certification")
    if custody.route == "post_success_adapter":
        # No public wrapper was returned. Do not invent its metadata/history.
        return SimpleNamespace(native=custody.native, metadata=None, observation_history=None), custody.error
    return None, custody.error


def validate_packet_flags(packet_manifest, *, has_exception):
    """The shared codec's completeness bit is capture status, not finance PASS."""
    profile._need(type(packet_manifest) is dict and type(has_exception) is bool, "packet status metadata")
    return dict(capture_complete=packet_manifest.get("complete_output") is True,
        financial_status="FAIL" if has_exception else "NOT_ASSESSED",
        exception_certified=False, accounting_certified=False, native_execution_proved=False)


def authored_adapter(function_globals, *, root=inventory.ROOT):
    """Test-only exact compiled body with caller-supplied synthetic dependencies.

    It is intentionally not an execution route or a production replacement.
    Native import guards remain active. The caller must label every packet as
    synthetic; actual native admission may not call this helper.
    """
    raw = (root / ADAPTER).read_bytes()
    expected, _ = adapter_code(root=root)
    node = next(n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name == FUNCTION)
    future = [n for n in ast.parse(raw).body if isinstance(n, ast.ImportFrom) and n.module == "__future__"]
    module = ast.Module(body=[*future, node], type_ignores=[])
    namespace = dict(function_globals, __file__=str(root / ADAPTER),
        __name__="synthetic_exact_adapter", __package__="quantbt.backends")
    exec(compile(module, str(root / ADAPTER), "exec", dont_inherit=True,
                 optimize=sys.flags.optimize), namespace)
    function = namespace[FUNCTION]
    profile._need(_same_code(function.__code__, expected), "authored adapter must retain exact body/code")
    return function


def source_limitations():
    """Do not promote custody to a source-closed full exception envelope."""
    return dict(status="OWNER_RECOVERY_IMPLEMENTED_COMPLETE_EXCEPTION_BOUND_HELD",
        known_routes=("ingress_or_unknown", "native_batch_candidate", "post_success_adapter"),
        live_account_invocations=0, native_execution_authorized=False,
        unresolved=("EXACT_FULL_TRACEBACK_FOR_EACH_NEW_ROUTE",
            "PY03_EXTRACTION_CAST_ITER_AND_SHARED_CALLER_FLOW",
            "CAPTURE_FAILURE_FIELDS_AND_OWNER_MEMBERSHIP"),
        unknown_error_policy="KEEP_ORIGINAL_ERROR_AND_AVAILABLE_OWNER_STOP_UNQUALIFIED",
        formatter_sha256=inventory.digest(traceback.__file__))
