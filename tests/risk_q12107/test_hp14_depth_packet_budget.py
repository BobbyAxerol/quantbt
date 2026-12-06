"""Literal native depth, fee, and reserve oracles at the FOK packet limit."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.core.financial_replay import FinancialOpeningReservation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_native_maintenance_price_grid import _simulate

from .test_okx_working_credit import depth, place, request, resume_credit, settlement


def packet_request(horizon, levels, fee, *, fractional=False, keep_reserve=False, followup=False):
    first_tick = 100_000 if fractional else 100
    order = place(40, 8, levels, tif="fok")
    order = replace(order, command=replace(order.command, price_ticks=first_tick))
    commands = (order,)
    if followup:
        probe = place(41, 14, 1, tif="fok")
        commands += (replace(probe, command=replace(probe.command, price_ticks=first_tick)),)
    book = depth(6, *range(first_tick, first_tick + levels))
    body = request(horizon, commands, capacity=500, book=book, lots=levels).financial
    first, linear = body.order_bundle.instruments
    fee_rule = replace(linear.taker_fees[0], rate=str(fee))
    linear = replace(
        linear, maximum_lots=100, maker_fees=(fee_rule,), taker_fees=(fee_rule,),
        price_quantum="0.001" if fractional else "1",
        upper_price_ticks=101_000 if fractional else linear.upper_price_ticks,
    )
    orders = replace(body.order_bundle, instruments=(first, linear),
                     profile=replace(body.order_bundle.profile, maximum_reports_per_order=128))
    body = replace(body, order_bundle=orders)
    if keep_reserve:
        balances = tuple((account, currency, (counts[0], 7, *counts[2:]) if currency == 1 else counts)
                         for account, currency, counts in body.opening_balances)
        reservation = FinancialOpeningReservation(700, 0, 701, 0, ((1, 7),))
        body = replace(body, opening_balances=balances, opening_reservations=(reservation,))
    return FinancialExecutionRequestV1(financial=body)


def audit_rows(result, section):
    start = 0
    rows = []
    while start is not None:
        page = result.financial_audit_page(section, start)
        rows.extend(page["rows"])
        start = page["next_start"]
    return rows


def sell_fills(result):
    return [(row["correlation_id"], row["economic_at"], row["lots"], Decimal(row["price"]))
            for row in audit_rows(result, "account.operations") if row["kind"] == "PositionFill"]


def lots_consumed(result):
    liquidity = result.native.order_execution.liquidity
    return dict(zip(liquidity.counter_names, liquidity.counters, strict=True))["lots_consumed"]


def depth_operation_kinds(result):
    return [row["kind"] for row in audit_rows(result, "account.operations") if row["economic_at"] == 8]


def advance_depth(owner):
    for _ in range(128):
        if owner.advance_orders() is None:
            return
        owner.submit_orders(())
    pytest.fail("depth feedback exceeded the declared report bound")


@pytest.mark.parametrize("levels,fee,fractional", (
    (62, 0, False),
    (64, 0, False),  # 64 fills without a reserve.
    (62, 2, False),  # Original 62-level review repro with reserve and profitable execution.
    (63, 2, False),  # 63 fills and a release.
    (62, 2, True),   # 62 fills, a release, and one settlement draw.
))
def test_fok_commits_every_price_when_actual_operations_fit(levels, fee, fractional):
    result = _simulate(packet_request(12, levels, fee, fractional=fractional))
    step = Decimal("0.001") if fractional else Decimal(1)
    assert sell_fills(result) == [(40, 8, -1, 100 + index * step) for index in reversed(range(levels))]
    assert lots_consumed(result) == levels
    assert [(row["currency"], row["count"]) for row in audit_rows(result, "account.fees")] == [(1, fee)] * levels
    kinds = (["Reserve", "Release"] if fee else []) + (["Borrow"] if fractional else [])
    assert depth_operation_kinds(result) == kinds + ["PositionFill"] * levels
    realized = 0 if fractional else sum(range(levels))
    before_credit = 3 + realized - fee * levels
    expected_draw = max(0, -before_credit)
    assert settlement(result) == (max(0, before_credit), 0, expected_draw)
    assert not audit_rows(result, "account.terminal_reservations")
    assert [(row["correlation_id"], row["count"])
            for row in audit_rows(result, "account.operations") if row["kind"] == "Borrow"] == (
        [(40, expected_draw)] if expected_draw else [])


@pytest.mark.parametrize("levels,fee,fractional", (
    (65, 0, False),
    (64, 2, False),
    (63, 2, True),
))
def test_fok_over_budget_releases_only_owned_reserve_and_restores_the_unspent_book(levels, fee, fractional):
    root = packet_request(12, levels, fee, fractional=fractional, keep_reserve=True)
    suffix = packet_request(20, levels, fee, fractional=fractional, keep_reserve=True, followup=True)
    refused, restored = resume_credit(root, suffix)
    initial_kinds = ["Reserve", "Release"] if fee else []
    assert depth_operation_kinds(refused) == initial_kinds
    assert sell_fills(refused) == []
    assert audit_rows(refused, "account.fees") == []
    assert settlement(refused) == (3, 7, 0)
    assert lots_consumed(refused) == 0
    terminal, = (row for row in audit_rows(refused, "account.terminal_positions") if row["instrument"] == 1)
    assert terminal["lots"] == levels

    one_shot = _simulate(suffix)
    for result in (refused, restored, one_shot):
        reserve, = audit_rows(result, "account.terminal_reservation_resources")
        assert (reserve["reservation_id"], reserve["currency"], reserve["count"]) == (700, 1, 7)
        order_reports = [row for row in reports(result) if row["order_id"] == 40]
        kinds = dict(dict(result.native.order_execution.enum_schema)["report_kind"])
        assert [kinds[row["report_kind"]] for row in order_reports] == ["Accepted", "Canceled"]
        cancel = order_reports[-1]
        assert cancel["reason"] == "DEPTH_PACKET_OPERATION_LIMIT"
        assert (cancel["economic_at"], cancel["available_at"], cancel["received_at"]) == (8, 8, 11)
        assert (cancel["filled_count"], cancel["working_count"], cancel["terminal_unfilled_count"]) == (0, 0, levels)

    step = Decimal("0.001") if fractional else Decimal(1)
    realized = 0 if fractional else levels - 1
    for result in (restored, one_shot):
        assert sell_fills(result) == [(41, 14, -1, 100 + (levels - 1) * step)]
        assert lots_consumed(result) == 1
        assert settlement(result) == (3 + realized - fee, 7, 0)
        assert not any(row["kind"] == "Borrow" for row in audit_rows(result, "account.operations"))
        assert [(row["currency"], row["count"]) for row in audit_rows(result, "account.fees")] == [(1, fee)]


@pytest.mark.parametrize("levels", (61, 62))
def test_fok_counts_an_accrual_before_the_draw_in_its_packet_budget(levels):
    def at(horizon):
        body = packet_request(horizon, levels, 2, fractional=True).financial
        balances = tuple((account, currency, (*counts[:3], 10, *counts[4:]) if currency == 1 else counts)
                         for account, currency, counts in body.opening_balances)
        terms, = body.carry_bundle.events
        return FinancialExecutionRequestV1(financial=replace(body, opening_balances=balances,
            carry_bundle=replace(body.carry_bundle, events=(replace(terms, rate="0.5"),))))

    before, restored = resume_credit(at(7), at(14), advance=advance_depth)
    assert settlement(before) == (3, 0, 10)
    for result in (_simulate(at(14)), restored):
        wallet, = [row for row in audit_rows(result, "account.terminal_balances") if row["currency"] == 1]
        packet = [(row["kind"], row.get("count")) for row in audit_rows(result, "account.operations")
                  if row["economic_at"] == 8]
        assert packet[:2] == [("Reserve", None), ("Release", None)]
        if levels == 61:
            # 61 fills + release + accrual + draw. The preceding acceptance
            # reserve is in its own packet. Half-even rounds 10*.5*7/10 to 4.
            assert packet[2:4] == [("AccrueInterest", 4), ("Borrow", 119)]
            assert [kind for kind, _ in packet[4:]] == ["PositionFill"] * 61
            assert lots_consumed(result) == len(sell_fills(result)) == 61
            assert [row["count"] for row in audit_rows(result, "account.fees")] == [2] * 61
            assert settlement(result) == (0, 0, 129) and wallet["interest"] == 4
        else:
            assert packet[2:] == []
            assert settlement(result) == (3, 0, 10) and wallet["interest"] == 0
            assert sell_fills(result) == [] and lots_consumed(result) == 0
            assert audit_rows(result, "account.fees") == []
            cancel, = [row for row in reports(result) if row["report_kind"] == 7]
            assert cancel["reason"] == "DEPTH_PACKET_OPERATION_LIMIT"
