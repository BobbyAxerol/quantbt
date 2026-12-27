"""Two working protective stops must reserve their own worst close debit."""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import (
    AlgorithmBracket,
    ExecutionAlgorithmBundle,
    ProfitTarget,
)
from tests.algorithms_q12110.test_q12110_public import (
    observation,
    opportunity,
    task,
    template,
)
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import fills, plan, wallets

THREE_OWNERS = ((1000, "a"), (1100, "b"), (1200, "c"))


def bracket_request(
    policy: str,
    fix: int,
    *,
    c_price: int = 120,
    c_deadline: int = 90,
    extra_quotes=(),
):
    specs = [
        (0, 100, 77, 4, 2, 110, 90, 1000, 120, 90),
        (1, 200, 78, 4, 9, 115, 85, 1100, 120, 90),
        (2, 300, 79, 2, 11, 125, 80, 1200, c_price, c_deadline),
    ]
    tasks = []
    for i, oid, tid, qty, sub_at, tp, sl, cbase, px, dl in specs:
        parent = template(
            order_id=oid, task_id=tid, command_id=oid, demand_count=qty, price_ticks=px
        )
        pol = AlgorithmBracket(
            activation="incremental",
            oco=policy,
            source="last",
            stop_ticks=sl,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=qty),),
        )
        tasks.append(
            task(
                pol,
                place=parent,
                policy_id=i + 1,
                submit_at=sub_at,
                deadline_at=dl,
                command_id_base=cbase,
            )
        )
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks),
        observations=(
            observation(1, 14, 110),
            observation(2, 18, 115),
            observation(3, 24, 80),
        ),
    )
    quotes = (
        opportunity(1, 6, 3, price=92),
        opportunity(2, 8, 1, price=108),
        opportunity(3, 10, 4, price=96),
        opportunity(4, 12, 2, price=116),
        opportunity(5, 16, 4, side=-1, price=110),
        opportunity(6, 20, 2, side=-1, price=115),
        opportunity(7, 26, 6, side=-1, price=80),
        *extra_quotes,
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)
        ),
    )
    base = gross((), quotes, horizon=100).financial
    b = base.order_bundle
    (binding,) = b.instruments
    binding = replace(
        binding, upper_price_ticks=130, maker_fees=(fee(1, 1),), taker_fees=(fee(1, 1),)
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            base,
            order_bundle=replace(b, instruments=(binding,), algorithm_bundle=alg),
            carry_bundle=CarryBundle(events),
        )
    )


def required(price, lots):
    # Both the no-fill and full-fill paths are live. Cash rounds half-even
    # before fees. Maximize settlement loss over ordered partitions.
    # Independently reserve one minimum fee per live lot. The partition
    # maximizing settlement need not be the one maximizing fees.
    def splits(count, basis):
        if not count:
            return 0
        return max(
            round((basis - 1) * k) + splits(count - k, basis)
            for k in range(1, count + 1)
        )

    return lots + max(
        splits(lots, Fraction(616, 6)), splits(lots, Fraction(616 + 2 * price, 8))
    )


@pytest.mark.parametrize("price", [100, 105, 106, 107, 108, 120])
@pytest.mark.parametrize("reverse", [False, True])
def test_protection_reserves_against_pending_addition(price, reverse):
    req = bracket_request("trigger", 17, c_price=price)
    out = plan(req, THREE_OWNERS[::-1] if reverse else THREE_OWNERS).simulate()
    assert [
        (r.order_id, r.report.kind, r.report.economic_at)
        for r in out.receipts
        if r.order_id in (103, 203) and r.report.economic_at < 90
    ] == [(103, "Accepted", 31), (203, "Accepted", 35)]
    assert [r.signed_lots for r in fills(out)] == [3, 1, 2]
    assert [
        (r["economic_at"], r["after_count"] - r["before_count"])
        for r in rows(out, "account.cash_postings")
        if r["bucket"] == "Reserved" and 31 <= r["economic_at"] <= 35
    ] == [(31, required(price, 4)), (35, required(price, 2))]
    assert wallets(out) == {(0, 1): (19991, 0)}
    assert out.physical.nav == 19975


@pytest.mark.parametrize("at", [32, 36, 42])
def test_stop_cancellation_releases_only_after_quote(at):
    req = bracket_request(
        "trigger",
        17,
        c_price=120,
        extra_quotes=(opportunity(8, at, 6, side=-1, price=80),),
    )
    out = plan(req, THREE_OWNERS).simulate()
    assert [
        (r.order_id, r.report.economic_at)
        for r in out.receipts
        if r.order_id in (103, 203) and r.report.kind == "Accepted"
    ] == [(103, 31), (203, 35)]
    expected = [103] if at < 35 else [103, 203]
    assert [
        r.order_id
        for r in out.receipts
        if r.reason == "STP_CANCEL_TAKER" and r.report.economic_at == at
    ] == expected
    assert wallets(out) == {(0, 1): (19991, 0)}
    # Once 203 is accepted there is no retry at 40 or 45 due to a
    # hypothetical rejection at 35. Only a real cancellation can rearm it.
    next_accept = [
        (r.order_id, r.report.economic_at)
        for r in out.receipts
        if r.order_id in (204, 205) and r.report.kind == "Accepted"
    ]
    assert next_accept == ([] if at == 32 else [(204, at + 5)])
