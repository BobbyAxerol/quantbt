"""An observation can activate protection but cannot supply matching depth."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, task, template
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross


@pytest.mark.parametrize("price", [92, 108])
@pytest.mark.parametrize("depth", ["none", "exit_only", "entry_only", "both"])
def test_third_owner_needs_separate_entry_and_exit_liquidity(price, depth):
    financial = gross((), (), opening_lots=10, horizon=40).financial
    book = financial.order_bundle
    first, = book.instruments
    marks = financial.marks * 2

    def risk_pair(risk):
        return replace(risk, frame=replace(risk.frame, marks=marks))

    bracket = AlgorithmBracket(
        activation="incremental", oco="fill", source="last", stop_ticks=92,
        take_profits=(ProfitTarget(trigger_ticks=108, limit_ticks=108, lots=2),),
    )
    parent = template(order_id=200, task_id=201, command_id=200, demand_count=2, symbol=1)
    algorithm = ExecutionAlgorithmBundle(
        tasks=(task(bracket, place=parent, command_id_base=1200),),
        observations=(replace(observation(1, 26, price), symbol=1),),
    )
    quotes = []
    if depth in ("entry_only", "both"):
        quotes.append(replace(_quote(71, 5, 1, 2, 100), symbol=1))
    quotes.append(_quote(2, 11, -1, 1, 100))
    if depth in ("exit_only", "both"):
        quotes.append(replace(_quote(72, 29, -1, 2, price), symbol=1))
    orders = replace(
        book,
        instruments=(first, replace(first, symbol=1, instrument=1)),
        initial_risk=risk_pair(book.initial_risk),
        profile=replace(book.profile, submit_latency_ns=0, feedback_latency_ns=3),
        scheduled_commands=(_command(70, 9, 0, -1, 1, 100, reduce_only=True),),
        opportunities=tuple(quotes),
        algorithm_bundle=algorithm,
    )
    request = replace(
        financial, order_bundle=orders, marks=marks, instruments=financial.instruments * 2,
        opening_positions=((0, 0, 10, 100.0, 0), (0, 1, 6, 100.0, 0)),
        risk_request=risk_pair(financial.risk_request),
    )
    out = SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=request),
        command_owners=((70, "a"), (1200, "c")),
        opening_splits=((0, 0, "a", 6), (0, 0, "b", 4)),
        opening_owners=((0, 1, "c"),),
        reduction_policy="received_release_v2",
    ).simulate()
    expected = [(2, 100, 8)] if depth in ("entry_only", "both") else []
    if depth == "both":
        expected.append((-2, price, 32))
    assert [(r.signed_lots, r.report.fill_price_ticks, r.report.received_at)
            for r in out.receipts if r.owner == "c" and r.signed_lots] == expected
    for t in (7, 8, 13, 14, 26, 31, 32, 40):
        positions = out.received_lots(t)
        assert positions[0, 0, "net", "a"] == (6 if t < 14 else 5)
        assert positions[0, 0, "net", "b"] == 4
        assert positions[0, 1, "net", "c"] == 6 + sum(q for q, _, at in expected if at <= t)
