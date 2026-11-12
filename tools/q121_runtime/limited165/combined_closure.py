"""Exact-request successful-output proof, distinct from invocation failure proof."""
from dataclasses import replace
import hashlib
from pathlib import Path

from . import combined_counts, combined_literals, combined_output
from .wire_schema import Layout, fingerprint, need
from .combined_invocation import failure_domain, source_preflight

ROOT = combined_output.ROOT
COMPONENT_PINS = {
    "tools/q121_runtime/limited165/combined_counts.py": "13169f0738903c554c41f88cf27a928a1d2fa294497409ec76442723e4c3357f",
    "tools/q121_runtime/limited165/combined_literals.py": "bd63f966e34a00816f79db2301eb4aefd92fcfef12e18f6c7afdfc0f4aba91c2",
    "tools/q121_runtime/limited165/combined_invocation.py": "94a1b842a6296dfbe6347efa9cf1bf3ae5e208b7a7eb00847746b241a9ca13ee",
    "src/quantbt/core/financial_replay.py": "2c2b04d96829eeffc91954839a448e6f63633dbbd0390caa8bb3bc1ae2872614"}


def component_changes(root):
    return {n for n, sha in COMPONENT_PINS.items() if not (Path(root)/n).is_file()
            or (Path(root)/n).is_symlink() or hashlib.sha256((Path(root)/n).read_bytes()).hexdigest() != sha}


def _rewrite(node, path=()):
    # These fixed requests contain only numeric identities/decimal units and
    # source ASCII enums/literals; there are no user aliases or dynamic labels.
    fields = tuple((name, _rewrite(child, (*path, name))) for name, child in node.fields)
    item = None if node.item is None else _rewrite(node.item, (*path, "[]"))
    node = replace(node, fields=fields, item=item)
    if node.kind == "str":
        node = replace(node, text_domain="printable_ascii")
    if path == ("order_execution", "algorithms", "trace_descriptions", "[]"):
        # Fixed request: command/order IDs <=900000, no amendment/quote demand,
        # 11 OrderPlace fields, largest scalar 100000 plus static Debug labels.
        node = replace(node, maximum=384)
    if path in (("observation_history", "issues"), ("buffers", "issues")):
        return node
    return node


def _field(node, name, value):
    need(node.kind == "object" and name in dict(node.fields), "known closure field")
    return replace(node, fields=tuple((n, value if n == name else c) for n, c in node.fields))


def plan_for(request, *, case_id, root=ROOT):
    from .combined_requests import qualify_input
    qualification = qualify_input(case_id, request)
    need(not component_changes(root), "closure component source changed")
    need(not combined_output.verify_sources(root), "combined emitter source changed")
    algebra = combined_counts.derive(request, case_id=case_id, root=root)
    counts = combined_output.CombinedCounts(**algebra["counts"])
    plan = combined_output.build_combined_layout(counts,
        metadata=combined_output.metadata_layout(request), risk=Layout("null"))
    plan = combined_literals.tighten_static_layout(plan, root=root)
    native = _rewrite(plan.native)
    outstanding = dict(native.fields)["carry_outstanding"]
    # Fixed numeric IDs/counts and static FinancialError (no String/Vec fields).
    # No debt/claim/product/user-label formatting is reachable in these trees.
    native = _field(native, "carry_outstanding", replace(outstanding,
        item=replace(outstanding.item, maximum=256)))
    # All supplied prices remain present, finite and fresh through <=100ns;
    # sources/fills/quantums are numeric, so valid valuation has no issue text.
    history = dict(native.fields)["observation_history"]
    issues = dict(history.fields)["issues"]
    history = _field(history, "issues", replace(issues, item=replace(issues.item, maximum=0)))
    native = _field(native, "observation_history", history)
    public = _rewrite(plan.history)
    header = dict(public.fields)["header"]
    public_issues = dict(header.fields)["issues"]
    header = _field(header, "issues", replace(public_issues, item=replace(public_issues.item, maximum=0)))
    public = _field(public, "header", header)
    plan = replace(plan, native=native, history=public, metadata=_rewrite(plan.metadata))
    wire = plan.preflight()
    good_counts = all(algebra[k] for k in ("observations_complete_by_count", "order_capacity_proved",
        "per_order_report_capacity_proved", "total_report_capacity_proved"))
    return ClosureProof(case_id, plan, algebra, qualification["request_sha256"],
                        good_counts and wire["status"] == "DECLARED_WIRE_DOMAIN_FITS", Path(root))


class ClosureProof:
    def __init__(self, case, plan, algebra, request_sha256, successful_output_bound, root):
        self.case_id, self.capture_plan, self.algebra = case, plan, algebra
        self.request_sha256 = request_sha256
        self.successful_output_bound = successful_output_bound
        self.root = root

    def certificate(self):
        bad = sorted(set(combined_output.verify_sources(self.root))
                     | set(combined_counts.verify_sources(self.root))
                     | set(combined_literals.verify_sources(self.root)) | component_changes(self.root))
        wire = self.capture_plan.preflight() if not bad else None
        errors = failure_domain()
        sites = source_preflight(self.root) if not bad else ()
        bounded = bool(self.successful_output_bound and not bad and errors["fits"])
        return dict(schema="quantbt.q121165.combined_closure.v1", case_id=self.case_id,
            request_sha256=self.request_sha256, source_failures=bad,
            status="SOURCE_DOMAIN_FITS_PRECALL_GATES_REQUIRED" if bounded else "HOLD_OUTPUT_ADMISSION",
            actual_source_certified=bounded,
            successful_output_bound=bool(self.successful_output_bound and not bad),
            complete_output_bound=bounded, native_execution_authorized=False,
            layout_sha256=fingerprint(self.capture_plan.root) if not bad else None,
            count_algebra=self.algebra, wire=wire,
            exception_scope="KNOWN_NATIVE_VALUEERROR_PLUS_EXPOSED_PARTIAL_NOT_ARBITRARY_PYTHON_EXCEPTIONS",
            failure_domain=errors, invocation_source_sites=sites,
            native_conformance="NOT_EVALUATED",
            mandatory_precall=["FRESH_EXACT_WHEEL_ORIGIN", "SOURCE_PINS", "CONTROLLED_CATCH_BOUNDARY",
                "FRAME_FILENAME_FUNCTION_SOURCE_SPAN", "DURABLE_INTENT_AND_FULL_FAILURE_CUSTODY"],
            unresolved=[] if bounded else (["SOURCE_PINS"] if bad else [])
                + ([] if self.successful_output_bound else ["SUCCESS_OUTPUT_BOUND"]),
            truncation=False, cap_increase=False, native_calls=0)
