"""Reduce-only guards exposure, but the close still needs a funded price witness."""

from dataclasses import replace

import pytest

from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import _simulate, gross


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("style", ("market", "limit"))
@pytest.mark.parametrize("adverse", (24, 25, 26, 40))
@pytest.mark.parametrize("favorable", (2, 40))
def test_close_band_witness(side, style, adverse, favorable):
    lots, entry, cash = 800, 100, 20_000
    price = entry - side
    lo = entry - (adverse if side > 0 else favorable)
    hi = entry + (adverse if side < 0 else favorable)
    close = _command(10, 1, 0, -side, lots, price, reduce_only=True)
    child = replace(close.command, style=style, price_ticks=price if style == "limit" else None, tif="gtc")
    request = gross(
        (replace(close, command=child),),
        (_quote(1, 6, -side, lots, price),),
        opening_lots=lots * side,
    )
    book = request.financial.order_bundle
    instrument, = book.instruments
    bounds = replace(instrument, lower_price_ticks=lo, upper_price_ticks=hi)
    financial = replace(request.financial, order_bundle=replace(book, instruments=(bounds,)))
    result = _simulate(replace(request, financial=financial))
    positions = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    quote, = [row for row in balances if row["currency"] == 1]
    refused = style == "market" and lots * adverse > cash
    reasons = result.native.order_execution.report_reasons
    assert ("INSUFFICIENT_NATIVE_CURRENCY" in reasons) == refused
    assert [row["lots"] for row in positions if row["lots"]] == ([lots * side] if refused else [])
    assert quote["available"] == (cash if refused else cash - lots)
