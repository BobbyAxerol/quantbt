"""Against shared depth, an in-flight reduction can only spend remaining inventory."""

from dataclasses import replace
from itertools import groupby

import pytest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.liquidity_q12109.test_public_depth import book_event, request

from .test_manual_exit_before_maintenance import compare_restart, rows
from .test_modeled_immediate_match_frontier import _command, _fills
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_order_depth_cash_path import fee


def sweep(sign, first, tif, horizon=60):
    limit = 100 - sign
    demand = 4 - first if tif == "exact_fok" else 4
    cmds = (
        _command(10, 1, 0, -sign, first, limit, tif="ioc"),
        _command(
            11,
            2,
            0,
            -sign,
            demand,
            limit,
            tif="fok" if tif == "exact_fok" else tif,
            reduce_only=True,
        ),
        _command(12, 3, 0, -sign, 10, limit, tif="ioc"),
    )
    levels = (
        (sign, 100 + sign, 2),
        (sign, 100, 2),
        (sign, limit, 3),
        (-sign, 100 + 2 * sign, 4),
    )
    book = request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    f = gross(cmds, opening_lots=4 * sign, fees=(fee(1, 1),), horizon=horizon).financial
    return FinancialExecutionRequestV1(
        financial=replace(
            f, order_bundle=replace(f.order_bundle, liquidity_bundle=book)
        )
    )


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize(
    "first,tif",
    [(n, t) for n in range(1, 6) for t in ("ioc", "gtc", "fok")]
    + [(n, "exact_fok") for n in range(1, 4)],
)
@pytest.mark.parametrize("cut", [3, 4, 5])
def test_reduction_racing_with_multi_level_sweep(sign, first, tif, cut):
    full = sweep(sign, first, tif)
    out = _simulate(full)
    tape = [100 + sign] * 2 + [100] * 2 + [100 - sign] * 3
    second = 0 if tif == "fok" else max(0, 4 - first)
    expected = []
    for order, prices in enumerate(
        (tape[:first], tape[first : first + second], tape[first + second :]), 10
    ):
        for px, lots in groupby(prices):
            expected.append((order, 0, order - 7, -sign * len(list(lots)), str(px)))
    assert _fills(out) == expected
    assert out.native.order_execution.liquidity.counters[3] == 7
    assert [x["count"] for x in rows(out, "account.fees")] == [1] * len(expected)
    (pos,) = rows(out, "account.terminal_positions")
    assert (pos["lots"], pos["realized_native_count"]) == (-3 * sign, 2)
    (wallet,) = rows(out, "account.terminal_balances")
    cash = 20000 + 2 - len(expected)
    assert (wallet["available"], wallet["reserved"]) == (cash, 0)
    assert out.nav == cash - 3
    compare_restart(sweep(sign, first, tif, cut), full, out)
