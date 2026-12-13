"""Accepted quantities follow economic time, independent of delivery order."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import reports
from tests.orders_q12108.test_public_recorded_reports import scheduled
from tests.q12116.test_recorded_working_quantity_native import (
    balances,
    make_request,
    simulate,
)

from .test_retry_recorded_lineage import resume


def limited(
    mode="incremental",
    initial=2,
    qty=3,
    late=False,
    middle=None,
    suffix=False,
    reprice=False,
    cut=60,
):
    f = make_request(10000, initial, qty, qty)
    b = f.order_bundle
    (entry,) = b.scheduled_commands
    a, c = b.recorded_reports

    def edit(rev, at, total):
        return scheduled(
            OrderExecutionCommand(
                command_id=10 + rev,
                action="amend",
                order_id=10,
                revision_id=rev,
                price_ticks=100,
                demand_unit="lots",
                demand_count=total,
            ),
            500 + rev,
            at,
        )

    commands = [entry, edit(2, 7, middle or 5)]
    if middle is not None:
        commands.append(edit(3, 9, 5))
    if mode == "cumulative":

        def cum(r):
            return replace(
                r, mode=mode, fill_id=None, price_ticks=None, cumulative_sequence=1
            )

        a, c = map(cum, (a, c))

    def move(r, at):
        op = r.operation
        replacement = (
            replace(op.replacement, available_at=at) if op.replacement else None
        )
        return replace(
            r,
            available_at=at,
            received_at=at + 4,
            operation=replace(op, available_at=at, replacement=replacement),
        )

    if late:
        rows = [
            move(
                replace(
                    a,
                    quantity_lots=qty,
                    operation=replace(
                        a.operation, payload=(0, 1, 0, qty), fees=((0, qty, 700),)
                    ),
                ),
                15,
            )
        ]
    else:
        rows = [a, move(c, 15)]
    if suffix:
        op = replace(
            a.operation,
            operation_id=23,
            source_event_id=23,
            economic_at=11,
            available_at=11,
            price="98",
        )
        y = replace(
            a,
            event_id=303,
            source_id=303,
            economic_at=11,
            available_at=11,
            received_at=13,
            order_revision_id=2,
            report_id=102,
            fill_id=102,
            price_ticks=98,
            operation=op,
        )
        rows.insert(0 if late else 1, y)
        if reprice:
            repl = replace(op, available_at=22, price="96", revision=1)
            corr = FinancialOperation(
                24,
                23,
                "correction",
                (23,),
                11,
                22,
                revision=1,
                definition_revision=1,
                replacement=repl,
            )
            rows.append(
                replace(
                    y,
                    report_id=103,
                    event_id=304,
                    source_id=304,
                    received_at=26,
                    available_at=22,
                    price_ticks=96,
                    report_revision=1,
                    previous_report_id=102,
                    operation=corr,
                )
            )

    def selected(seq):
        return tuple(row for row in seq if row.available_at <= cut)

    b = replace(
        b,
        profile=replace(b.profile, report_mode=mode),
        scheduled_commands=selected(commands),
        recorded_reports=selected(rows),
    )
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=b, as_of=cut, carry_bundle=CarryBundle(()))
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("initial,middle", [(2, None), (5, 2), (2, 4)])
@pytest.mark.parametrize("qty", [1, 2, 3, 4])
def test_fill_respects_every_accepted_revision_even_without_an_intervening_trade(
    mode, late, initial, middle, qty
):
    params = dict(mode=mode, late=late, initial=initial, middle=middle, qty=qty)
    prior = simulate(limited(**params, cut=14))
    before = balances(prior.native)
    assert before == ((9495, 505, 0) if late else (9495, 404, 1))
    if qty > min(initial, middle or initial):
        with pytest.raises(
            ValueError, match="invalid order lifecycle transition"
        ) as error:
            simulate(limited(**params))
        rejected = error.value.quantbt_financial_partial
        assert balances(rejected) == before
        assert rejected.order_execution.correction_count == 0
        assert rejected.order_execution.original_fill_count == int(not late)
        assert (
            rejected.order_execution.report_fee_counts.tolist()
            == prior.native.order_execution.report_fee_counts.tolist()
        )
        return
    out = simulate(limited(**params))
    held = 101 * (5 - qty)
    paid = (101 if late else 98) * qty
    assert balances(out.native) == (10000 - paid - held, held, qty)
    assert out.nav == 10000 - paid + qty * 100


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("cut", [7, 11, 14, 15, 18, 21, 22, 26])
def test_backdated_completion_preserves_followup_reprice_of_later_revision(late, cut):
    def scenario(at=60):
        return limited(initial=6, qty=4, late=late, suffix=True, reprice=True, cut=at)

    out = simulate(scenario())
    restored = resume(scenario(cut), scenario())
    assert reports(restored) == reports(out)
    # Four at 97 (or late original 100), one at 96, five unit fees.
    spent = 4 * (100 if late else 97) + 96 + 5
    assert balances(restored.native) == (10000 - spent, 0, 5)
    assert restored.nav == 10500 - spent
    assert sum(restored.native.order_execution.report_fee_counts.tolist()) == 5
    assert restored.native.order_execution.correction_count == 2 - int(late)
    last = reports(restored)[-1]
    assert (
        last["command_id"],
        last["revision_id"],
        last["fill_delta_lots"],
        last["fill_price_ticks"],
    ) == (12, 2, 0, 96)
    assert (last["economic_at"], last["available_at"], last["received_at"]) == (
        11,
        22,
        26,
    )
    assert (last["filled_count"], last["working_count"]) == (5, 0)
