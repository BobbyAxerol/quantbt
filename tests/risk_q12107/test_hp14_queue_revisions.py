"""Native HP14 FIFO and re-entry oracles through static and restored runs."""

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import LiquidityExecutionLevel
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_partial_cancel import _order_state

from .test_okx_working_credit import depth, draws, place, request, resume_credit, revision, settlement


def opening_cash(body, cash):
    return tuple((account, currency, (cash, *counts[1:]) if currency == 1 else counts)
                 for account, currency, counts in body.opening_balances)


def queue_rows(result):
    liquidity = result.native.order_execution.liquidity
    return [(int(keys[0]), int(values[1]), int(values[4]))
            for keys, values in zip(liquidity.queue_keys.reshape(-1, 4),
                                    liquidity.queue_values.reshape(-1, 5), strict=True)]


def receipts(result, kind):
    output = result.native.order_execution
    kinds = dict(dict(output.enum_schema)["report_kind"])
    return [row for row in reports(result) if kinds[row["report_kind"]] == kind]


def review_clock(row):
    return row["economic_at"], row["available_at"], row["received_at"]


def linear_position(result):
    row, = (row for row in _rows(result, "account.terminal_positions") if row["instrument"] == 1)
    return row["lots"]


def maker_buy(identity, at):
    row = _command(identity, at, 0, 1, 2, 110, reduce_only=True)
    return replace(row, command=replace(row.command, symbol=1))


@pytest.mark.parametrize("new_size,expected_order,queue_after", (
    (2, 40, [(40, 2, 4), (41, 2, 5)]),
    (3, 41, [(41, 2, 5), (40, 2, 10)]),
    (4, 41, [(41, 2, 5), (40, 4, 10)]),
))
def test_size_increase_reorders_fifo_even_when_maker_grid_keeps_the_projected_lots(
    new_size, expected_order, queue_after,
):
    book = depth(2, 110)
    snapshot = replace(book.events[0], levels=(
        *book.events[0].levels, LiquidityExecutionLevel(side=-1, price_ticks=111, lots=1),
    ))
    trade = replace(snapshot, event_id=801, source_sequence=2, sequence=2, previous_sequence=1,
                    economic_at=14, available_at=14, received_at=14, kind="trade", levels=(),
                    trade_id=200, aggressor_side=-1, price_ticks=110, lots=3)
    amend = revision(50, 10, "amend", revision_id=2, demand_unit="lots", demand_count=new_size)
    cancel = revision(51, 18, "cancel")

    def at(horizon):
        body = request(horizon, (maker_buy(40, 4), maker_buy(41, 5), amend, cancel),
                       maker_rate="0.5", lots=-8, book=replace(book, events=(snapshot, trade))).financial
        primary, linear = body.order_bundle.instruments
        taker = replace(linear.taker_fees[0], rate="1")
        orders = replace(body.order_bundle, instruments=(primary, replace(linear, taker_fees=(taker,))))
        currencies = tuple(replace(item, rounding="exact") if index == 1 else item
                           for index, item in enumerate(body.currencies))
        return FinancialExecutionRequestV1(financial=replace(
            body, opening_balances=opening_cash(body, 100), order_bundle=orders, currencies=currencies))

    before, restored_before = resume_credit(at(9), at(25))
    after, restored_after = resume_credit(at(12), at(25))
    assert queue_rows(before) == [(40, 2, 4), (41, 2, 5)]
    assert queue_rows(after) == queue_after
    assert _order_state(after, 40) == (0, new_size, "Working", "None")
    for result in (_simulate(at(25)), restored_before, restored_after):
        assert _fills(result) == [(expected_order, 0, 14, 2, "110")]
        assert linear_position(result) == -6
        assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == [(1, 1)]
        assert not draws(result)
        amended, = receipts(result, "Amended")
        fill, = receipts(result, "Filled")
        assert (amended["order_id"], amended["working_count"], review_clock(amended)) == (40, new_size, (10, 10, 13))
        assert (fill["order_id"], fill["filled_count"], review_clock(fill)) == (expected_order, 2, (14, 14, 17))
        if new_size == 2:
            assert queue_rows(result) == [(41, 2, 5)]
            assert _order_state(result, 41) == (0, 2, "Working", "None")
            assert settlement(result) == (57, 22, 0)
        else:
            assert queue_rows(result) == []
            assert _order_state(result, 40) == (0, 0, "Terminal", "None")
            assert settlement(result) == (79, 0, 0)
            canceled, = receipts(result, "Canceled")
            assert (canceled["order_id"], canceled["terminal_unfilled_count"], review_clock(canceled)) == (
                40, new_size, (20, 20, 23))


@pytest.mark.parametrize("previous_slot", (False, True))
def test_working_repriced_gtc_reenters_the_queue_after_partial_taking(previous_slot):
    book = depth(2, 89)
    snapshot, = book.events
    if previous_slot:
        snapshot = replace(snapshot, levels=(
            *snapshot.levels, LiquidityExecutionLevel(side=-1, price_ticks=90, lots=1),
        ))
    visible = replace(snapshot, event_id=801, source_sequence=2, sequence=2, previous_sequence=1,
                      economic_at=12, available_at=12, received_at=12, levels=(
                          LiquidityExecutionLevel(side=1, price_ticks=88, lots=1),
                          LiquidityExecutionLevel(side=-1, price_ticks=89, lots=1),
                      ))
    trade = replace(visible, event_id=802, source_sequence=3, sequence=3, previous_sequence=2,
                    economic_at=14, available_at=14, received_at=14, kind="trade", levels=(),
                    trade_id=200, aggressor_side=1, price_ticks=89, lots=2)
    amend = revision(50, 10, "amend", revision_id=2, price_ticks=89, demand_unit="lots", demand_count=2)

    def at(horizon):
        body = request(horizon, (place(40, 4), amend), maker_rate="1",
                       book=replace(book, events=(snapshot, visible, trade))).financial
        return FinancialExecutionRequestV1(financial=replace(
            body, opening_balances=opening_cash(body, 40)))

    before, restored_before = resume_credit(at(8), at(24))
    after, restored_after = resume_credit(at(11), at(24))
    queued, restored_queued = resume_credit(at(13), at(24))
    assert queue_rows(before) == ([(40, 2, 4)] if previous_slot else [])
    assert queue_rows(after) == []
    assert _fills(after) == [(40, 0, 10, -1, "89")]
    assert _order_state(after, 40) == (1, 1, "PartiallyFilled", "None")
    assert queue_rows(queued) == [(40, 1, 12)]
    assert _order_state(queued, 40) == (1, 1, "PartiallyFilled", "None")
    for result in (_simulate(at(24)), restored_before, restored_after, restored_queued):
        assert _fills(result) == [(40, 0, 10, -1, "89"), (40, 0, 14, -1, "89")]
        assert linear_position(result) == 2
        assert [(row["currency"], row["count"]) for row in _rows(result, "account.fees")] == [(1, 2), (1, 1)]
        assert settlement(result) == (15, 0, 0)
        assert not draws(result)
        assert queue_rows(result) == []
        assert _order_state(result, 40) == (2, 0, "Terminal", "None")
        assert not receipts(result, "Canceled")
        accepted, = receipts(result, "Accepted")
        amended, = receipts(result, "Amended")
        assert (review_clock(accepted), review_clock(amended)) == ((4, 4, 7), (10, 10, 13))
        assert [(row["filled_count"], row["working_count"], review_clock(row)) for row in receipts(result, "Filled")] == [
            (1, 1, (10, 10, 13)), (2, 0, (14, 14, 17)),
        ]
