"""A GTC cancellation, bill refund and another book compete for one fee wallet."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay, view


def _race(route, effect, charge, demand):
    # T5 sells one ETH and pays one token. Two tokens are still held.
    # T7 consumes the last two free tokens in the original funding bill.
    delta = ((3, charge, 902),) if charge else ()
    raw = books(
        route,
        tokens=5,
        lots=(3, demand),
        arrival=8,
        credit="correct",
        charges=((3, 2, 901),),
        delta=delta,
    )
    b = raw.order_bundle
    eth, btc = b.scheduled_commands
    cancel = place(12, 6, action="cancel", order_id=10)
    return replace(
        raw,
        order_bundle=replace(
            b,
            profile=replace(b.profile, cancel_latency_ns=effect - 6),
            scheduled_commands=(eth, cancel, btc),
        ),
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("effect", [7, 8, 9])
@pytest.mark.parametrize("refund", [0, 1])
@pytest.mark.parametrize("demand", [1, 2, 3, 4])
def test_only_effective_releases_fund_the_peer(route, effect, refund, demand):
    raw = _race(route, effect, -refund, demand)
    # The scheduled correction and an already pending cancel effective
    # at t8 both precede a new t8 bid for the same collateral.
    budget = refund + 2 * (effect <= 8)
    accepted = demand <= budget
    held = (2 if effect > 8 else 0) + accepted * demand
    before = _simulate(view(raw, 7))
    assert balances(before)[0, 3][:2] == ((2, 0) if effect == 7 else (0, 2))
    boundary = _simulate(view(raw, 8))
    assert balances(boundary)[0, 3][:2] == (2 + refund - held, held)
    expected = [(10, 3, 1, (1,))]
    if accepted:
        expected.append((11, 101, demand, (1,)))
    fees = ((3, 2, 901),) + (((3, -refund, 902),) if refund else ())
    out = replay(raw, 7 if demand % 2 else 8)
    check(out, 5, expected, funding=4, fees=fees)
    # Hold the worst case of one minimum fee per lot. A single print
    # consumes only one minimum and releases any excess collateral.
    assert balances(out)[0, 3][:2] == (2 + refund - int(accepted), 0)
    assert [
        (r["available_at"], r["received_at"])
        for r in reports(out)
        if r["order_id"] == 10 and r["report_kind"] == 7
    ] == [(effect, effect + 4)]
    assert (
        out.native.order_execution.account_report_times.reshape(-1, 3)
        .tolist()
        .count([8, 8, 14])
        == 1
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("effect", [7, 8, 9])
def test_debit_does_not_borrow_from_same_timestamp_cancel(route, effect):
    raw = _race(route, effect, 1, 1)
    if effect == 7:
        out = replay(raw, 7)
        check(
            out,
            5,
            [(10, 3, 1, (1,)), (11, 101, 1, (1,))],
            funding=4,
            fees=((3, 2, 901), (3, 1, 902)),
        )
        return
    prefix = _simulate(view(raw, 7)).native
    with pytest.raises(ValueError, match="InsufficientSpendable") as err:
        _simulate(view(raw, 20))
    assert err.value.failed_operation == 503
    fail = err.value.quantbt_financial_partial
    assert fail.status == "INCOMPLETE"
    for name in (
        "account.operations",
        "account.terminal_balances",
        "account.cash_postings",
        "account.fees",
        "account.terminal_reservations",
    ):
        assert (
            fail.financial_audit_page_v1(name, 0, 64, 4096)["rows"]
            == prefix.financial_audit_page_v1(name, 0, 64, 4096)["rows"]
        )
