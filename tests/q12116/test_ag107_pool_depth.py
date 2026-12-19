"""A better quote size cannot erase a funded pooled maintenance execution."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_hedge_cross_pool import _wallets, pooled
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance


def pool_request(depth, donors, *, trader=10_000, mark=60, horizon=40, feedback=0):
    request = _maintenance_case(
        "long",
        -1,
        65,
        mark,
        horizon=horizon,
        feedback=feedback,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    f = pooled(request.financial, donor=donors[0])
    owners = {0: trader, **dict(enumerate(donors, 7))}

    def risk(template):
        return replace(
            template,
            profiles=tuple(replace(template.profiles[0], account=k) for k in owners),
        )

    orders = f.order_bundle
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            accounts=tuple(owners),
            opening_balances=tuple(
                (k, 0, (v, 0, 0, 0, 0, 0, 0)) for k, v in owners.items()
            ),
            order_bundle=replace(
                orders,
                initial_risk=risk(orders.initial_risk),
                opportunities=tuple(
                    replace(q, lots=depth) if q.economic_at == 14 else q
                    for q in orders.opportunities
                ),
            ),
            risk_request=risk(f.risk_request),
        )
    )


def assert_close(result, depth, donors, trader, mark):
    # Both entries and the manual close cost 100 minor each. Each lot
    # closed at 65 realizes -3500. The IOC pays its own minimum just once.
    available = trader - 300 - 3500
    lots = min(depth - 1, 4, max(0, (available - 100) // 3500))
    cash = available - lots * 3500 - (100 if lots else 0)
    remaining = 9 - lots
    expected = [(401, 1, 65)] + ([(301, lots, 65)] if lots else [])
    assert [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in fills(result)
        if r["economic_at"] == 14
    ] == expected
    assert _wallets(result) == {0: cash, **dict(enumerate(donors, 7))}
    assert hedge_positions(result) == {
        "long": (remaining, 100.0, -3500 * (1 + lots)),
        "short": (-6, 110.0, 0),
    }
    assert [r["count"] for r in _rows(result, "account.fees")] == [100] * (
        3 + bool(lots)
    )
    last = [r for r in reports(result) if r["order_id"] == 301][-1]
    assert last["accepted_count"] == 4
    assert last["terminal_unfilled_count"] == 4 - lots
    if not lots:
        assert last["reason"] == (
            "NO_TRADABLE_REMAINDER" if depth == 1 else "INSUFFICIENT_NATIVE_CURRENCY"
        )
    nav = (cash + sum(donors)) / 100 + remaining * (mark - 100) + 6 * (110 - mark)
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["nav"] == pytest.approx(nav)
    assert pool["maintenance_shortfall"] == pytest.approx(
        max(0, (remaining + 6) * mark / 100 - nav)
    )


@pytest.mark.parametrize("depth", [1, 2, 3, 4, 5, 6])
@pytest.mark.parametrize("donors", [(500,), (200, 300)])
def test_surplus_depth_preserves_the_affordable_close(depth, donors):
    assert_close(run_hedge(pool_request(depth, donors)), depth, donors, 10_000, 60)


@pytest.mark.parametrize("trader", [7399, 7400, 7401, 10899, 10900, 10901])
def test_trader_pays_last_cent_of_fee_without_spending_donor_cash(trader):
    # Fixed collateral across the boundary for each pair of lot sizes.
    total, mark = (10_500, 60) if trader < 8000 else (11_500, 55)
    donors = (total - trader,)
    case = pool_request(6, donors, trader=trader, mark=mark)
    assert_close(run_hedge(case), 6, donors, trader, mark)


@pytest.mark.parametrize("depth", [1, 2, 3, 6])
def test_restart_after_execution_before_receipt(depth):
    donors = (200, 300)
    full = pool_request(depth, donors, feedback=3)
    prefix = pool_request(depth, donors, feedback=3, horizon=16)
    schema = "quantbt.ag107.pending.v1"

    def resume(session):
        session.append(full, expected_generation=0)
        assert 17 in _advance(session)
        return session.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as session:
        assert all(t < 17 for t in _advance(session))
        packet = session.checkpoint(caller_schema=schema, caller_state=b"t16")
        warm = resume(session)
    detached, state = NativeFinancialStreamSessionV2.restore(
        prefix, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    with detached:
        assert state == b"t16"
        cold = resume(detached)
    direct = run_hedge(full)
    assert reports(warm) == reports(cold) == reports(direct)
    for result in (direct, warm, cold):
        assert_close(result, depth, donors, 10_000, 60)


@pytest.mark.parametrize("depth", [1, 2, 3, 5])
def test_buy_to_cover_cannot_spend_the_other_wallet(depth):
    base = _maintenance_case(
        "short",
        1,
        135,
        140,
        commands=(_command(401, 13, 0, 1, 1, 135, tif="gtc", reduce_only=True),),
        sides=((401, "short"),),
    )
    f = pooled(base.financial, donor=500)
    book = f.order_bundle
    first, second, market = book.opportunities
    book = replace(
        book,
        scheduled_commands=(
            _command(101, 1, 0, 1, 6, 90),
            _command(102, 7, 0, -1, 10, 100),
            book.scheduled_commands[-1],
        ),
        opportunities=(
            replace(first, price_ticks=90, lots=6),
            replace(second, price_ticks=100, lots=10),
            replace(market, lots=depth),
        ),
    )
    result = run_hedge(
        FinancialExecutionRequestV1(financial=replace(f, order_bundle=book))
    )
    lots = min(depth, 2)
    assert [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in fills(result)
        if r["economic_at"] == 14
    ] == [(401, 1, 135), (301, 1, 135)][:lots]
    assert _wallets(result) == {0: 9800 - 3600 * lots, 7: 500}
    assert hedge_positions(result) == {
        "long": (6, 90.0, 0),
        "short": (-10 + lots, 100.0, -3500 * lots),
    }
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["nav"] == 3 + 4 * lots
    # An honest partial liquidation can leave a residual breach.
    assert pool["maintenance_shortfall"] == pytest.approx(
        (16 - lots) * 1.4 - pool["nav"]
    )
