"""Owner allocations follow the exchange visits, even with one seal for several actions."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.alpha_portfolio.owned_orders import HEDGE_KIND, KIND
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from quantbt.planning.bar1m import prepare_bar1m_close

from .test_bar1m_pooled_composition import cold_result
from .test_bar1m_pooled_trading import C2, C5, END, PoolReader, pool_case
from .test_modeled_immediate_match_frontier import _command
from .test_oma_bar1m_funding_episode_custody import (
    four_revision_market,
    with_later_fixing,
)
from .test_oma_bar1m_intraminute_funding import (
    C3,
    C4,
    MINUTE,
    NEXT_PAYMENT,
    PAYMENT,
    Actor,
    endpoint,
    market,
    request,
)
from .test_shared_owned_orders import fills, wallets


def owned(prepared, commands=((1000, "a"),)):
    req = prepared.request
    mandatory = tuple(
        e.payload[4]
        for e in req.financial.carry_bundle.events
        if e.kind in (KIND, HEDGE_KIND)
    )
    return SharedNettingV1.from_orders(
        financial_request=req, command_owners=commands, pooled_maintenance=mandatory
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "after,depth,rate,lots,cost,closed",
    [
        (False, 4, "0.002", 10, -2, 4),
        (False, 0, "0.002", 10, -2, 0),
        (False, 4, "-0.002", 10, 2, 0),
        (True, 4, "0.002", 0, 0, 0),
    ],
)
def test_one_seal_distinguishes_fixing_opening_and_partial_liquidation(
    feedback, after, depth, rate, lots, cost, closed
):
    r = request()
    m = with_later_fixing(
        market(entry_after_entitlement=after, depth=depth, rate=rate), C3 + 38
    )
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    plan = owned(p)
    out = endpoint().simulate(
        financial_request=r, market_inputs=m, strategy=Actor(), feedback_policy=feedback
    )
    split = plan.reconcile(out, expected_plan_identity=plan.identity)
    (bill,) = split.funding
    assert bill.payment.entitled_lots == (("a", lots),)
    assert bill.payment.amount_counts == (("a", cost),)
    assert (bill.payment.economic_at, bill.payment.received_at) == (C3, C3 + 38)
    assert split.received_lots(C3 + 37)[0, 0, "net", "a"] == 0
    assert split.received_lots(C3 + 38)[0, 0, "net", "a"] == 10 - closed
    assert wallets(split)[0, 1] == (200 + cost - 18 * closed, 0)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_realized_revision_does_not_reweight_the_original_lots_on_restore(feedback):
    r, m, end = four_revision_market()
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    plan = owned(p)
    out = cold_result(p, Actor, C4 + 2 * MINUTE + 26, end)
    split = plan.reconcile(out, expected_plan_identity=plan.identity)
    assert [
        (
            b.payment.payment_id,
            b.payment.revision,
            b.payment.entitled_lots,
            b.payment.amount_counts,
            b.payment.received_at,
        )
        for b in split.funding
    ] == [
        (NEXT_PAYMENT, 0, (("a", 6),), (("a", -6),), C4 + 40),
        (PAYMENT, 4, (("a", 10),), (("a", -3),), C4 + 3 * MINUTE + 40),
    ]
    assert wallets(split)[0, 1] == (119, 0)


def _two_wallet_case():
    r, m = pool_case(third_traded=False, funding=True)
    b = r.financial.order_bundle
    orders = (*b.scheduled_commands, _command(82, C2 - 6, 0, 1, 2, 100))
    r = type(r)(
        financial=replace(
            r.financial, order_bundle=replace(b, scheduled_commands=orders)
        )
    )
    (task,) = b.algorithm_bundle.tasks
    owners = (
        (task.command_id_base, "a"),
        *(
            (s.command.command_id, "b" if s.command.order_id == 82 else "c")
            for s in orders
        ),
    )
    return r, m, owners


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_future_ioc_quote_changes_only_post_cutoff_wallets(feedback):
    from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1

    r, m, owners = _two_wallet_case()
    active = m.active_maintenance
    (quote,) = active.executable_quotes
    cutoff = quote.event.economic_at - 1
    prefixes = []
    for price in (94, 95, 96):
        future = replace(quote, event=replace(quote.event, price_ticks=price))
        inputs = replace(m, active_maintenance=replace(active, executable_quotes=(future,)))
        prepared = prepare_bar1m_close(r, inputs, feedback_policy=feedback)
        reader = PoolReader()
        with Bar1MCloseStreamV1(prepared, horizon=cutoff) as stream:
            stream.drain(reader)
        assert reader.views and reader.views[-1][1:] == [12, 4, -10, 0]
        assert all(view[0] <= cutoff for view in reader.views)
        plan = owned(prepared, owners)
        out = cold_result(prepared, PoolReader, cutoff, END)
        split = plan.reconcile(out, expected_plan_identity=plan.identity)
        prefixes.append((reader.views, split.received_lots(cutoff)))
        assert [bill.payment.amount_counts for bill in split.funding] == [
            (("a", -9), ("b", -2)), (("c", 11),)
        ]
        # Each account sells two lots if the 95 limit clears, paying one per lot.
        lots = 2 if price >= 95 else 0
        assert [f.signed_lots for f in fills(split) if f.forced] == ([-lots, -lots] if lots else [])
        delta = lots * (price - 100 - 1)
        assert wallets(split) == {
            (0, 1): (155 + delta, 0),
            (1, 1): (38 + delta, 0),
            (1, 2): (34, 0),
        }
    assert prefixes[0] == prefixes[1] == prefixes[2]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_two_wallets_share_publication_barrier_and_not_funding_or_depth(feedback):
    r, m, owners = _two_wallet_case()
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    plan = owned(p, owners)
    out = cold_result(p, PoolReader, C5 + 25, END)
    split = plan.reconcile(out, expected_plan_identity=plan.identity)
    assert [
        (
            b.settlement,
            b.payment.entitled_lots,
            b.payment.amount_counts,
            b.payment.received_at,
        )
        for b in split.funding
    ] == [
        (1, (("a", 10), ("b", 2)), (("a", -9), ("b", -2)), C5 + 26),
        (2, (("c", -10),), (("c", 11),), C5 + 26),
    ]
    assert sum(f.signed_lots for f in fills(split) if f.forced) == -4
    assert split.received_lots(C5 + 25)[0, 0, "net", "a"] == 10
    assert split.received_lots(C5 + 26)[0, 0, "net", "a"] == 9


def test_missing_or_swapped_native_visit_cannot_repair_itself_by_cash_equality(
    monkeypatch,
):
    r = request()
    m = market()
    policy = FEEDBACK_POLICIES[0]
    plan = owned(prepare_bar1m_close(r, m, feedback_policy=policy))
    out = endpoint().simulate(
        financial_request=r, market_inputs=m, strategy=Actor(), feedback_policy=policy
    )
    plan.reconcile(out, expected_plan_identity=plan.identity)
    from quantbt.alpha_portfolio import _owned_funding_visits as visits

    raw = out.native.modeled_bar_funding_episodes_v1()
    (row,) = raw["rows"]
    forged = dict(raw, rows=[dict(row, fixing=row["settlement"])])
    early = dict(
        raw, rows=[dict(row, settlement=dict(row["settlement"], received_at=C3))]
    )
    from types import SimpleNamespace

    from quantbt.alpha_portfolio import _owned_readback as readback

    for page, exc in [
        (None, OutcomeUnavailable),
        (early, OutcomeInvalid),
        (forged, OutcomeInvalid),
        (dict(raw, rows=[]), OutcomeInvalid),
    ]:
        proxy = SimpleNamespace(modeled_bar_funding_episodes_v1=lambda: page)
        with monkeypatch.context() as mp:
            mp.setattr(
                readback,
                "funding_visits",
                lambda req, native, dispatch, pages: visits.funding_visits(
                    req, proxy, dispatch, pages
                ),
            )
            with pytest.raises(exc):
                plan.reconcile(out, expected_plan_identity=plan.identity)
