"""Literal order audit getters, not executed orders or a Python account.

Reuse static unit/request helpers. Money counts, resource transfers and native
links below are authored facts; no matching, price PnL or reservation sizing is
performed. The mock delegate does not authenticate a callback or venue tape.
"""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionInstrument,
    OrderExecutionProfile,
)

from .financial_outcome_report_fixture import (
    ACCOUNT_SECTIONS,
    SyntheticCase,
    SyntheticNativeDouble,
    synthetic_request,
    synthetic_rows,
)


CARRY_SECTIONS = (
    "carry.frontier",
    "carry.borrow",
    "carry.entitlements",
    "carry.funding_payments",
    "carry.claims",
    "carry.redemptions",
    "carry.withdrawals",
    "carry.estimates",
    "carry.share_ratios",
    "carry.products",
    "carry.products.managed",
    "carry.products.profiles",
    "carry.products.fixings",
    "carry.products.claims",
    "carry.products.closed",
    "carry.products.halted",
    "carry.products.trade_basis",
    "carry.products.position_changed_at",
    "carry.products.risk",
    "carry.products.risk_factors",
    "carry.products.risk_scenarios",
    "carry.execution",
    "carry.execution_links",
    "package.headers",
    "package.nodes",
    "package.orders",
    "package.events",
    "package.received_reports",
    "package.received_account_reports",
)
ORDER_PROFILE = "order_linear_position_episode_v1"
STATIC_PROFILE = "static_linear_position_episode_v1"
OWNER = (1 << 64) - 1


def _root(row, operation_id, source_event_id, at, kind, **payload):
    return dict(
        row=row,
        root_row=row,
        parent_row=None,
        operation_id=operation_id,
        source_event_id=source_event_id,
        causation_id=None,
        correlation_id=777,
        economic_at=at,
        available_at=at,
        definition_revision=7,
        revision=0,
        reservation_use_id=None,
        kind=kind,
        **payload,
    )


def _cash(row, operation, bucket, before, after):
    return dict(
        row=row,
        **{
            name: operation[name]
            for name in (
                "operation_id",
                "source_event_id",
                "economic_at",
                "available_at",
                "definition_revision",
            )
        },
        account=7,
        currency=0,
        bucket=bucket,
        before_count=before,
        after_count=after,
    )


def order_rows():
    rows = synthetic_rows("A02")
    rows.update({section: [] for section in CARRY_SECTIONS})
    opening, closing = rows["account.operations"]
    opening.update(row=2, root_row=2, lots=2, price="100")
    closing.update(row=5, root_row=5, lots=-2, price="110")
    reserve_open = _root(
        0,
        4001,
        8001,
        10,
        "Reserve",
        reservation_id=81,
        account=7,
        parent_id=7001,
        package_id=0,
    )
    release_open = _root(1, 4002, 8002, 10, "Release", reservation_id=81)
    reserve_close = _root(
        3,
        5001,
        9001,
        20,
        "Reserve",
        reservation_id=82,
        account=7,
        parent_id=7002,
        package_id=0,
    )
    release_close = _root(4, 5002, 9002, 20, "Release", reservation_id=82)
    rows["account.operations"] = [
        reserve_open,
        release_open,
        opening,
        reserve_close,
        release_close,
        closing,
    ]
    rows["account.fees"][0].update(operation_row=2, count=3)
    rows["account.fees"][1].update(operation_row=5, count=5)
    rows["account.resources"] = [
        dict(
            operation_row=0,
            ordinal=0,
            role="reserve_remaining",
            currency=0,
            count=10,
        ),
        dict(
            operation_row=3,
            ordinal=0,
            role="reserve_remaining",
            currency=0,
            count=10,
        ),
    ]
    rows["account.position_postings"][0].update(after_lots=2)
    rows["account.position_postings"][1].update(before_lots=2)
    rows["account.cash_postings"] = [
        _cash(0, reserve_open, "Available", 100000, 99990),
        _cash(1, reserve_open, "Reserved", 0, 10),
        _cash(2, release_open, "Reserved", 10, 0),
        _cash(3, release_open, "Available", 99990, 100000),
        _cash(4, opening, "Available", 100000, 99997),
        _cash(5, reserve_close, "Available", 99997, 99987),
        _cash(6, reserve_close, "Reserved", 0, 10),
        _cash(7, release_close, "Reserved", 10, 0),
        _cash(8, release_close, "Available", 99987, 99997),
        _cash(9, closing, "Available", 99997, 101992),
    ]
    rows["carry.products"] = [
        dict(risk_present=False, risk_event_id=None, risk_event_at=None)
    ]
    rows["carry.execution"] = [dict(configured=True, owner=OWNER, generation=9)]
    # source_id is the original financial ROOT ID, not source_event_id (901/902).
    rows["carry.execution_links"] = [
        dict(order_id=7001, report_id=300, operation_id=None, source_id=None),
        dict(order_id=7001, report_id=301, operation_id=101, source_id=101),
        dict(order_id=7002, report_id=302, operation_id=102, source_id=102),
    ]
    return rows


def pending_reservation(rows):
    """Append an authored outstanding obligation, not a computed cash state."""
    reserve = _root(
        6,
        9003,
        10003,
        30,
        "Reserve",
        reservation_id=83,
        account=7,
        parent_id=7003,
        package_id=0,
    )
    rows["account.operations"].append(reserve)
    rows["account.resources"].append(
        dict(operation_row=6, ordinal=0, role="reserve_remaining", currency=0, count=9)
    )
    rows["account.cash_postings"].extend(
        (
            _cash(10, reserve, "Available", 101992, 101983),
            _cash(11, reserve, "Reserved", 0, 9),
        )
    )
    rows["account.terminal_balances"][0].update(available=101983, reserved=9)
    rows["account.terminal_reservations"] = [
        dict(
            row=0,
            reservation_key=83,
            reservation_id=83,
            account=7,
            parent_id=7003,
            package_id=0,
            remaining_count=1,
        )
    ]
    rows["account.terminal_reservation_resources"] = [
        dict(
            row=0,
            reservation_key=83,
            reservation_id=83,
            ordinal=0,
            currency=0,
            count=9,
        )
    ]


class OrderNativeDouble(SyntheticNativeDouble):
    """Retained getters and nonfinancial summary attributes only."""

    def __init__(self, header, rows, events):
        super().__init__(header, rows, events)
        self.order_execution = SimpleNamespace(
            schema_version=1,
            profile_revision=7,
            order_count=2,
            command_count=2,
            report_count=3,
            original_fill_count=2,
            correction_count=0,
            rejected_count=0,
            reports_available=True,
            liquidity=None,
            algorithms=None,
            packages=None,
        )

    def financial_audit_page_v1(self, section, start, limit, maximum_cells):
        page = super().financial_audit_page_v1(section, start, limit, maximum_cells)
        if section not in ACCOUNT_SECTIONS:
            page.pop("root_operations")
            page["source_rows"] = self.rows["carry.frontier"][0]["retained_source_rows"]
        return page


def make_order_case(
    *,
    input_mode="orders",
    page_rows=64,
    change_rows=None,
    generation=2,
):
    request = synthetic_request(synthetic_rows("NO_TRADES"))
    bundle = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=7,
            maximum_orders=4,
            maximum_reports_per_order=4,
            maximum_commands_per_callback=4,
            submit_latency_ns=0,
            cancel_latency_ns=0,
            amend_latency_ns=0,
            feedback_latency_ns=0,
        ),
        instruments=(
            OrderExecutionInstrument(
                symbol=0,
                definition_revision=7,
                kind="position",
                instrument=0,
                price_quantum="1",
                quantity_quantum="1",
                minimum_lots=1,
                maximum_lots=10,
                minimum_quote_notional_count=0,
            ),
        ),
        decision_times=(10, 20),
    )
    request = replace(request, order_bundle=bundle)
    rows = order_rows()
    if change_rows is not None:
        change_rows(rows)
    last = rows["account.operations"][-1]
    rows["carry.frontier"] = [
        dict(
            account_owner=OWNER,
            account_generation=generation,
            last_committed_operation=last["operation_id"],
            last_available_at=last["available_at"],
            observed_at=100,
            frontier=last["available_at"],
            pending_events=0,
            dispatched_events=2,
            retained_source_rows=len(rows["carry.execution_links"]),
            clock_frontier_at=last["available_at"],
            clock_frontier_microstep=0,
            exchange_frontier_at=last["available_at"],
            exchange_frontier_microstep=0,
            native_frontier_at=last["available_at"],
            native_frontier_microstep=0,
            client_frontier_at=last["available_at"],
            client_frontier_microstep=0,
            dispatch_economic_at=last["economic_at"],
            dispatch_available_at=last["available_at"],
            dispatch_received_at_metadata=last["available_at"],
        )
    ]
    header = dict(
        schema="quantbt.financial-audit.v1",
        schema_version=1,
        capture_status="COMPLETE",
        financial_status="COMPLETE",
        scope="retained_committed_facts_only_not_action_completion",
        declared_opening_at=0,
        requested_as_of=100,
        profile_revision=7,
        page_limits=dict(page_rows=page_rows, maximum_page_cells=4096),
        groups=dict(
            account=dict(status="COMPLETE", reason=None),
            carry_package=dict(status="COMPLETE", reason=None),
        ),
        sections={section: len(values) for section, values in rows.items()},
        account_owner=OWNER,
        account_generation=generation,
        last_committed_operation=last["operation_id"],
        last_available_at=last["available_at"],
        original_nonzero_fill_count=2,
        carry_account_owner=OWNER,
        carry_account_generation=generation,
    )
    events = []
    before = prepare_financial_binding(request)
    events.append("before")

    def mocked_delegate(actual_request):
        assert actual_request is request
        events.append("mocked_delegate")
        return OrderNativeDouble(header, rows, events)

    delegate = Mock(side_effect=mocked_delegate)
    native = delegate(request)
    # These values follow financial_order_adapter, not inferred fill/task facts.
    extra = dict(
        engine_id="native_currency_order_events_v1",
        matching_certified=False,
        matching_status="MODELED_ORDER_PROFILE_V1_CANDIDATE",
        order_schema=1,
        order_profile_revision=7,
        order_report_mode="incremental",
        order_input_mode=input_mode,
        callback_invocations=2 if input_mode == "strategy" else 0,
        callback_ownership=(
            "PYTHON_USER_LOGIC_RECEIVED_FACTS_ONLY"
            if input_mode == "strategy"
            else "NO_USER_CALLBACK"
        ),
        risk_execution_status="NATIVE_FUNDS_ONLY_NO_MARGIN_PROXY",
        risk_observation_source=None,
        economic_fidelity="DECLARED_SYNTHETIC_OPPORTUNITIES_NOT_VENUE_CALIBRATION",
        recorded_report_schema=None,
        recorded_report_inputs=0,
        business_response_schema=None,
        report_frontier_schema=None,
        liquidity_schema=None,
        algorithm_schema=None,
        algorithm_authority="NOT_CONFIGURED",
        package_schema=None,
        package_authority="NOT_CONFIGURED",
    )
    result = adapt_native_financial_result(
        request,
        native,
        execution_binding=before,
        extra_metadata=extra,
    )
    return SyntheticCase(request, result, native, delegate, events)
