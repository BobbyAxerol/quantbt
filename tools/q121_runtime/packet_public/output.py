"""Finite declarations and honest unresolved bounds for the new output schema."""
from dataclasses import asdict, dataclass, replace

from ..limited165.actual_domains import domain, fixed
from ..limited165.combined_output import CombinedCounts, build_combined_layout, metadata_values
from ..limited165.wire_capture import object_layout
from ..limited165.wire_schema import Layout, wire_bounds, validate_roster
from .roster import inventory


def _int(bits=64, optional=False):
    return Layout("int", maximum=bits, nullable=optional)


def _text(size=128, optional=False):
    return Layout("str", maximum=size, nullable=optional)


def _list(item, count, optional=False):
    return Layout("list", item=item, maximum=count, nullable=optional)


def frontier_layout(*, orders, currencies=2, positions=0):
    integer, u32, boolean = _int(), _int(32), Layout("bool")
    counts = fixed((integer,)*7)
    pending = replace(fixed((integer, _text(8))), nullable=True)
    order = fixed((integer, integer, integer, _text(16), pending,
        fixed((integer,)*7), integer, _int(optional=True), _list(fixed((_int(16), integer)), currencies)))
    policy = fixed((integer, _int(optional=True), _text(16), _text(optional=True),
                    fixed((integer,)*8), fixed((integer,)*5)))
    child = fixed((integer, integer, _text(), integer, integer, integer, _text(8, True), boolean))
    request = fixed((integer, u32, u32, _int(8), _text(8), _text(4), _int(optional=True),
                     _text(32), integer, _int(optional=True), fixed((boolean, boolean))))
    terminal = fixed((integer, _text(16), fixed((integer,)*3), _int(optional=True)))
    fields = dict(schema_version=u32, event_id=integer, report_id=_int(optional=True),
        at=integer, microstep=u32, phase=_text(32), actor=_text(8),
        clocks=fixed((integer,)*3), dispatch_clocks=fixed((integer,)*3),
        committed_operation_id=_int(optional=True),
        balances=_list(fixed((u32, _int(16), counts)), currencies),
        known_balances=_list(fixed((u32, _int(16), fixed((_int(128),)*7))), currencies),
        positions=_list(fixed((u32, u32, integer)), positions),
        known_positions=_list(fixed((u32, u32, _int(128))), positions),
        orders=_list(order, orders), policies=_list(policy, 1), children=_list(child, orders),
        order_requests=_list(request, orders), order_terminals=_list(terminal, orders))
    return Layout("object", class_name="OrderReportFrontierCore", fields=tuple(sorted(fields.items())))


@dataclass(frozen=True)
class OutputDeclaration:
    native: Layout
    metadata: Layout
    history: Layout
    counts: CombinedCounts
    masks: tuple
    unresolved: tuple[str, ...]

    @property
    def root(self):
        from ..limited165.wire_capture import error_layout
        return object_layout(native=self.native, metadata=self.metadata, observation_history=self.history,
            exception=replace(error_layout(), nullable=True),
            capture_errors=_list(object_layout(path=_text(512), message=_text(2048)), 1))

    def report(self):
        declared = inventory()
        validate_roster(self.native, declared)
        validate_roster(self.history, declared)
        return dict(schema="quantbt.packet_a.output_declaration.v1",
            status="HOLD_COMPLETION_AND_OUTPUT_BOUND", counts=asdict(self.counts),
            conservative_wire=wire_bounds(self.root, header_mode="indent2_v1"),
            unresolved=list(self.unresolved), actual_source_certified=False,
            actual_native_execution_authorized=False,
            complete_output_caps=dict(arrays=256, header=256*1024, native_wire=4*1024**2,
                                      financial_json=256*1024, public_json=2*1024**2))


def declaration(request):
    r = request.financial
    b = r.order_bundle
    action = b.algorithm_bundle.tasks[0].maximum_actions
    # Enforced retention caps are envelopes, not proof that a run will finish.
    reports = b.profile.maximum_orders*b.profile.maximum_reports_per_order
    c = CombinedCounts(action, action, action*len(b.opportunities), reports,
        reports*3, reports*6, 1, 8*action+32, 0, 0, 0, 0, 2, 1, 0,
        r.observation_plan.maximum_snapshots)
    meta = metadata_values(request)
    plan = b.business_response_plan
    meta.update(business_response_schema=None if plan is None else 1,
        business_response_fidelity=None if plan is None else plan.fidelity,
        report_frontier_schema=None if plan is None or not plan.capture_frontiers else 1)
    old = build_combined_layout(c, metadata=domain(meta))
    fields = dict(old.native.fields)
    order = fields["order_execution"]
    of = dict(order.fields)
    response = fixed((_int(),)*6 + (fixed((_int(),)*4), _int(32), _text(32), Layout("bool"), Layout("bool")))
    of.update(business_responses=Layout("null") if plan is None else _list(response, len(plan.responses)),
        report_frontiers=Layout("null") if plan is None else _list(
            frontier_layout(orders=action), plan.maximum_frontiers))
    of["packages"] = Layout("null")
    of["liquidity"] = Layout("null")
    fields["order_execution"] = replace(order, fields=tuple(sorted(of.items())))
    return OutputDeclaration(replace(old.native, fields=tuple(sorted(fields.items()))),
        domain(meta), old.history, c, old.masks,
        ("scheduler/financial-report/posting successful-completion upper",
         "complete dynamic trace/error strings within unchanged header cap",
         "full financial/public JSON explanation and exception custody bound"))
