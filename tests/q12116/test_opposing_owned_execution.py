"""One NET instrument. Offsetting a peer is not a new protected position."""

from dataclasses import replace
from fractions import Fraction

import pandas as pd
import pytest

from quantbt import OrderSide, TimeInForce
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.portfolio_conditional import PortfolioTargetV1
from .test_owned_amend_trigger_boundary import base
from .test_r3_b_chronology import FLAT, _command, _market, _run
from .test_target_flat_bridge import POLICY


def reconcile(out, expected, books):
    assert [
        (f.metadata["strategy_id"], f.signed_qty, f.price) for f in out.fills
    ] == expected
    inv = out.metadata["strategy_inventory_v1"]
    actual = {r["strategy_id"]: r for r in inv["rows"]}
    assert actual.keys() == books.keys()
    total = Fraction()
    for owner, (lots, gross, funding) in books.items():
        fees = sum(
            Fraction(abs(q) * price, 256) for who, q, price in expected if who == owner
        )
        net = gross - funding - fees
        row = actual[owner]
        assert (row["quantity"], row["fees"], row["funding"], row["net_pnl"]) == (
            lots,
            fees,
            funding,
            net,
        )
        assert row["realized_pnl"] + row["unrealized_pnl"] == gross
        total += net
    assert inv["total_net_pnl"] == total
    assert out.equity.iloc[-1] == 1000 + total
    assert out.positions.iloc[-1, 0] == sum(q for _, q, _ in expected)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("clip", [1, 4, 5, 6, 8, 13])
@pytest.mark.parametrize("mode", ["fixed", "units", "notional"])
@pytest.mark.parametrize("exit_move", [-12, 4, 12])
def test_offsetting_print_is_not_an_owned_entry(
    backend, version, side, clip, mode, exit_move
):
    mark = 100 + exit_move * side
    frame = _market(FLAT, FLAT, FLAT, FLAT, (mark,) * 4, (mark,) * 4)
    a = replace(base(frame, side), owned_protection=POLICY)
    target = (
        None
        if mode == "fixed"
        else PortfolioTargetV1((-8 if mode == "units" else -800) * side, mode)
    )
    b = replace(
        base(frame, -side),
        strategy_id="beta",
        order_id="b",
        timestamp=frame.index[2],
        qty=8,
        portfolio_target=target,
        owned_protection=POLICY,
    )
    out = _run(
        frame, [a, b], version, backend, fee=1 / 256, capacity=(0, 5, clip, 16, 16, 16)
    )
    # A fixed order sells eight. A target of short eight must cross five
    # opposing lots first. Splitting the same price cannot change either.
    opened = 3 if mode == "fixed" else 8
    size = opened + 5
    parts = [min(clip, size), max(0, size - clip)]
    expected = [("alpha", 5 * side, 100)] + [
        ("beta", -n * side, 100) for n in parts if n
    ]
    closing = abs(exit_move) > 10
    if closing:
        expected.append(("beta", opened * side, mark))
    reconcile(
        out,
        expected,
        {
            "alpha": (0, 0, 0),
            "beta": (0 if closing else -side * opened, -opened * exit_move, 0),
        },
    )
    events = out.metadata["chronology_lifecycle_v1"]
    assert not ((events.bar < 4) & (events.event_name == "trigger")).any()
    if closing:
        assert out.fills[-1].metadata["owned_protection_role"] == (
            "tp" if exit_move < 0 else "sl"
        )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("qty", [2, 5])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.GTC])
def test_completed_offset_never_arms_a_phantom_stop(backend, version, side, qty, tif):
    frame = _market(FLAT, FLAT, FLAT, (100, 130, 70, 100), FLAT)
    a = _command(
        frame,
        1,
        "a",
        strategy_id="alpha",
        qty=5,
        side=OrderSide.BUY if side > 0 else OrderSide.SELL,
    )
    b = replace(
        base(frame, -side),
        strategy_id="beta",
        timestamp=frame.index[2],
        qty=qty if tif == TimeInForce.GTC else 8,
        tif=tif,
    )
    out = _run(
        frame, [a, b], version, backend, fee=1 / 256, capacity=(0, 5, qty, 10, 10)
    )
    reconcile(
        out,
        [("alpha", 5 * side, 100), ("beta", -side * qty, 100)],
        {"alpha": ((5 - qty) * side, 0, 0), "beta": (0, 0, 0)},
    )
    events = out.metadata["chronology_lifecycle_v1"]
    assert not events.event_name.isin(["activate", "trigger"]).any()


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("offset", [2, 4, 5, 7, 9])
@pytest.mark.parametrize("rate", [1, -1])
def test_command_owner_pays_fee_while_consumed_owner_gets_realization(
    backend, version, side, offset, rate
):
    # Deliberately put z before a. The seller consumes its own lots first.
    p = 100 + side * 4
    end = 100 + side * 8
    frame = _market(FLAT, FLAT, (p,) * 4, (end,) * 4, (end,) * 4)
    frame.index += pd.Timedelta(hours=4)
    same, opp = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    orders = [
        _command(frame, i, key, qty=n, side=s, strategy_id=who)
        for i, key, n, s, who in [
            (1, "z", 4, same, "z"),
            (2, "a", 3, same, "a"),
            (3, "reverse", offset, opp, "a"),
        ]
    ]
    out = _run(
        frame,
        orders,
        version,
        backend,
        fee=1 / 256,
        funding=FundingEventRates(pd.Series(rate / 128, index=frame.index[3:4])),
    )
    z = max(0, 4 - max(offset - 3, 0))
    a = 7 - offset - z
    cost = Fraction(end * rate * side, 128)
    reconcile(
        out,
        [("z", 4 * side, 100), ("a", 3 * side, p), ("a", -offset * side, end)],
        {
            "z": (z * side, 32, cost * (z if version == 4 else 4)),
            "a": (a * side, 12, cost * (a if version == 4 else 3)),
        },
    )
