"""A later release cannot fund an earlier sale when a purchase fee changes wallet."""

from dataclasses import replace

import pytest

from tests.q12116.test_spot_cross_market_revision_rights import pair, simulate, wallet
from tests.q12116.test_spot_sell_rights_after_bust import _native_rows


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cancel", [13, 14, 15, 17])
@pytest.mark.parametrize("charge", [2, 3, 4])
@pytest.mark.parametrize("sold", [11, 12])
@pytest.mark.parametrize("reverse", [False, True])
def test_restated_base_fee_checks_peer_rights_at_sale_time(
    mode, cancel, charge, sold, reverse
):
    peer = 23 - sold
    data = pair(
        10,
        second=10,
        second_at=16,
        mode=mode,
        reverse=reverse,
        edits=[(cancel, peer, 0)],
        sales=[(14, sold, 1, 1, 1)],
    )
    book = data.order_bundle
    rows = []
    for r in book.recorded_reports:
        if r.report_id == 103:
            corrected = replace(r.operation.replacement, fees=((1, charge, 700),))
            r = replace(r, operation=replace(r.operation, replacement=corrected))
        rows.append(r)
    data = replace(data, order_bundle=replace(book, recorded_reports=tuple(rows)))
    # The two initial asks lock 4+3 of 10. A sale consumes its own lot
    # plus a one-unit base fee. Both debit the selling order hold.
    # Reports precede a same-instant cancel.
    blocked = charge > 3 and cancel >= 14
    if blocked:
        with pytest.raises(
            ValueError, match="invalidate an owned spot reduce-only"
        ) as caught:
            simulate(data)
        native = caught.value.quantbt_financial_partial
        for key in ("account.operations", "account.cash_postings"):
            assert all(row["operation_id"] != 24 for row in _native_rows(native, key))
    else:
        native = simulate(data).native
    assert native.order_execution.original_fill_count == 2
    assert native.order_execution.correction_count == 2 - blocked
    released = not blocked or cancel < 16
    held = 5 - (3 if peer == 12 else 4) * released
    quote = 2000 - (980 if blocked else 960) + 104 * (sold == 11)
    free = 10 - 2 - (0 if blocked else charge) - held
    assert wallet(native) == [
        (0, quote, 0),
        (1, free, held),
        (2, 50 + 120 * (sold == 12), 0),
    ]
