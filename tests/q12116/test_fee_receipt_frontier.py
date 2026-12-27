"""Client fee-token receipts versus physical IOC admission on two spot books."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.orders_q12108.test_public_recorded_reports import endpoint

from .test_fee_inventory_rights import sale
from .test_shared_fee_currency import books
from .test_spot_liability_frontier import view


@pytest.mark.parametrize("tokens", [2, 3, 4])
@pytest.mark.parametrize(
    "latency,charge,refund", [(4, 12, 14), (8, 8, 9), (4, 9, 13), (6, 11, 15)]
)
def test_fee_token_visibility_at_each_decision(tokens, latency, charge, refund):
    raw = books(
        "depth",
        tokens=tokens,
        eth=(-1,),
        btc=(3,),
        lots=(3, 1),
        arrival=9,
        credit="correct",
        charges=((3, 2, 901),),
        delta=((3, -1, 904),),
        zero=True,
    )
    first, _ = raw.order_bundle.scheduled_commands
    fix, bill, correction = raw.carry_bundle.events
    carry = CarryBundle(
        (
            fix,
            replace(bill, received_at=charge),
            replace(correction, received_at=refund),
        )
    )
    times = tuple(range(6, 21))
    orders = replace(
        raw.order_bundle,
        profile=replace(raw.order_bundle.profile, feedback_latency_ns=latency),
        scheduled_commands=(first, sale(11, 9, 1, price=99, tif="ioc")),
        decision_times=times,
    )
    request = view(replace(raw, order_bundle=orders, carry_bundle=carry), 20)
    seen = {}

    class Observer:
        def on_order_event(self, ctx):
            seen[ctx.received_at] = tuple(
                ctx.known_balance_count(0, 3, k) for k in (0, 1)
            )

    out = endpoint(mode="strategy").simulate(
        financial_request=request, strategy=Observer()
    )
    # Physical spendable balance at t9 includes the rebate and both bill entries.
    executions = [(10, 3, 1, (-1,)), (10, 3, 2, (-2,))]
    changes = [(5 + latency, 1), (charge, -2), (refund, 1), (11 + latency, 2)]
    if tokens + 1 - 2 + 1 >= 3:
        executions.insert(1, (11, 99, 1, (3,)))
        changes.append((9 + latency, -3))
    assert fills(out) == [x[:3] for x in executions]
    assert all(r["received_at"] == r["available_at"] + latency for r in reports(out))
    paid = [x[3][0] for x in executions]
    assert out.native.order_execution.report_fee_counts.tolist() == paid
    sold = int(tokens >= 3)
    # The zero original funding rate is corrected to -4% on one lot at 100.
    funding_credit = 100 * 4 // 100
    final = (20009 + sold * 99, 12 + funding_credit - sold, 7, tokens - 1 - sum(paid))
    wallet = balances(out)
    for c, units in enumerate(final):
        assert wallet[0, c] == (units, 0, 0, 0, 0, 0, 0)
    assert out.nav == sum(v * k for v, k in zip(final, (1, 100, 2, 7), strict=True))
    expected = {
        at: tokens + sum(delta for recv, delta in changes if recv <= at) for at in times
    }
    assert {t: sum(seen[t]) for t in times} == expected
