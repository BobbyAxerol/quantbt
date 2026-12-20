"""An opposite-side increase cannot rely on a future close to pass initial margin."""

from dataclasses import replace

import pytest

from tests.q12116 import test_hedge_bar1m as h


def _request(capital, delay):
    data, m = h.cover_case(volume="40")
    _, f = h.scenario(mark="100")
    m = replace(m, active_maintenance=f.active_maintenance)
    b = data.order_bundle
    (bracket,) = b.algorithm_bundle.tasks
    setup = h.hedge_order_sides(
        account=0,
        symbol=0,
        started_at=b.started_at,
        sides=(
            (h.SHORT, "short"),
            (h.COVER, "short"),
            (h.SECOND_COVER, "long"),
            (h.REDUCTION, "long"),
            *((h.ENTRY + i, "long") for i in range(bracket.maximum_actions)),
        ),
    )
    data = replace(
        data,
        opening_balances=((0, 1, (capital, *h.ZERO[1:])),),
        carry_bundle=replace(data.carry_bundle, events=(setup,)),
    )
    close = replace(h.cover_command(h.COVER), price_ticks=101, demand_count=6)
    add = h.place(h.SECOND_COVER, 0, lots=20, side=1, price=100).command
    return (
        data,
        m,
        (
            (h.C3 + 15 * h.SECOND, close),
            (h.C3 + 20 * h.SECOND + 9 * (20 * h.SECOND) // 50 + delay, add),
        ),
    )


@pytest.mark.parametrize("feedback", h.FEEDBACK_POLICIES)
@pytest.mark.parametrize("delay", [-1, 0, 1])
@pytest.mark.parametrize("capital", [107, 108, 109, 129, 130, 131])
def test_admission_at_the_exact_cover_touch(feedback, delay, capital):
    data, market, schedule = _request(capital, delay)
    prefix, out = h.cover_one_shot_and_restore(data, market, feedback, schedule)
    # Long 10 at 100 and short 6 at 110. Net funding and two fees
    # leave C-8. Before the cover, the additional 20 lots would need
    # 36*5 of IM against C-8+60-2. On the descending leg the cover
    # touches 101 at +23.6s and takes priority over same-time ingress.
    # After it, adding 20 needs 30*5 against C-8+54-2-2.
    accepted = capital >= (130 if delay < 0 else 108)
    assert {
        r["payment_id"]: r["amount"] for r in h._rows(prefix, "carry.funding_payments")
    } == {914: -10, 915: 6}
    assert h._rows(prefix, "account.terminal_balances")[0]["available"] == capital - 8
    assert [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in h.fills(out)
    ] == [(h.ENTRY, 10, 100), (h.SHORT, 6, 110), (h.COVER, 6, 101)] + (
        [(h.SECOND_COVER, 20, 100)] if accepted else []
    )
    assert [(r["currency"], r["count"]) for r in h._rows(out, "account.fees")] == [
        (1, 2)
    ] * (3 + accepted)
    assert {
        r["position_side"]: r["lots"]
        for r in h._rows(out, "account.terminal_positions")
    } == {"long": 10 + 20 * accepted, "short": 0}
    (wallet,) = h._rows(out, "account.terminal_balances")
    assert (wallet["available"], wallet["reserved"]) == (capital + 44 - 2 * accepted, 0)
    rows = [r for r in h.reports(out) if r["order_id"] in (h.COVER, h.SECOND_COVER)]
    ack = (h.SECOND_COVER, 1 if accepted else 2)
    close = (h.COVER, 3)
    assert [(r["order_id"], r["report_kind"]) for r in rows] == [(h.COVER, 1)] + (
        [ack, close] if delay < 0 else [close, ack]
    ) + ([(h.SECOND_COVER, 3)] if accepted else [])
    assert [r["reason"] for r in rows if r["reason"]] == (
        []
        if accepted
        else ["order risk initial deficit requires a nonreversing risk reduction"]
    )
    assert all(h._clock(r) == (h.C4, h.C4, h.C4 + 20) for r in h.fills(out)[2:])
