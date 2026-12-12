"""Receipt-clock rights on the one native ledger."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.core.outcome_source import OutcomeInvalid

from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_bar1m_cross_margin import case, execute, prepare_bar1m_close
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_shared_owned_orders import fills, wallets


def dynamic(side, at, total, future, *, first=2, early=False, cancel_at=28):
    amend = replace(
        cancel(40, 30, 18),
        command=OrderExecutionCommand(
            command_id=40,
            action="amend",
            order_id=30,
            revision_id=2,
            demand_unit="lots",
            demand_count=total,
            price_ticks=100,
        ),
    )
    orders = (
        _command(10, 1, 0, side, 5, 100),
        _command(20, 2, 0, side, 3, 100),
        _command(30, at, 0, -side, 2, 100, reduce_only=True),
        amend,
        cancel(50, 30, cancel_at),
    )
    quotes = (
        _quote(1, 6, side, first, 100),
        _quote(2, 14, side, 8 - first, 100),
        _quote(3, 13 if early else 15, -side, 1, 100),
        _quote(4, 22, -side, future, 100),
        _quote(5, 36, -side, 5, 100),
    )
    return SharedNettingV1.from_orders(
        financial_request=gross(
            orders, tuple(sorted(quotes, key=lambda q: q.economic_at))
        ),
        command_owners=((10, "a"), (20, "b"), (30, "a"), (40, "a"), (50, "a")),
        reduction_policy="received_fills_v1",
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("at", [8, 9, 10])
@pytest.mark.parametrize("total", [3, 5, 6])
def test_dynamic_rights_at_receipt_and_amended_total(side, at, total):
    value = dynamic(side, at, total, 5)
    if at <= 9 or total > 5:
        with pytest.raises(OutcomeInvalid, match="insufficient received"):
            value.simulate()
        return
    out = value.simulate()
    assert out.received_lots(40) == {
        (0, 0, "net", "a"): side * (5 - total),
        (0, 0, "net", "b"): 3 * side,
    }
    assert wallets(out) == {(0, 1): (20000, 0)}
    other = dynamic(side, at, total, 1).simulate()
    assert [r for r in other.receipts if r.report.received_at < 22] == [
        r for r in out.receipts if r.report.received_at < 22
    ]
    assert other.received_lots(40)[0, 0, "net", "a"] == side * 3


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mark,depth", [("79", 4), ("79", 0), ("80", 4)])
def test_pooled_bar_retires_protection_before_actual_reduction(mark, depth, feedback):
    r, m = case(mark, depth=depth)
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    plan = SharedNettingV1.from_orders(
        financial_request=p.request,
        command_owners=((1000, "alpha"),),
        pooled_maintenance=(300,),
    )
    result, _ = execute(r, m, feedback)
    out = plan.reconcile(result, expected_plan_identity=plan.identity)
    closed = depth if mark == "79" else 0
    assert [f.signed_lots for f in fills(out)] == ([10, -closed] if closed else [10])
    assert out.received_lots(r.financial.as_of)[0, 0, "net", "alpha"] == 10 - closed
    if closed:
        forced = fills(out)[-1]
        (part,) = forced.portions
        assert (part.owner, part.signed_lots, part.physical_realized_count) == (
            "alpha",
            -4,
            -72,
        )
        assert any(
            s.reason == "MODELED_BAR_MAINTENANCE_CANCEL"
            and s.report.report_id < forced.report.report_id
            for s in out.receipts
        )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_liquidation_splits_only_actual_shared_inventory(feedback):
    from quantbt.alpha_portfolio.owned_orders import HEDGE_KIND, KIND

    from .test_bar1m_pooled_trading import C2, PoolReader, endpoint, pool_case

    r, m = pool_case(third_traded=False)
    book = r.financial.order_bundle
    extra = _command(82, C2 - 6, 0, 1, 2, 100)
    orders = (*book.scheduled_commands, extra)
    r = type(r)(
        financial=replace(
            r.financial, order_bundle=replace(book, scheduled_commands=orders)
        )
    )
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    (task,) = book.algorithm_bundle.tasks
    ids = tuple(
        e.payload[4]
        for e in p.request.financial.carry_bundle.events
        if e.kind in (KIND, HEDGE_KIND)
    )
    bindings = (
        (task.command_id_base, "alpha"),
        *(
            (s.command.command_id, "beta" if s.command.order_id == 82 else "gamma")
            for s in orders
        ),
    )
    plan = SharedNettingV1.from_orders(
        financial_request=p.request, command_owners=bindings, pooled_maintenance=ids
    )
    result = endpoint().simulate(
        financial_request=r,
        market_inputs=m,
        strategy=PoolReader(),
        feedback_policy=feedback,
    )
    out = plan.reconcile(result, expected_plan_identity=plan.identity)
    first, second = [f for f in fills(out) if f.forced]
    # Prefix truncation by owner on the pre-fill 10:2 inventory.
    assert [
        (p.owner, p.signed_lots, p.physical_realized_count, p.fees)
        for p in first.portions
    ] == [("alpha", -1, -5, ((1, 1),)), ("beta", -1, -5, ((1, 1),))]
    assert [(p.owner, p.signed_lots) for p in second.portions] == [("gamma", -2)]
    assert [
        out.received_lots(r.financial.as_of)[0, 0, "net", k] for k in ("alpha", "beta")
    ] == [9, 1]
    assert any(
        s.reason == "MODELED_BAR_MAINTENANCE_CANCEL"
        and s.report.report_id < first.report.report_id
        for s in out.receipts
    )


def test_seeded_partial_amend_cancel():
    from random import Random

    rng = Random(821)
    for _ in range(35):
        side = rng.choice([-1, 1])
        total = rng.randint(2, 5)
        first = rng.randint(2, 4)
        depth = rng.randint(1, 6)
        early = rng.choice((False, True))
        cancel_at = rng.choice((19, 23, 28))
        out = dynamic(
            side, 10, total, depth, early=early, first=first, cancel_at=cancel_at
        ).simulate()
        # Receipt grants only two lots at submission, before the second fill.
        # At t13 the remaining same-account entry would self-match.
        retired = any(row.reason == "STP_CANCEL_TAKER" for row in out.receipts)
        assert retired == early
        reduced = (
            0 if early else 1 + (min(depth, total - 1) if cancel_at + 2 > 22 else 0)
        )
        assert out.received_lots(40).get((0, 0, "net", "a"), 0) == side * (5 - reduced)
        assert out.received_lots(40)[0, 0, "net", "b"] == side * 3
        assert wallets(out) == {(0, 1): (20000, 0)}
