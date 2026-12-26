"""Different matching symbols may share one physical position and entry basis."""

from dataclasses import replace

import pytest

from tests.q12116.test_addition_funds_working_close import CASH, build, seen
from tests.q12116.test_hedge_order_lifecycle import run_hedge


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("cash", [18, 19, 21, 22, 30])
@pytest.mark.parametrize("split", [(4,), (2, 2), (1, 1, 1, 1)])
def test_addition_on_alias_funds_existing_close(side, cash, split):
    request = build(side, cash, split=split)
    book = request.financial.order_bundle
    instrument, = book.instruments
    close, add = book.scheduled_commands
    book = replace(
        book,
        instruments=(instrument, replace(instrument, symbol=1)),
        scheduled_commands=(close, replace(add, command=replace(add.command, symbol=1))),
        opportunities=tuple(replace(q, symbol=1) for q in book.opportunities[:6]) + book.opportunities[6:],
    )
    result = seen(run_hedge(replace(request, financial=replace(request.financial, order_bundle=book))))
    # Six additions cost 18. Four potential single-lot closes must each
    # cover a fee of three on a gain of two, regardless of later liquidity.
    funded = cash >= 22
    assert result == {
        "refused": None if funded else CASH,
        "added": 6 if funded else 0,
        "closed": list(split),
        "cash": cash - 18 * funded + (8 if funded else 12) - 3 * len(split),
    }
