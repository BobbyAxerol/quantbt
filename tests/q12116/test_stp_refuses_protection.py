"""Synthetic self-trade prevention and protective exits are refused together.

The STP bundle admits ordinary lot orders only, so every reduce-only exit of a
bracket or a trailing mandate would be rejected after its entry had filled.
The combination must fail before anything trades.
"""

from dataclasses import replace

import pytest

from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import SyntheticDepthStpBundleV1, SyntheticStpAccountV1
from quantbt.core.order_algorithms import ActualFillBracket, FillProfitTarget
from tests.algorithms_q12110.test_q12110_public import task, template
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.protected_tape import ENTRY_AT, money, run, tape, view

MODES = pytest.mark.parametrize("mode", ["cancel_taker", "cancel_maker", "cancel_both"])
SIDES = pytest.mark.parametrize("side", [1, -1])


def with_stp(request, mode, *, account=0):
    book = request.financial.order_bundle
    old = book.liquidity_bundle
    stp = SyntheticDepthStpBundleV1(profile=old.profile, events=old.events,
                                    stp_accounts=(SyntheticStpAccountV1(account=account, group=1, mode=mode),))
    return FinancialExecutionRequestV1(financial=replace(request.financial, order_bundle=replace(book, liquidity_bundle=stp)))


def with_tasks(request, tasks, commands=()):
    book = request.financial.order_bundle
    algorithms = replace(book.algorithm_bundle, tasks=tasks) if tasks else None
    return FinancialExecutionRequestV1(financial=replace(
        request.financial, order_bundle=replace(book, algorithm_bundle=algorithms, scheduled_commands=commands)))


def bracket(side):
    target = FillProfitTarget(trigger=LevelSpecV1("distance_ticks", 50), limit=LevelSpecV1("distance_ticks", 50),
                              quantity=QuantitySpecV1("share", 1, 1), rounding=RoundingMode.EXACT)
    policy = ActualFillBracket(activation="first_fill", anchor="activation_vwap", oco="fill", source="last",
                               stop=LevelSpecV1("distance_ticks", 5), stop_rounding=RoundingMode.EXACT, take_profits=(target,))
    parent = template(side=side, style="market", price_ticks=None, demand_count=5)
    return task(policy, place=parent, locus="client", maximum_actions=32, deadline_at=90)


@pytest.mark.parametrize("policy", ["trailing", "bracket"])
@MODES
@SIDES
def test_the_combination_is_refused_before_any_fill(side, mode, policy):
    request = tape(side, "client")
    if policy == "bracket":
        request = with_tasks(request, (bracket(side),))
    with pytest.raises(Exception, match="synthetic depth STP cannot combine with bracket or trailing protection"):
        run(with_stp(request, mode))


@pytest.mark.parametrize("locus", ["native", "client"])
@SIDES
def test_the_same_mandate_runs_without_the_bundle(side, locus):
    exit_at = {"native": 12, "client": 14}[locus]
    assert view(run(tape(side, locus))) == money(side, [(ENTRY_AT[locus], 5, False), (exit_at, 5, True)])


@MODES
@SIDES
def test_ordinary_lot_orders_keep_working_with_the_bundle(side, mode):
    commands = (place(500, 4, lots=5, side=side), place(501, 10, lots=5, side=-side))
    request = with_stp(with_tasks(tape(side, "client"), (), commands), mode)
    assert view(run(request)) == money(side, [(6, 5, False), (12, 5, True)])
