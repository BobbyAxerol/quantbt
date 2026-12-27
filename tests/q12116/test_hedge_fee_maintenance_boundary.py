from dataclasses import replace
from decimal import Decimal

import pytest

from tests.q12116.test_hedge_funding_liquidation import (
    _ledger,
    _maintenance_case,
    _risk,
    _rows,
    run_hedge,
)


@pytest.mark.parametrize("credit", [1059, 1060, 1061])
@pytest.mark.parametrize("feedback", [0, 8])
def test_long_maker_fee_changes_gross_call(credit, feedback):
    request = _maintenance_case("long", -1, 65, 60, feedback=feedback)
    financial = request.financial
    bundle = financial.order_bundle
    (instrument,) = bundle.instruments
    long_entry, *rest = bundle.opportunities
    # Only the long entry is maker. No funding in this tape.
    rebate = replace(
        instrument.maker_fees[0], rate=str(-Decimal(credit) / 100_000), minimum_count=0
    )
    bundle = replace(
        bundle,
        opportunities=(replace(long_entry, role="maker"), *rest),
        instruments=(replace(instrument, maker_fees=(rebate,)),),
    )
    out = run_hedge(replace(request, financial=replace(financial, order_bundle=bundle)))
    cash, pos = _ledger(out)
    # Generic gross profile breaches strictly below 960 minor, distinct from venue-specific profiles.
    # The mark at 60 gives -100 combined UPL. Before the call,
    # cash is 100 plus the maker credit less the short entry fee of 1.
    breached = credit - 100 < 960
    # Selling two at 65 realizes -70 plus one fee of 1.
    amount = 10_000 + credit - 100 - (7_100 if breached else 0)
    assert cash == (amount, 0, 0, 0)
    assert pos["long"][0] == (8 if breached else 10)
    assert pos["short"] == (-6, 110.0, 0)
    assert [r["count"] for r in _rows(out, "account.fees")] == [-credit, 100] + (
        [100] if breached else []
    )
    gross = 60 * (pos["long"][0] + 6)
    expected = (amount - 4000 * pos["long"][0] + 30000) / 100
    assert _risk(out) == pytest.approx((expected, gross, gross * 0.05, gross * 0.01, 0))
