"""Lower a declared closeout sequence to quote-owned native IOC decisions."""

from dataclasses import dataclass, replace

from .carry import CarryBundle
from .financial_transport import FinancialExecutionRequestV1
from .order_execution import OrderExecutionOpportunity
from .order_maintenance import maintenance_check


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueLiquidationStepV1:
    quote: OrderExecutionOpportunity
    at_ns: int
    check_event_id: int
    order_id: int
    task_id: int
    command_id: int
    maximum_lots: int


def bind_venue_liquidation_sequence(
    request: FinancialExecutionRequestV1,
    *,
    source_id: int,
    account: int,
    steps: tuple[VenueLiquidationStepV1, ...],
) -> FinancialExecutionRequestV1:
    """Schedule declared opportunities in policy order, with native breach checks.

    Every step can try its own quote once. Each IOC is gated by the portfolio
    at its decision clock. Earlier fills and fees are therefore reflected in
    the next step, which can be skipped when the account has recovered.
    """
    if type(request) is not FinancialExecutionRequestV1 or type(steps) is not tuple or not steps:
        raise TypeError("venue liquidation requires a typed request and quote steps")
    component = request.financial
    orders = component.order_bundle
    if orders is None or orders.initial_risk is None or orders.profile.submit_latency_ns:
        raise ValueError("venue liquidation requires immediate modeled V2 orders")
    owner = next((p for p in orders.initial_risk.profiles if p.account == account), None)
    if owner is None or owner.method not in ("binance_account_margin", "okx_options_margin", "okx_account_margin"):
        raise ValueError("venue liquidation requires a native venue account policy")

    checks = []
    quotes = []
    previous = orders.started_at - 1
    for sequence, step in enumerate(steps):
        if type(step) is not VenueLiquidationStepV1 or type(step.quote) is not OrderExecutionOpportunity:
            raise TypeError("venue liquidation requires exact typed quotes and steps")
        quote = step.quote
        if (not previous < step.at_ns <= component.as_of or not quote.available_at < step.at_ns
                or step.at_ns < quote.received_at or step.at_ns - quote.available_at > quote.maximum_age_ns
                or quote.role != "taker"):
            raise ValueError("venue liquidation requires ordered steps and a current received taker quote")
        previous = step.at_ns
        checks.append(maintenance_check(event_id=step.check_event_id, source_id=source_id, source_sequence=sequence,
            at=step.at_ns, account=account, symbol=quote.symbol, order_id=step.order_id,
            task_id=step.task_id, command_id=step.command_id, maximum_lots=step.maximum_lots,
            limit_ticks=quote.price_ticks, causes=(quote.event_id,)))
        quotes.append(quote)
    carry = component.carry_bundle or CarryBundle(())
    return FinancialExecutionRequestV1(financial=replace(component,
        carry_bundle=replace(carry, events=(*carry.events, *checks)),
        order_bundle=replace(orders, opportunities=(*orders.opportunities, *quotes))))
