"""Funding and venue asset index changes while the same GTC crosses a risk tier."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, orders
from tests.liquidity_q12109.test_public_depth import fills
from tests.risk_q12107.test_venue_linear_admission import actual, root

from .test_fee_tier_working_cash import restore
from .test_modeled_immediate_match_frontier import _command, _event, _quote
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross


def tape(venue, side, start, index, horizon):
    events = (_event(503, 14, "fx", (1, 1000), reference=index, received=22),)
    return root(
        venue,
        (_command(10, 1, 0, side, 4, 100),),
        (_quote(1, 10, side, 2, 100),),
        cash=50000,
        lots=start * side,
        horizon=horizon,
        fee=False,
        events=tuple(e for e in events if e.available_at <= horizon),
    )


@pytest.mark.parametrize(
    "venue,start", [("binance", 2997), ("binance", 2998), ("binance", 2999), ("okx", 8)]
)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("index", ["0.98", "1.02"])
def test_asset_index_after_partial_fill_across_tier(venue, start, side, index):
    full = tape(venue, side, start, index, 30)
    qty = start + 2
    cash = 50000
    results = [_simulate(full)]
    if start in (2999, 8):
        results.append(restore(tape(venue, side, start, index, 15), full))
    for out in results:
        assert fills(out) == [(10, 100, 2)]
        (row,) = orders(out)
        assert row["working"] == 2
        assert balances(out)[0, 1][:2] == (cash, 0)
        risk = actual(out)
        assert risk["position_lots"] == [[0, side * qty]]
        fx = Decimal(index)
        assert risk["eligible_collateral"] == pytest.approx(
            float(cash * fx * (Decimal(".99") if venue == "binance" else 1))
        )
        v = risk["venue_components"]
        assert v["notional_usd"] == pytest.approx(float(qty * 100 * fx))
        if venue == "binance":
            rate, deduction = (
                (Decimal(".004"), 0) if qty <= 3000 else (Decimal(".005"), 300)
            )
            assert v["maintenance_rate"] == float(rate)
            assert risk["maintenance_margin"] == pytest.approx(
                float((qty * 100 * rate - deduction) * fx)
            )


@pytest.mark.parametrize("venue", ["binance", "okx"])
def test_venue_linear_rejects_implicit_funding_scope(venue):
    with pytest.raises(ValueError, match="venue linear margin requires"):
        root(
            venue,
            lots=5,
            events=(
                _event(501, 9, "funding_entitlement", (0, 0, 97), reference="100"),
            ),
        )


def funded(side, fix, gap, horizon):
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(
            502, 13, "funding_payment", (501,), rate="0.01", received=21, causes=(501,)
        ),
    )
    commands = (_command(10, 1, 0, side, 4, 100), _command(11, 15, 0, side, 1, 100))
    data = gross(
        tuple(c for c in commands if c.available_at <= horizon),
        (_quote(1, 10, side, 2, 100),),
        opening_lots=side * 10,
        horizon=horizon,
    ).financial
    # 10 starting lots, 4 promised, 1 competing. IM = 20 per lot.
    initial = 300 + side * 10 + gap
    return FinancialExecutionRequestV1(
        financial=replace(
            data,
            opening_balances=((0, 1, (initial, 0, 0, 0, 0, 0, 0)),),
            carry_bundle=CarryBundle(
                tuple(e for e in events if e.available_at <= horizon)
            ),
        )
    )


@pytest.mark.parametrize("fix", [9, 11])
@pytest.mark.parametrize("gap", [-3, -2, -1, 0, 1, 2, 3])
@pytest.mark.parametrize("side", [-1, 1])
def test_funding_before_receipt_changes_available_im_while_gtc_works(side, fix, gap):
    full = funded(side, fix, gap, 30)
    cash = 300 + gap - side * 2 * int(fix > 10)
    results = [_simulate(full)]
    if gap == 0 or cash == 300:
        results.append(restore(funded(side, fix, gap, 14), full))
    for out in results:
        assert fills(out) == [(10, 100, 2)]
        assert balances(out)[0, 1][:2] == (cash, 0)
        assert [(r["order_id"], r["working"]) for r in orders(out)] == [
            (10, 2),
            (11, int(cash >= 300)),
        ]
        assert out.nav == cash
