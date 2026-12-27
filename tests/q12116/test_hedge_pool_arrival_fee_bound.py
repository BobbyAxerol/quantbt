"""A price update cannot turn a resting order into an arriving taker."""

from dataclasses import replace

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_close_rights import pair
from tests.q12116.test_oma_joint_funding_risk import _rows


def _book(side, effect, submitted, reverse, upper, cut):
    # Both SELL and BUY orders take two ns to reach the venue. At 24 a new
    # opposing snapshot shows one lot two ticks better, then four one tick
    # better. There is no passive print at any time.
    req = pair(
        side=side,
        held=2,
        levels=((2, 1), (1, 4)),
        reverse=reverse,
        bill=-4,
        edit="decrease",
        effect=effect,
        horizon=cut,
    )
    body = req.financial
    b = body.order_bundle
    commands = tuple(
        replace(c, economic_at=submitted, available_at=submitted, received_at=submitted)
        if c.command.action == "place" and c.command.order_id in (401, 481)
        else c
        for c in b.scheduled_commands
    )
    # One percent in cents is exactly ticks * lots. Offset only the four
    # opening fees, keeping cash after entry fixed across fee scenarios.
    fee = (
        OrderExecutionFee(
            currency=0, minimum_count=0, basis="quote_notional", rate="0.01"
        ),
    )
    (inst,) = b.instruments
    inst = replace(inst, upper_price_ticks=upper, maker_fees=fee, taker_fees=fee)
    opening = tuple(
        (a, ccy, (amount[0] + (1460 if a == 0 else 340), *amount[1:]))
        for a, ccy, amount in body.opening_balances
    )
    return replace(
        req,
        financial=replace(
            body,
            opening_balances=opening,
            order_bundle=replace(b, instruments=(inst,), scheduled_commands=commands),
        ),
    )


def _reconcile(out, side, expected):
    # Native cents after four opening trades and the t23 debit on account 7.
    cash = {0: 7800, 7: 16800}
    lots = {0: [10, -6], 7: [4, -2]}
    pnl = {0: [0, 0], 7: [0, 0]}
    leg = int(side == "short")
    sign = 1 if leg else -1
    fees = [1000, 660, 400, 140]
    actual = [
        (
            r["order_id"],
            r["economic_at"],
            r["received_at"],
            r["side"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
        )
        for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    assert actual == [(oid, 24, 28, sign, n, px) for oid, n, px in expected]
    for oid, n, px in expected:
        owner = {401: 0, 481: 7, 302: 7}[oid]
        basis = (100, 70 if owner else 110)[leg]
        gross = sign * n * (basis - px) * 100
        pnl[owner][leg] += gross
        lots[owner][leg] += sign * n
        assert lots[owner][leg] * sign <= 0
        fees.append(n * px)
        cash[owner] += gross - n * px
    assert [r["count"] for r in _rows(out, "account.fees")] == fees
    assert {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    } == {a: (v, 0) for a, v in cash.items()}
    assert [
        (r["account"], r["position_side"], r["lots"], r["realized_native_count"])
        for r in _rows(out, "account.terminal_positions")
    ] == [
        (a, name, lots[a][i], pnl[a][i])
        for a in (0, 7)
        for i, name in enumerate(("long", "short"))
    ]
    nav = sum(cash.values()) + 100 * sum(
        -40 * long - (10 if a else 50) * short for a, (long, short) in lots.items()
    )
    mm = 60 * sum(long - short for long, short in lots.values())
    pool = _pool(out)
    assert [
        pool[key]
        for key in (
            "nav",
            "initial_margin",
            "maintenance_margin",
            "maintenance_shortfall",
        )
    ] == pytest.approx(
        [nav / 100, 5 * mm / 100, mm / 100, max(0, mm - nav) / 100], rel=0, abs=1e-10
    )
    depth = out.native.order_execution.liquidity
    assert dict(zip(depth.counter_names, depth.counters, strict=True))[
        "lots_consumed"
    ] == 22 + sum(n for _, n, _ in expected)


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("effect", [23, 24, 25])
@pytest.mark.parametrize("submitted", [16, 22])
@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("cut", [22, 23, 24, 28])
def test_resting_or_arriving_at_the_same_snapshot(
    side, effect, submitted, reverse, cut
):
    def tape(end):
        return _book(side, effect, submitted, reverse, 500, end)

    req = tape(40)
    out = run_hedge(req)
    # Earlier manual GTCs cannot consume a later snapshot. At dispatch
    # wallet 7 holds 2 lots: long 4 leaves 2 for liquidation, short 2
    # leaves none. A later shrink cannot retroactively enlarge that cap.
    if submitted == 16:
        expected = [(302, 1, 62), (302, 1, 61)] if side == "long" else []
    else:
        # The arriving BUYs can take, invalidating the short mandate.
        # The SELLs face an upper-band fee of 500 cents against 100
        # cents of improvement and 60 cents of released maintenance.
        expected = [(401, 1, 58), (481, 2, 59)] if side == "short" else []
    _reconcile(out, side, expected)
    (edit,) = [r for r in reports(out) if r["command_id"] == 551]
    if submitted == 16:
        assert edit["available_at"] == effect
        if side == "short":
            assert edit["report_kind"] == 9
        else:
            assert (
                edit["reason"]
                == "pending SELL risk repricing requires deficit-free baselines"
            )
    else:
        assert edit["reason"] == (
            "UNKNOWN_ORDER" if effect == 23 else "ORDER_ACTION_ALREADY_PENDING"
        )
    check_restore(out, req, tape(cut))


@pytest.mark.parametrize("upper", [110, 159, 160, 161, 500])
@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("cut", [22, 23, 24, 28])
def test_sell_fee_witness_is_conservative_but_debit_uses_real_level(
    upper, reverse, cut
):
    def tape(end):
        return _book("long", 24, 22, reverse, upper, end)

    req = tape(40)
    out = run_hedge(req)
    # The first lot can offset 100 cents at the limit plus 60 cents MM.
    # The executed level is 62, never the fee witness at the price band.
    accepted = upper <= 100 + 60
    _reconcile(out, "long", [(401, 1, 62)] if accepted else [])
    reason = (
        "pending SELL risk repricing requires deficit-free baselines"
        if accepted
        else "order risk worsens pooled maintenance deficit"
    )
    assert [
        (r["order_id"], r["reason"])
        for r in reports(out)
        if r["command_id"] != 551 and r["report_kind"] == 2 and r["available_at"] == 24
    ] == [(oid, reason) for oid in ([481, 302] if accepted else [401, 481, 302])]
    check_restore(out, req, tape(cut))
