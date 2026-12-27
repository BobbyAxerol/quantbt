"""Funding, private receipt and liquidation are three different frontiers."""

from dataclasses import replace
from decimal import Decimal
from random import Random

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionFee
from quantbt.planning.bar1m import prepare_bar1m_close
from .test_bar1m_pooled_composition import cold_result
from .test_oma_bar1m_delayed_maintenance import delayed_inputs, DETECTION_AT, ARRIVAL_AT
from .test_oma_bar1m_intraminute_funding import (
    Actor,
    C3,
    END,
    PAYMENT_AT,
    market,
    request,
    endpoint,
)
from .test_owned_bar_funding import owned
from .test_shared_owned_orders import fills, wallets


def with_fee(fee):
    raw = request()
    f = raw.financial
    b = f.order_bundle
    charge = (
        OrderExecutionFee(
            currency=1, basis="quote_notional", rate="0", minimum_count=fee
        ),
    )
    (binding,) = b.instruments
    terms = replace(binding, maker_fees=charge, taker_fees=charge)
    return replace(
        raw,
        financial=replace(
            f,
            order_bundle=replace(b, instruments=(terms,)),
            opening_balances=((0, 1, (200 + fee, 0, 0, 0, 0, 0, 0)),),
        ),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("seed", range(16))
def test_delayed_protection_has_two_separate_breach_checks_with_late_payment(
    seed, feedback
):
    rng = Random(20261212 + seed)
    depth = rng.randint(1, 9)
    fee = rng.randint(1, 4)
    # Initial equity after entry and maintenance in native cash counts.
    # This separates breach/breach, breach/recovery, healthy/breach, healthy/healthy.
    mark = (
        Decimal(800 + rng.randrange(9) if seed % 2 == 0 else 809 + rng.randrange(9))
        / 10
    )
    impact = rng.randint(10, 15) * (-1 if seed % 4 < 2 else 1)
    equity = 200 + (mark - 100) * 10
    maintenance = mark / 10
    closed = depth if equity < maintenance and equity + impact < maintenance else 0
    published = C3 + rng.randint(25, 80)
    data = delayed_inputs(
        market(
            depth=depth,
            mark=str(mark),
            rate=str(-Decimal(impact) / 1000),
            payment_received=published,
        )
    )
    req = with_fee(fee)
    p = prepare_bar1m_close(req, data, feedback_policy=feedback)
    shared = owned(p)
    actor = Actor()
    out = endpoint().simulate(
        financial_request=req,
        market_inputs=data,
        strategy=actor,
        feedback_policy=feedback,
    )
    assert [row for row in actor.views if C3 <= row[0] < published]
    assert all(
        row[1:] == [0, 200 + fee] for row in actor.views if C3 <= row[0] < published
    )
    split = shared.reconcile(out, expected_plan_identity=shared.identity)
    (bill,) = split.funding
    assert (bill.payment.amount_counts, bill.payment.received_at) == (
        (("a", impact),),
        published,
    )
    assert [
        (f.signed_lots, f.report.fees, f.report.received_at) for f in fills(split)
    ] == [(qty, ((1, fee),), published) for qty in (10, -closed) if qty]
    assert split.received_lots(published - 1)[0, 0, "net", "a"] == 0
    assert split.received_lots(published)[0, 0, "net", "a"] == 10 - closed
    assert wallets(split)[0, 1] == (
        200 + impact - 18 * closed - (fee if closed else 0),
        0,
    )
    cut = (DETECTION_AT + 1, PAYMENT_AT + 1, ARRIVAL_AT + 1, published - 1)[seed // 4]
    cold = cold_result(p, Actor, cut, END)
    replay = shared.reconcile(cold, expected_plan_identity=shared.identity)
    assert split.receipts == replay.receipts and split.funding == replay.funding
    assert wallets(split) == wallets(replay)
