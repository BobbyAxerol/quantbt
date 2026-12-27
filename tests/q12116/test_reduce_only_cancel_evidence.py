"""Reduce-only cancellation reasons belong to the terminating order only."""

import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.event import REJECT_NONE, REJECT_REDUCE_ONLY_NO_POSITION
from quantbt.core.schema import OrderSide, OrderType, TimeInForce

from .test_chronological_input_funding_replacement import SYMBOL, endpoint, frame, place


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("tif", [TimeInForce.IOC, TimeInForce.GTC, TimeInForce.FOK])
@pytest.mark.parametrize("position", ["flat", "same", "opposite"])
def test_reduce_only_cancel_evidence(runtime, clock, side, tif, position):
    other = OrderSide.SELL if side == OrderSide.BUY else OrderSide.BUY
    tape = []
    expected = []
    if position != "flat":
        tape.append(place(1, "open", side if position == "same" else other))
        expected.append("open")
    tape.append(place(2, "reduce", side, tif=tif, reduce_only=True))
    if position == "opposite":
        expected.append("reduce")
    # Same session, later IOC expires untouched. No reason may leak into it.
    tape.append(
        place(
            3,
            "away",
            side,
            tif=TimeInForce.IOC,
            order_type=OrderType.LIMIT,
            price=90.0 if side == OrderSide.BUY else 110.0,
        )
    )
    out = endpoint(runtime, clock, use_funding=False).simulate(
        data=frame([100.0] * 5), symbols=[SYMBOL], order_commands=tuple(tape)
    )
    assert [f.order_id for f in out.fills] == expected
    assert out.equity.iloc[-1] == pytest.approx(
        10000 - len(expected) * 0.1, rel=0, abs=1e-9
    )
    commands = out.metadata["command_report"].set_index("order_id")
    events = out.metadata["chronology_lifecycle_v1"]
    cancels = events.loc[events["event_name"] == "cancel"]
    assert cancels["order_id"].tolist() == (
        ["away"] if position == "opposite" else ["reduce", "away"]
    )
    assert commands.loc["away", "reject_code"] == REJECT_NONE
    assert cancels.loc[cancels["order_id"] == "away", "reject_code"].tolist() == [
        REJECT_NONE
    ]
    if position == "opposite":
        assert commands.loc["reduce", "reject_code"] == REJECT_NONE
    else:
        assert commands.loc["reduce", "reject_code"] == REJECT_REDUCE_ONLY_NO_POSITION
        assert cancels.loc[cancels["order_id"] == "reduce", "reject_code"].tolist() == [
            REJECT_REDUCE_ONLY_NO_POSITION
        ]
