"""One-unit rights at fee changes across reports, books and currency buckets."""

from dataclasses import replace

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_inverted_correction_receipts import chain, run
from tests.q12116.test_recorded_working_quantity_native import balances as cash
from tests.q12116.test_shared_spot_correction_batch import scenario
from tests.q12116.test_spot_cross_market_revision_rights import simulate, wallet
from tests.q12116.test_spot_fee_debt_frontier import competing, maker, replay


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [False, True])
@pytest.mark.parametrize("capital", [803, 804])
def test_unreceived_fee_changes_admission_but_not_client_cash(mode, cancel, capital):
    visible = []
    for fee in (1, 2):
        raw = chain(3, 1, (20, 14, 18), mode, cancel=cancel)
        b = raw.order_bundle
        *prior, last = b.recorded_reports
        op = last.operation
        replacement = replace(op.replacement, fees=((0, fee, 700),))
        revised = replace(last, operation=replace(op, replacement=replacement))
        raw = replace(
            raw,
            opening_balances=((0, 0, (capital, 0, 0, 0, 0, 0, 0)),),
            order_bundle=replace(b, recorded_reports=(*prior, revised)),
        )
        lots = 4 if cancel else 1
        cmd = replace(
            b.scheduled_commands[0].command,
            order_id=13,
            command_id=13,
            demand_count=lots,
        )
        views, out = run(raw, cmd)
        visible.append(next(book for t, book, _ in views if t == 15))
        # 100 paid by peer, 96 by corrected order, 2+4 lots held
        # across all live orders if the last submission is affordable.
        accepted = capital >= 100 + 96 + fee + 606
        (answer,) = [r for r in reports(out) if r["order_id"] == 13]
        assert answer["report_kind"] == (1 if accepted else 2)
        if not accepted:
            assert answer["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        held = 606 if accepted else 606 - 101 * lots
        assert cash(out.native) == (capital - 196 - fee - held, held, 2)
        assert out.nav == capital + 4 - fee
    assert visible[0] == visible[1]


@pytest.mark.parametrize("a,b", [(1, 2), (2, 1)])
@pytest.mark.parametrize("perm", [(0, 1, 2), (2, 1, 0)])
@pytest.mark.parametrize("cancel_at", [22, 24])
def test_sale_with_fee_uses_actual_release_despite_late_larger_receipt(
    a, b, perm, cancel_at
):
    large = 11 if a > b else 12
    raw = scenario(
        q=8, a=a, b=b, perm=perm, retry=True, late=large, edits=[(cancel_at, large, 0)]
    )
    book = raw.order_bundle
    oid = 23 - large
    src = book.recorded_reports[oid - 10]
    qty, quote = (3, 0) if oid == 11 else (2, 2)
    op = replace(
        src.operation,
        operation_id=40,
        source_event_id=40,
        economic_at=23,
        available_at=23,
        payload=(0, 1, quote, -qty),
        fees=((quote, qty, 701), (1, 1, 702)),
    )
    finish = replace(
        src,
        event_id=330,
        source_id=330,
        report_id=130,
        quantity_lots=qty + 1,
        cumulative_sequence=11,
        economic_at=23,
        available_at=23,
        received_at=31,
        operation=op,
    )
    req = replace(
        raw,
        order_bundle=replace(book, recorded_reports=(*book.recorded_reports, finish)),
    )
    left, right = 2000 - 8 * 98 + 106 * a, 50 + 123 * b
    if cancel_at > 23:
        with pytest.raises(ValueError, match="exceeds owned base") as e:
            simulate(req)
        native = e.value.quantbt_financial_partial
        assert native.order_execution.correction_count == 3
        assert wallet(native) == [(0, left, 0), (1, 3, 4), (2, right, 0)]
    else:
        result = simulate(req)
        if quote == 0:
            left += 104 * qty
        else:
            right += 120 * qty
        assert wallet(result.native) == [(0, left, 0), (1, 6 - qty, 0), (2, right, 0)]
        assert result.nav == left + right + 100 * (3 - qty)


@pytest.mark.parametrize("units", [201, 202, 203])
@pytest.mark.parametrize("threshold", [10200, 10201, 10202])
@pytest.mark.parametrize("cut", [5, 6, 7])
def test_fok_in_another_book_is_decisive_for_second_maker_fee(units, threshold, cut):
    for enough in (False, True):
        raw = maker(units, 3, [(5, 1), (7, 1)], charge=1, tier=2, route="depth")
        # At t5 the first sale posts 10100. Only an executed sibling FOK
        # can bring committed turnover to 10201 before the t7 opportunity.
        cmd = place(15, 6, lots=1 if enough else 2, price=101, tif="fok")
        raw = competing(raw, threshold, cmd, ((-1, 101, 1),), different_base=True)
        out = replay(raw, cut)
        fee = 2 if enough and threshold <= 10201 else 1
        second = units >= 201 + fee
        assert (
            fills(out)
            == [(12, 101, 1)] + [(15, 101, 1)] * enough + [(12, 101, 1)] * second
        )
        native = out.native.order_execution
        assert native.report_fee_counts.tolist() == [1] + [fee] * second
        gross = 10100 * (1 + second)
        assert native.fee_volume_counts.tolist() == [gross + 101 * enough]
        book = balances(out)
        quote = 20000 + gross - 101 * enough
        owned = units - 101 - (100 + fee) * second
        assert book[0, 0] == (quote, 0, 0, 0, 0, 0, 0)
        assert book[0, 1] == (owned + 3, 0, 0, 2, 1, 0, 0)
        assert book.get((0, 2), (0,) * 7) == (int(enough), 0, 0, 0, 0, 0, 0)
        assert out.nav == quote + 100 * (owned + enough)
