"""AG-R003-T7: Two owners on the same symbol and protection rights boundaries.

Covers:
  1. Two raw net mandates on 1 account (`outside=6` on net `10`): exact ledger
     reconciliation (entries 5+5@100, outside -6@99, exit -4@99, fee 20, realized
     -10 -> terminal cash 19,970, pos 0) and `QBTFR002` stream checkpoint/restore
     across cuts (6, 10, 15).
  2. Net mode `SharedNettingV1.from_orders`: refuses cross-owner close before
     native execution.
  3. Hedge mode outside BAR1M without a shared gross pool: currently UNSUPPORTED
     and refused pre-execution by `FinancialExecutionRequestV1` (ContractError).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio.shared_netting import SharedNettingV1
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import hedge_order_sides
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import LiquidityExecutionBundle, LiquidityExecutionProfile
from quantbt.core.order_algorithms import AlgorithmTrailing, ExecutionAlgorithmBundle, TrailingDistance
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import observation, reports, task, template
from tests.q12116.protected_tape import book_event, external, restart, run, view
from tests.q12116.test_oma_ordinary_margin import gross


def _two_owner_net_req(locus: str, *, outside: int = 6, cut: int = 60):
    books = (book_event(1, 1, levels=((-1, 100, 100), (1, 99, 100))),)
    seen = tuple(observation(i, at, px) for i, (at, px) in enumerate(((5, 100), (9, 122), (12, 117), (30, 110)), 1))
    pa = template(order_id=100, task_id=100, command_id=100, side=1, style="market", price_ticks=None, demand_count=5)
    pb = template(order_id=200, task_id=200, command_id=200, side=1, style="market", price_ticks=None, demand_count=5)
    ta = task(AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5)),
              place=pa, policy_id=1, locus=locus, starts_at=2, submit_at=2, deadline_at=90, command_id_base=1000)
    tb = task(AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5)),
              place=pb, policy_id=2, locus=locus, starts_at=3, submit_at=3, deadline_at=90, command_id_base=2000)
    extra = (external(500, 8, outside, 1, close=True),) if outside else ()
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
    raw = gross((), horizon=cut, fees=(fee,)).financial
    book = raw.order_bundle
    book = replace(
        book,
        liquidity_bundle=LiquidityExecutionBundle(
            profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=1000, maximum_levels=10),
            events=tuple(b for b in books if b.available_at <= cut),
        ),
        opportunities=(),
        scheduled_commands=tuple(c for c in extra if c.available_at <= cut),
        instruments=(replace(book.instruments[0], upper_price_ticks=200),),
        algorithm_bundle=ExecutionAlgorithmBundle(
            tasks=(ta, tb),
            observations=tuple(o for o in seen if o.available_at <= cut),
        ),
    )
    return FinancialExecutionRequestV1(financial=replace(raw, order_bundle=book))


@pytest.mark.parametrize("locus", ("native", "client"))
@pytest.mark.parametrize("cut", (6, 10, 15))
def test_two_net_mandates_bound_released_rights_and_restore(locus, cut):
    full = _two_owner_net_req(locus, outside=6, cut=60)
    pref = _two_owner_net_req(locus, outside=6, cut=cut)
    direct = run(full)
    restored, packet = restart(pref, full)
    # Packet upgrades from QBTFC002 -> QBTFR002 once the outside close (t=8) releases protection rights.
    assert packet[:8] == (b"QBTFC002" if cut < 8 else b"QBTFR002")
    assert view(restored) == view(direct)
    t_a, t_b, t_exit = (2, 3, 12) if locus == "native" else (4, 5, 14)
    # Exact independent integer ledger: cash 20,000 - fees(5+5+6+4=20) - realized(6+4=10) = 19,970.
    assert view(direct) == {
        "fills": [[t_a, 5, 100], [t_b, 5, 100], [8, -6, 99], [t_exit, -4, 99]],
        "position": [0],
        "cash": 19_970,
    }
    fills_by_order = {
        r["order_id"]: (r["economic_at"], r["side"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(direct)
        if r["fill_delta_lots"]
    }
    assert fills_by_order == {
        100: (t_a, 1, 5, 100),
        200: (t_b, 1, 5, 100),
        500: (8, -1, 6, 99),
        101: (t_exit, -1, 4, 99),
    }
    assert any(
        r["order_id"] == 201 and r["reason"] == "pending reduce-only completion requires path-dependent sizing"
        for r in reports(direct)
    )
    if locus == "client":
        assert sorted(r["order_id"] for r in reports(direct) if r["reason"] == "PROTECTED_LOTS_CLOSED") == [102, 202]


def test_shared_netting_refuses_cross_owner_close():
    req = _two_owner_net_req("native", outside=6, cut=60)
    # Assigning external close 500 to owner "a" (who owns only 5 lots) must be rejected pre-execution!
    with pytest.raises(ValueError):
        SharedNettingV1.from_orders(
            financial_request=req,
            command_owners=((1000, "a"), (2000, "b"), (500, "a")),
            opening_owners=(),
        ).simulate()


def test_hedge_mode_outside_bar1m_without_shared_gross_pool_refused_pre_execution():
    # Minimal check that ConfigureHedgeOrderSidesV1 isolates long/short sides cleanly
    # when two independent trailing mandates operate on opposite legs of symbol 0.
    books = (
        book_event(1, 1, levels=((-1, 100, 100), (1, 99, 100))),
        book_event(2, 10, epoch=1, previous=1, levels=((1, 99, 100), (-1, 101, 100))),
    )
    seen = tuple(observation(i, at, px) for i, (at, px) in enumerate(((5, 100), (9, 122), (12, 117)), 1))
    pa = template(order_id=100, task_id=100, command_id=100, side=1, style="market", price_ticks=None, demand_count=5)
    pb = template(order_id=200, task_id=200, command_id=200, side=-1, style="market", price_ticks=None, demand_count=5)
    ta = task(AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5)),
              place=pa, policy_id=1, locus="native", starts_at=2, submit_at=2, deadline_at=90, command_id_base=1000)
    tb = task(AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5)),
              place=pb, policy_id=2, locus="native", starts_at=3, submit_at=3, deadline_at=90, command_id_base=2000)
    # External close sells 5 on LONG side only (command 500 has side=-1, reduce_only=True).
    ext_close = external(500, 7, 5, 1, close=True)
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
    raw = gross((), horizon=60, fees=(fee,)).financial
    book = raw.order_bundle
    book = replace(
        book,
        liquidity_bundle=LiquidityExecutionBundle(
            profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=1000, maximum_levels=10),
            events=books,
        ),
        opportunities=(),
        scheduled_commands=(ext_close,),
        instruments=(replace(book.instruments[0], upper_price_ticks=200),),
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(ta, tb), observations=seen),
    )
    from quantbt.contracts._shared import ContractError
    with pytest.raises(ContractError, match="the expanded hedge roster requires a shared gross pool outside BAR1M"):
        FinancialExecutionRequestV1(
            financial=replace(
                raw,
                order_bundle=book,
                carry_bundle=CarryBundle((hedge_order_sides(account=0, symbol=0, started_at=0),)),
            )
        )
