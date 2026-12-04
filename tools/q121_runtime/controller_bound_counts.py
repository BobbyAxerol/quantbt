"""Finite fan-out induction for authenticated, exclusive fixed-controller runs."""
from dataclasses import asdict, dataclass

from .controller_output_inventory import ROOT, authenticate_request, verify_build_sources
from .limited165.wire_schema import need

ENGINE = "rust/crates/quantbt-engine/src/account/"
SOURCES = {
    "controller": ENGINE + "carry/orders/ta_bar_controller/execution.rs",
    "controller_config": ENGINE + "carry/orders/ta_bar_controller/mod.rs",
    "staging": ENGINE + "carry/orders/scheduling.rs",
    "admission": ENGINE + "carry/orders/admission.rs",
    "matching": ENGINE + "carry/orders/matching.rs",
    "fills": ENGINE + "carry/orders/fills.rs",
    "reports": ENGINE + "carry/orders/reports.rs",
    "account_feedback": ENGINE + "carry/orders/account_feedback.rs",
    "dispatch": ENGINE + "carry/orders/dispatch.rs",
    "conversion": ENGINE + "carry/transfers.rs",
    "journal": ENGINE + "native_currency/operations.rs",
    "clock_lowering": "rust/native_event/src/order_request/mod.rs",
}
MONEY = frozenset(("redeem_request", "redeem_accept", "redeem_payment"))
BAR = frozenset(("ta_bar_configure_v1", "ta_bar_open_v1", "ta_bar_range_v1"))


@dataclass(frozen=True, slots=True)
class Bounds:
    input_nodes: int
    children: int
    fills: int
    reports: int
    generated_nodes: int
    dispatches: int
    operations: int
    postings: int
    account_reports: int
    account_operation_ids: int
    carry_trace: int
    controller_audit: int


def derive(case_id, envelope, *, root=ROOT):
    pins = verify_build_sources(root)
    identity = authenticate_request(case_id, envelope)
    r, b = envelope.financial, envelope.financial.order_bundle
    events = r.carry_bundle.events
    need(all(row.kind in MONEY | BAR for row in events), "fixed source action roster")
    need(not r.operations and not b.scheduled_commands and not b.opportunities
         and not b.decision_times and not b.recorded_reports and not b.definition_events
         and not b.fee_profiles and all(getattr(b, name) is None for name in (
             "liquidity_bundle", "algorithm_bundle", "package_bundle", "business_response_plan")),
         "no external command, callback, algorithm, package or liquidity fanout")
    opens = sum(row.kind == "ta_bar_open_v1" for row in events)
    ranges = sum(row.kind == "ta_bar_range_v1" for row in events)
    money = sum(row.kind in MONEY for row in events)
    need(money <= 3 and sum(row.kind == "ta_bar_configure_v1" for row in events) == 1,
         "one fixed conversion and controller lifetime")
    # Mutable close_attempted/entry_attempted prohibit re-entry loops. A range
    # can stage only one stop/take child; residual waits for the next open.
    children = 2 * opens + ranges
    reports = 2 * children  # acceptance/rejection plus one IOC fill/terminal
    # Per child: arrival+opportunity, <=2 match nodes, <=2 report receipts.
    # Conversion commits add at most one account-feedback leaf apiece.
    generated = 4 * children + reports + money
    inputs = len(events) + 2  # ConfigureOrders + ConfigureRiskObservations
    operations = money + 3 * children  # Reserve; Release+PositionFill, IOC terminal
    # Reserve/Release each touch <=2*Ccy buckets; a position fill changes
    # realized-PnL/fee cash at most twice. Each conversion touches two buckets.
    postings = 2 * money + (4 * len(r.currencies) + 2) * children
    bounds = Bounds(inputs, children, children, reports, generated, inputs + generated,
        operations, postings, money, money, len(events), 5 * opens + 2 * ranges)
    cap = min(r.carry_bundle.maximum_events, b.maximum_events)
    density = min(r.carry_bundle.max_events_per_timestamp, b.max_events_per_timestamp)
    microstep = min(r.carry_bundle.max_microstep, b.max_microstep)
    need(bounds.dispatches <= cap and bounds.dispatches <= density
         and bounds.dispatches <= microstep and children <= b.profile.maximum_orders
         and reports + money <= b.profile.maximum_orders * b.profile.maximum_reports_per_order
         and b.profile.maximum_reports_per_order >= 2 and operations <= r.maximum_operations,
         "derived work fits every fixed execution capacity")
    need(all(path in pins for path in SOURCES.values()), "complete fanout source binding")
    return bounds, dict(request_sha256=identity, status="SOURCE_DERIVED_FINITE_WORK_UPPERS",
        counts=asdict(bounds), source_pins={p: pins[p] for p in SOURCES.values()},
        input_capacity_is_not_used_as_output_count=True, execution_completed=False,
        financial_outcome_predicted=False, scope="NORMAL_AND_COMMITTED_PREFIX_CARDINALITIES",
        induction=[
            "At most two children per open, one per range; attempt flags never reset within a bar.",
            "Each exclusive IOC terminates on first eligible match or no-liquidity/rejection; later match is inert.",
            "No callback/algorithm/package/business/observed-book fanout; reports/account feedback are leaves.",
            "Every child emits <=2 reports and <=3 account operations; no post-IOC reservation renewal.",
            "Each conversion source emits <=1 operation/account feedback; controller marks emit no operation.",
            "One finite dispatcher node per admitted/generated action; prefixes cannot exceed whole-run upper.",
        ])
