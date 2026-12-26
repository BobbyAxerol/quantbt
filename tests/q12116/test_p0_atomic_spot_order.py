"""Spot atomicity rolls a package back as a unit. Each leg must first be funded in order."""

from itertools import permutations

import pytest

from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel, LiquidityExecutionProfile,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee, OrderExecutionInstrument, OrderExecutionProfile,
)
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from tests.packages_q12111.test_public_packages import balances, rows, run

# Side, limit, lots. The sale uses existing inventory.
LEGS = ((1, 20, 400), (-1, 30, 500), (1, 10, 600))
BOOKS = (((16, 300), (18, 200)), ((34, 200), (32, 300)), ((6, 600),))
# Minimum opening quote count without fees and with 1% charged on each fill.
# Buy reservations use a fee rounded up per lot at the limit. The actual cash
# required for a second buy includes the first buy's execution cost instead.
REQUIRED = {
    (0, 1, 2): (8000, 8400),
    (0, 2, 1): (6600 + 6000, 6666 + 6600),
    (1, 0, 2): (0, 0),
    (1, 2, 0): (0, 0),
    (2, 0, 1): (3600 + 8000, 3636 + 8400),
    (2, 1, 0): (6000, 6600),
}


def _trade(rank, symbol):
    side, limit, lots = LEGS[symbol]
    key = 100_000 * (symbol + 1)
    return PackageTrade(node_id=rank, command=OrderExecutionCommand(
        command_id=key, order_id=key, task_id=key, revision_id=1, action="place", account=0, symbol=symbol,
        side=side, style="limit", price_ticks=limit, tif="fok", demand_unit="lots", demand_count=lots,
        reduce_only=False, post_only=False,
    ))


def _request(order, cash, charge, locus):
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0.01", minimum_count=0),) if charge else ()
    instruments = tuple(OrderExecutionInstrument(
        symbol=s, definition_revision=1, kind="spot", base=s + 1, quote=0,
        price_quantum="1", quantity_quantum="0.0001", minimum_lots=1, maximum_lots=10000,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000, maker_fees=fees, taker_fees=fees,
    ) for s in range(3))
    plan = PackagePlan(
        package_id=1, profile_revision=1, account=0, starts_at=10, deadline_at=39, policy="sim_account_atomic",
        locus=locus, recovery_policy="abandon", retry_delay_ns=15, maximum_attempts=2,
        nodes=tuple(_trade(i, s) for i, s in enumerate(order, 1)),
    )
    events = tuple(LiquidityExecutionEvent(
        event_id=1000 + s, source_id=70 + s, source_sequence=1, economic_at=5, available_at=5,
        received_at=5, symbol=s, epoch=1, sequence=1, kind="snapshot",
        levels=tuple(LiquidityExecutionLevel(side=-LEGS[s][0], price_ticks=p, lots=q) for p, q in book),
    ) for s, book in enumerate(BOOKS))
    bundle = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=64, maximum_reports_per_order=64, maximum_commands_per_callback=64,
            submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0,
        ),
        instruments=instruments, scheduled_commands=(), package_bundle=PackageExecutionBundle(plans=(plan,)),
        liquidity_bundle=LiquidityExecutionBundle(events=events, profile=LiquidityExecutionProfile(
            revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=100, maximum_levels=10,
        )),
    )
    return FinancialReplayRequest(
        accounts=(0,), currencies=tuple(FinancialCurrency("0.0001") for _ in range(4)), operations=(),
        as_of=100, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),) * 4,
        opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)), (0, 2, (500, 0, 0, 0, 0, 0, 0))),
        retention="audit", admission="model_proposal", order_bundle=bundle,
    )


@pytest.mark.parametrize("locus", ("native", "client"))
@pytest.mark.parametrize("charge", (False, True), ids=("free", "one_percent"))
@pytest.mark.parametrize("order", tuple(permutations(range(3))))
def test_atomic_spot_funds_legs_in_declared_order(order, charge, locus):
    need = REQUIRED[order][int(charge)]
    for cash in sorted({max(0, need - 1), need, need + 1, 15000}):
        result = run(_request(order, cash, charge, locus))
        matched = int(cash >= need)
        out = result.native.order_execution
        package, = rows(out.packages, "package_values")
        assert (package["actual_matched_units"], package["known_matched_units"]) == (matched, matched)
        assert out.order_count == 3 * matched
        profit = (16400 - 6600 - 3600 - (266 if charge else 0)) * matched
        money = balances(result)
        for currency, value in enumerate((cash + profit, 400 * matched, 500 * (1 - matched), 600 * matched)):
            assert money.get((0, currency), (0,) * 7) == (value, 0, 0, 0, 0, 0, 0), (cash, currency)
