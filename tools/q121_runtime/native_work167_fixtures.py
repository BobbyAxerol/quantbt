"""Eight pure typed inputs and independent, count-denominated control goldens.

USD is currency 0 and BASE is currency 1, both with quantum 0.01. cash_total
and base_total are owned available + reserved + locked counts, not just available
balances. In particular, CALLBACK_ERROR does not assert an empty reservation or
closed order. No callback wake count or native result supplies these goldens.
"""
from __future__ import annotations

from dataclasses import replace

from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.package_execution import (
    PackageExecutionBundle, PackagePlan, PackageTrade,
)

__all__ = ["CASES", "build_request", "expected", "place_command"]

CASES = (
    "FACTS_SCORE", "FACTS_COMPACT", "FACTS_AUDIT", "STATIC", "CALLBACK",
    "CALLBACK_ERROR", "PACKAGE", "RAW_REJECT",
)


def _check_case(case: str) -> None:
    if type(case) is not str or case not in CASES:
        raise ValueError("an exact registered native-work case is required")


def place_command(cancel: bool = False) -> OrderExecutionCommand:
    """The one buy intent, or an unsubmitted cancel of that same order."""
    if type(cancel) is not bool:
        raise TypeError("cancel must be bool")
    if cancel:
        return OrderExecutionCommand(command_id=101, order_id=100, action="cancel")
    return OrderExecutionCommand(
        command_id=100, order_id=100, task_id=100, revision_id=1,
        action="place", account=0, symbol=0, side=1, style="limit",
        price_ticks=100, tif="gtc", demand_unit="lots", demand_count=100,
        reduce_only=False, post_only=False,
    )


def _facts() -> tuple[FinancialOperation, ...]:
    buy = FinancialOperation(
        operation_id=1, source_event_id=1, kind="spot_fill",
        payload=(0, 1, 0, 100), economic_at=1, available_at=1,
        price="100", fees=((0, 1, 1),),
    )
    sell = FinancialOperation(
        operation_id=2, source_event_id=2, kind="spot_fill",
        payload=(0, 1, 0, -40), economic_at=2, available_at=2,
        price="110", fees=((0, 1, 2),),
    )
    correction = FinancialOperation(
        operation_id=3, source_event_id=1, kind="correction", payload=(1,),
        economic_at=3, available_at=3, revision=1,
        replacement=replace(buy, price="90", revision=1, available_at=3),
    )
    # The replay runner applies singleton batches, so this is an exact retry.
    return buy, buy, sell, correction


def _orders(case: str) -> OrderExecutionBundle:
    fee = OrderExecutionFee(
        currency=0, basis="quote_notional", rate="0.001", minimum_count=0,
    )
    instrument = OrderExecutionInstrument(
        symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
        price_quantum="1", quantity_quantum="0.01", minimum_lots=1,
        maximum_lots=1000, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=125, taker_fees=(fee,),
    )
    opportunities = () if case == "RAW_REJECT" else tuple(
        OrderExecutionOpportunity(
            event_id=201 + i, source_id=16702, source_sequence=i + 1,
            economic_at=at, available_at=at, received_at=at,
            liquidity_id=201 + i, symbol=0, side=1, price_ticks=100,
            lots=lots, role="taker", maximum_age_ns=0,
        )
        for i, (at, lots) in enumerate(((2, 40), (4, 60)))
    )
    scheduled = ()
    if case == "STATIC":
        scheduled = (OrderExecutionScheduledCommand(
            command=place_command(), event_id=100, source_id=16701,
            source_sequence=0, economic_at=0, available_at=0, received_at=0,
        ),)
    package = None
    if case == "PACKAGE":
        package = PackageExecutionBundle(plans=(PackagePlan(
            package_id=1, profile_revision=1, account=0, starts_at=0,
            deadline_at=9, policy="sequential", maximum_steps=16,
            maximum_attempts=1,
            nodes=(PackageTrade(node_id=1, command=place_command()),),
        ),))
    return OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=8, maximum_reports_per_order=16,
            maximum_commands_per_callback=8, submit_latency_ns=0,
            cancel_latency_ns=1, amend_latency_ns=0, feedback_latency_ns=1,
        ),
        instruments=(instrument,), scheduled_commands=scheduled,
        opportunities=opportunities, package_bundle=package,
        decision_times=(0,) if case in ("CALLBACK", "CALLBACK_ERROR", "RAW_REJECT") else (),
        started_at=0, maximum_events=128,
    )


def build_request(case: str) -> FinancialReplayRequest:
    """Construct inputs only; callback actions belong to the admitted caller."""
    _check_case(case)
    facts = case.startswith("FACTS_")
    return FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.01")),
        operations=_facts() if facts else (), as_of=10, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
            FinancialPrice(100.0, 0, 0, maximum_age_ns=100)),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),
                          (0, 1, (0, 0, 0, 0, 0, 0, 0))),
        admission="recorded_fact" if facts else "model_proposal",
        retention=case.removeprefix("FACTS_").lower() if facts else "audit",
        maximum_operations=128, order_bundle=None if facts else _orders(case),
    )


def expected(case: str) -> dict:
    """Return a fresh JSON dictionary, never a native-derived financial oracle.

    fee_count is the net USD fee amount in 0.01 counts, not a fee-row count.
    The six disjoint origins sum to commands for order contracts. Typed callback
    submissions are a subset of callback_submissions, not a seventh origin.
    """
    _check_case(case)
    origins = {
        "static_external_submissions": 0,
        "callback_submissions": 0,
        "algorithm_submissions": 0,
        "package_submissions": 0,
        "bar_controller_submissions": 0,
        "atomic_package_submissions": 0,
        "typed_callback_submissions": 0,
    }
    facts = case.startswith("FACTS_")
    cash, base, nav, fills, fees = 89990, 100, 999.9, 2, 10
    status, commands = "COMPLETE", 1
    if facts:
        cash, base, nav, fees, commands = 95398, 60, 1013.98, 2, None
    elif case == "RAW_REJECT":
        cash, base, nav, fills, fees = 100000, 0, None, 0, 0
        status, commands = "INCOMPLETE", 2
        origins["callback_submissions"] = 2
    elif case in ("CALLBACK", "CALLBACK_ERROR"):
        origins["callback_submissions"] = 1
        origins["typed_callback_submissions"] = 1
        if case == "CALLBACK_ERROR":
            cash, base, nav, fills, fees = 95996, 40, None, 1, 4
            status = "INCOMPLETE"
    elif case == "STATIC":
        origins["static_external_submissions"] = 1
    else:
        origins["package_submissions"] = 1
    return {
        "cash_total": cash, "base_total": base, "nav": nav, "status": status,
        "fills": fills, "fee_count": fees,
        "command_status": "NOT_APPLICABLE" if facts else "MEASURED",
        "commands": commands, "origins": origins,
    }
