"""A reversal may need a second book after closing the old direction exactly."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import AccountConfig, OrderAction, OrderCommand, OrderSide, TimeInForce
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1, PortfolioTargetV1
from .test_endpoint_target_equivalence import Q, V4, V5, contract, market
from .test_owned_amend_trigger_boundary import base
from .test_r3_b_chronology import FLAT, _market, _run

POLICY = OwnedProtectionV2(0.1, 0.1, adopt_inventory=True, allow_reversal=True)


def assert_book(out, expected, mark):
    assert [(f.signed_qty, f.price) for f in out.fills] == expected
    fee = sum(abs(n) * px / 256 for n, px in expected)
    assert out.fees.sum() == fee
    assert out.positions.iloc[-1, 0] == sum(n for n, _ in expected)
    assert (
        out.equity.iloc[-1] == 1000 + sum((mark - px) * n for n, px in expected) - fee
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [V4, V5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("clip", [4, 5, 6, 8])
@pytest.mark.parametrize("end", ["hold", "tp", "sl"])
def test_portfolio_reversal_keeps_the_new_target_across_zero(
    backend, clock, side, clip, end
):
    last = 100 + side * dict(hold=-3, tp=-12, sl=12)[end]
    idx, data = market([100, 100, 100, 100, 100, last, last])
    cap = CandleFillCapacityV1(tuple((float(n),) for n in (0, 5, clip, 0, 8, 8, 8)))
    spec = PortfolioConditionalV1(
        replace(contract(clock, idx), fill_capacity=cap), POLICY
    )
    out = Q.portfolio(
        backend="native_event",
        native_backend=backend,
        portfolio_execution=spec,
        account=AccountConfig(1000.0, leverage=2.0),
        fee_rate=1 / 256,
        slippage_bps=0.0,
        qty_step=1.0,
        use_funding=False,
        report_level="audit",
    ).simulate(
        data=data,
        positions=pd.DataFrame({"ETH": [5 * side] + [-3 * side] * 6}, index=idx),
        symbols=["ETH"],
    )
    expected = [(5 * side, 100), (-clip * side, 100)]
    if clip != 8:
        expected.append((-(8 - clip) * side, 100))
    if end != "hold":
        expected.append((3 * side, last))
    assert_book(out, expected, last)
    assert list(out.positions.iloc[:5, 0]) == [
        0,
        5 * side,
        (5 - clip) * side,
        (5 - clip) * side,
        -3 * side,
    ]
    if end != "hold":
        assert out.fills[-1].metadata["owned_protection_role"] == end


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("stop", [False, True])
@pytest.mark.parametrize(
    "decision", ["keep", "cancel", "new_target", "ioc", "same_group"]
)
def test_only_authorized_new_group_leaves_survive_a_flat_print(
    backend, version, side, stop, decision
):
    gap = 100 - 12 * side if stop else 100
    frame = _market(FLAT, FLAT, (gap,) * 4, FLAT, FLAT, FLAT, (100 - 4 * side,) * 4)
    first = replace(base(frame, side), owned_protection=POLICY)
    reverse = replace(
        first,
        order_id="rev",
        timestamp=frame.index[3],
        group_id="grid" if decision == "same_group" else "next",
        side=OrderSide.SELL if side > 0 else OrderSide.BUY,
        qty=8,
        tif=TimeInForce.IOC if decision == "ioc" else TimeInForce.GTC,
    )
    orders = [first, reverse]
    if decision == "cancel":
        orders.append(
            OrderCommand(
                timestamp=frame.index[4],
                symbol="X",
                action=OrderAction.CANCEL,
                target_order_id="rev",
                strategy_id="alpha",
            )
        )
    if decision == "new_target":
        orders.append(
            replace(
                first,
                timestamp=frame.index[4],
                order_id="updated",
                group_id="again",
                portfolio_target=PortfolioTargetV1(2 * side),
            )
        )
    out = _run(
        frame, orders, version, backend, fee=1 / 256, capacity=(0, 5, 2, 5, 0, 8, 8)
    )
    expected = [(5 * side, 100)]
    if stop:
        expected.extend([(-2 * side, gap), (-3 * side, 100)])
    else:
        expected.append((-5 * side, 100))
    if stop and version == 5 and decision != "same_group":
        expected.append((-2 * side, 100))
        if decision == "new_target":
            expected.append((4 * side, 100))
        if decision == "keep":
            expected.append((-6 * side, 100))
    elif decision == "new_target":
        expected.append((2 * side, 100))
    if decision == "keep" and not stop:
        expected.append((-3 * side, 100))
    assert_book(out, expected, 100 - 4 * side)
    if decision == "cancel" and not stop:
        assert (
            "reject"
            not in out.metadata["chronology_lifecycle_v1"]["event_name"].tolist()
        )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("expiry", [4, 6])
@pytest.mark.parametrize("drift", [-1, 1])
def test_gtd_reversal_respects_expiry_and_rebases_on_new_fill_only(
    backend, version, side, expiry, drift
):
    # Both old barriers are crossed during the wait. The next position
    # must use 104/96 as its basis, never 100 or either empty-book wick.
    px = 100 + 4 * side * drift
    last = px - 11 * side
    frame = _market(
        FLAT, FLAT, FLAT, (100, 130, 70, 100), FLAT, (px,) * 4, (last,) * 4, FLAT
    )
    first = replace(base(frame, side), owned_protection=POLICY)
    reverse = replace(
        first,
        order_id="rev",
        timestamp=frame.index[2],
        group_id="next",
        side=OrderSide.SELL if side > 0 else OrderSide.BUY,
        qty=8,
        tif=TimeInForce.GTD,
        expires_at=frame.index[expiry],
    )
    out = _run(
        frame,
        [first, reverse],
        version,
        backend,
        fee=1 / 256,
        capacity=(0, 5, 5, 0, 0, 3, 8, 8),
    )
    expected = [(5 * side, 100), (-5 * side, 100)]
    if expiry == 6:
        expected.extend([(-3 * side, px), (3 * side, last)])
    assert_book(out, expected, 100)
    if expiry == 4:
        states = out.metadata["chronological_command_outcomes_v1"].set_index("order_id")
        assert states.loc["rev", "lifecycle_order_status"] == "EXPIRED"
