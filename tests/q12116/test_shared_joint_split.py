"""Split one physical trade into two independently owned orders with the same aggregate risk."""

from dataclasses import replace
import pytest
from quantbt.core.financial_hedge import hedge_order_sides, SETUP
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_shared_reduction_authority import (
    envelope,
    TRADER,
    LONG,
    SHORT,
    CLOSE,
    OWNERS,
    _command,
    _quote,
    plan,
    split_plan,
    pool_summary,
    fills,
    cash,
    positions,
)

OTHER = 204


def divided(n, liquidation):
    req = envelope(funding=not liquidation, liquidation=liquidation).financial
    book = req.order_bundle
    # Move n actual lots from the first order to the second. The exchange
    # charges one extra flat fee, explicitly fund it in trader 7's wallet.
    old = tuple(
        replace(s, command=replace(s.command, demand_count=4 - n))
        if s.command.order_id == LONG
        else s
        for s in book.scheduled_commands
    )
    new = _command(OTHER, 14, TRADER, 1, n, 50)
    new = replace(new, command=replace(new.command, symbol=1))
    quote = replace(_quote(14, 15, 1, n, 50), symbol=1)
    commands = tuple(sorted((*old, new), key=lambda s: s.available_at))
    quotes = tuple(sorted((*book.opportunities, quote), key=lambda q: q.available_at))
    marker = hedge_order_sides(
        account=TRADER,
        symbol=1,
        started_at=0,
        binding_index=1,
        sides=((LONG, "long"), (SHORT, "short"), (OTHER, "long"))
        + (((CLOSE, "long"),) if liquidation else ()),
    )
    events = tuple(
        marker if e.kind == SETUP and e.payload[0] == TRADER else e
        for e in req.carry_bundle.events
    )
    opening = tuple(
        (a, c, (v[0] + 100, *v[1:])) if a == TRADER and c == 1 else (a, c, v)
        for a, c, v in req.opening_balances
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            req,
            opening_balances=opening,
            carry_bundle=replace(req.carry_bundle, events=events),
            order_bundle=replace(
                book, scheduled_commands=commands, opportunities=quotes
            ),
        )
    )


@pytest.mark.parametrize("n", [1, 2, 3])
@pytest.mark.parametrize("liquidation", [False, True])
@pytest.mark.parametrize("reverse", [True, False])
def test_same_side_two_owners_combine(n, liquidation, reverse):
    plain = plan(
        envelope(funding=not liquidation, liquidation=liquidation),
        OWNERS + (((CLOSE, "c"),) if liquidation else ()),
    ).simulate()
    bindings = OWNERS + ((OTHER, "e"),)
    req = divided(n, liquidation)
    out = split_plan(
        req,
        bindings[::-1] if reverse else bindings,
        (),
        (CLOSE,) if liquidation else (),
    ).simulate()
    assert cash(out.physical) == cash(plain.physical)
    assert positions(out.physical) == positions(plain.physical)
    assert pool_summary(out) == pool_summary(plain)
    assert out.funding == plain.funding
    held = out.received_lots(40)
    assert held[TRADER, 1, "short", "d"] == -2
    assert held[TRADER, 1, "long", "c"] == 4 - n
    assert held[TRADER, 1, "long", "e"] == n - int(liquidation)
    if liquidation:
        (forced,) = [f for f in fills(out) if f.forced]
        (owned,) = forced.portions
        assert (
            owned.owner,
            owned.signed_lots,
            owned.physical_realized_count,
            owned.fees,
        ) == ("e", -1, -1000, ((1, 100),))
        assert forced.report.fill_price_ticks == 40
        assert (
            sum(
                f.signed_lots
                for f in fills(out)
                if f.position_side == "long" and f.report.account == TRADER
            )
            == 3
        )
