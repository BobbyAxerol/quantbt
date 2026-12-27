"""A non-executable target must leave enough actions to place the stop."""
from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, opportunity, reports, task, template
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_protection_book_recovery import replay


def _scene(side, locus, cut, minimum):
    def px(value):
        return 100 + side * (value - 100)

    policy = AlgorithmBracket(activation="incremental", oco="fill", source="last", stop_ticks=px(95),
                              take_profits=tuple(ProfitTarget(trigger_ticks=px(p), limit_ticks=px(p), lots=q)
                                                 for p, q in ((110, 1), (120, 4))))
    spec = task(policy, locus=locus, maximum_actions=8,
                place=template(side=side, style="limit", price_ticks=100, demand_count=5))
    seen = tuple(observation(i, at, px(price)) for i, (at, price) in enumerate(
        [(4, 100), (14, 111), (24, 112), (34, 94)], 1) if at <= cut)
    quotes = (opportunity(1, 6, 5, side=side), opportunity(2, 40, 5, side=-side, price=px(94)))
    req = gross((), tuple(q for q in quotes if q.available_at <= cut), horizon=cut).financial
    instrument = replace(req.order_bundle.instruments[0], minimum_lots=minimum, upper_price_ticks=150)
    book = replace(req.order_bundle, instruments=(instrument,),
                   algorithm_bundle=ExecutionAlgorithmBundle(tasks=(spec,), observations=seen))
    return FinancialExecutionRequestV1(financial=replace(req, order_bundle=book))


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("locus", ["native", "client"])
def test_rejected_target_does_not_spend_stop_actions(side, locus):
    out = replay(_scene(side, locus, 28, 2), _scene(side, locus, 70, 2), "account.position_postings")
    rows = reports(out)
    assert sum(row["reason"] == "QUANTITY_MINIMUM" for row in rows) == 1
    assert [(r["side"] * r["fill_delta_lots"], r["fill_price_ticks"]) for r in rows
            if r["fill_delta_lots"]] == [(side * 5, 100), (-side * 5, 100 - side * 6)]
    assert out.nav == 20000 - 30


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_bar1m_stop_below_minimum_reports_unprotected_remainder(feedback):
    from quantbt.contracts.contingent import QuantitySpecV1
    from tests.algorithms_q12110.test_q12110_public import balances, orders
    from tests.contracts.test_oma_minute_resolution import bundle
    from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
    from tests.q12116.test_oma_bar1m_public_close import ASSETS, endpoint
    from tests.q12116.test_oma_bar1m_suffix_protection import cor12_market, cor12_request

    data = cor12_market("OHLC", low="91", volume="20")
    rows = [source.to_dict() for source in data.execution_minutes.rows]
    rows[0]["payload"].update(open="95", high="110", low="91", close="99")
    rows[1]["payload"].update(open="90", high="90", low="90", close="90", volume="1")
    data = replace(data, execution_minutes=bundle("residual", (rows,), assets=ASSETS))
    fin = cor12_request().financial
    book = fin.order_bundle
    parent, = book.algorithm_bundle.tasks
    target, = parent.policy.take_profits
    take = replace(target, quantity=QuantitySpecV1("share", 7, 10))
    policy = replace(parent.policy, take_profits=(take,))
    tasks = (replace(parent, policy=policy, maximum_actions=8),)
    instrument = replace(book.instruments[0], upper_price_ticks=110, minimum_quote_notional_count=600)
    book = replace(book, instruments=(instrument,), algorithm_bundle=replace(book.algorithm_bundle, tasks=tasks))
    req = FinancialExecutionRequestV1(financial=replace(fin, order_bundle=book))
    out = endpoint().simulate(financial_request=req, market_inputs=data, strategy=TimedActor(),
                              feedback_policy=feedback)
    state, = out.summary(include_completion=True)["algorithms"]["tasks"]
    assert sum(balances(out)[0, 1][:3]) == 3
    assert state["counts"]["known_open_protection_lots"] == 3
    assert state["counts"]["known_exit_committed_lots"] == 0
    exits = [row for row in orders(out) if row["side"] == -1]
    assert exits and all(not row["working"] for row in exits)
    assert state["actor_known_status"] == "Incomplete"
    assert state["reason"] == "MINIMUM_CHILD_REMAINDER"
    assert sum(r["reason"] == "NOTIONAL_MINIMUM" for r in reports(out)) == 1
