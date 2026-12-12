"""Concurrent manual rights, protective orders and published funding."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.outcome_source import OutcomeInvalid

from .test_hedge_bar1m import (
    C3,
    COVER,
    ORDINARY_AT,
    REDUCTION,
    SHORT,
    endpoint,
    place,
    prepare_bar1m_close,
    scenario,
)
from .test_modeled_immediate_match_frontier import _command
from .test_shared_owned_orders import BRACKETS, fills, twins, wallets
from .test_shared_reduction_authority import shared_stress


class Observe:
    def on_order_event(self, context):
        pass


def scheduled_pair(feedback, when, mark):
    # Keep the order tape and the caller's ownership frozen. No callback
    # injects a fill or a decision inferred from the complete market.
    r, m = scenario(mark=mark)
    raw = r.financial
    (old,) = raw.carry_bundle.events
    marker = replace(old, payload=(*old.payload, COVER, 2))
    initial = type(r)(
        financial=replace(raw, carry_bundle=replace(raw.carry_bundle, events=(marker,)))
    )
    p = prepare_bar1m_close(initial, m, feedback_policy=feedback)
    full = p.request.financial
    b = full.order_bundle
    entry = place(SHORT, ORDINARY_AT, lots=6, side=-1, price=110)
    close = _command(COVER, when, 0, 1, 2, 110, reduce_only=True)
    req = type(r)(
        financial=replace(
            full, order_bundle=replace(b, scheduled_commands=(entry, close))
        )
    )
    (task,) = b.algorithm_bundle.tasks
    return SharedNettingV1.from_orders(
        financial_request=req,
        command_owners=(
            (task.command_id_base, "alpha"),
            (SHORT, "beta"),
            (COVER, "beta"),
        ),
        pooled_maintenance=(REDUCTION,),
        reduction_policy="received_fills_v1",
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "mark,exposure,cash", [("100", (10, -4), 93), ("65", (8, -6), 41)]
)
@pytest.mark.parametrize("delay", [25, 26])
def test_close_receipt_tie_and_opposite_book_deficit(
    feedback, mark, exposure, cash, delay
):
    plan = scheduled_pair(feedback, C3 + delay, mark)
    out = endpoint().simulate(
        financial_request=plan.financial_request,
        strategy=Observe(),
        feedback_policy=feedback,
    )
    if delay == 25:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            plan.reconcile(out, expected_plan_identity=plan.identity)
        return
    split = plan.reconcile(out, expected_plan_identity=plan.identity)
    assert [
        (b.position_side, b.payment.amount_counts, b.payment.received_at)
        for b in split.funding
    ] == [("long", (("alpha", -10),), C3 + 25), ("short", (("beta", 6),), C3 + 25)]
    assert wallets(split) == {(0, 1): (cash, 0)}
    assert split.received_lots(plan.financial_request.financial.as_of) == {
        (0, 0, "long", "alpha"): exposure[0],
        (0, 0, "short", "beta"): exposure[1],
    }
    assert [(f.position_side, f.signed_lots, f.forced) for f in fills(split)] == [
        ("long", 10, False),
        ("short", -6, False),
        ("long", -2, True) if mark == "65" else ("short", 2, False),
    ]
    assert all(f.report.fees == ((1, 2),) for f in fills(split))


@pytest.mark.parametrize("size", [2, 3])
def test_pending_mandate_cap_is_independent_of_owner_split_at_execution(size):
    plan = SharedNettingV1.from_orders(
        financial_request=shared_stress(size),
        command_owners=((70, "a"),),
        opening_splits=((0, 0, "a", 6), (0, 0, "b", 4)),
        opening_owners=((1, 1, "c"),),
        pooled_maintenance=(50,),
        reduction_policy="received_fills_v1",
    )
    if size == 3:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            plan.simulate()
    else:
        assert plan.simulate().received_lots(30)[0, 0, "net", "a"] == 2


@pytest.mark.parametrize("owner", ["a", "b"])
def test_neither_bracket_parent_nor_its_exit_grants_free_inventory(owner):
    req = twins()
    cmd = _command(55, 35, 0, -1, 1, 120, reduce_only=True)
    book = replace(req.financial.order_bundle, scheduled_commands=(cmd,))
    plan = SharedNettingV1.from_orders(
        financial_request=type(req)(
            financial=replace(req.financial, order_bundle=book)
        ),
        command_owners=BRACKETS + ((55, owner),),
        reduction_policy="received_fills_v1",
    )
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        plan.simulate()
