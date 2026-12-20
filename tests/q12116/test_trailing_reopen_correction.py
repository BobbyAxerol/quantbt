"""Attribution of a late funding revision after a trailing close and a fresh opening."""

from dataclasses import replace

import pytest

from .test_modeled_immediate_match_frontier import _command, _event, _quote
from .test_order_funding_collisions import _simulate, reports, restart
from .test_trailing_exit_revised_funding import _tape


def _reopen(side, fix, new_side, receipt, end):
    root = _tape(side, fix, 2, 16, end)
    body = root.financial
    carry = body.carry_bundle
    events = tuple(
        replace(e, received_at=receipt) if e.event_id == 503 else e
        for e in carry.events
    )
    # The second bill must use only the new three lots, even if the old
    # correction is still invisible to the client at the second fixing.
    second = (
        _event(601, 21, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            602, 22, "funding_payment", (601,), rate="0.02", received=25, causes=(601,)
        ),
    )
    book = body.order_bundle
    command = _command(900, 17, 0, new_side, 3, 100)
    quote = _quote(14, 20, new_side, 3, 100)
    orders = replace(
        book,
        scheduled_commands=(command,) if end >= 17 else (),
        opportunities=(*book.opportunities, quote) if end >= 20 else book.opportunities,
    )
    return replace(
        root,
        financial=replace(
            body,
            order_bundle=orders,
            carry_bundle=replace(
                carry, events=events + tuple(e for e in second if e.available_at <= end)
            ),
        ),
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("flip", [False, True])
@pytest.mark.parametrize("fix", [8, 9])
@pytest.mark.parametrize("receipt", [19, 20, 24])
def test_trailing_correction_stays_with_closed_inventory_on_reentry(
    side, flip, fix, receipt
):
    new_side = -side if flip else side
    full = _reopen(side, fix, new_side, receipt, 100)
    direct = _simulate(full)
    # Rotate the checkpoint through pending entry, entry booked and second payment.
    prefix = _reopen(side, fix, new_side, receipt, {19: 17, 20: 20, 24: 22}[receipt])
    restored = restart(prefix, full)
    assert reports(direct) == reports(restored)
    for table in (
        "carry.entitlements",
        "carry.funding_payments",
        "account.cash_postings",
        "account.position_postings",
        "account.terminal_positions",
    ):
        assert (
            direct.financial_audit_page(table, 0)["rows"]
            == restored.financial_audit_page(table, 0)["rows"]
        )
    legs = [r for r in reports(restored) if r["fill_delta_lots"]]
    assert [
        (r["economic_at"], r["side"] * r["fill_delta_lots"], r["fill_price_ticks"])
        for r in legs
    ] == [
        (4, 5 * side, 100),
        (8, -2 * side, 100 + 4 * side),
        (12, -3 * side, 100 + 17 * side),
        (20, 3 * new_side, 100),
    ]
    old_lots = side * (5 if fix == 8 else 3)
    assert [
        r["lots"]
        for r in restored.financial_audit_page("carry.entitlements", 0)["rows"]
    ] == [old_lots, 3 * new_side]
    bills = restored.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert [(b["revision"], b["amount"]) for b in bills] == [
        (1, old_lots),
        (0, -6 * new_side),
    ]
    (position,) = restored.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert position["lots"] == 3 * new_side
    assert (
        direct.nav == restored.nav == 20000 + 2 * 4 + 3 * 17 + old_lots - 6 * new_side
    )
