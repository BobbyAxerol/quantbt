"""The stop, trigger state, and order aliases survive a rejected replacement."""

from dataclasses import replace
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderAction,
    OrderActivationPolicy,
    OrderType,
    TimeInForce,
)
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter as Session
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.preprocessor import PreparedMarketArrays
from .test_reopen_expiry import interrupted


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("waiting", [False, True])
def test_checkpoint_around_trigger_rejection_and_partial(clock, side, waiting):
    df, entry, stop = interrupted(side, OrderType.STOP_LIMIT)
    idx = df.index.as_unit("ns")
    px = df[["open"]].to_numpy()
    symbols = ("X",)
    market = PreparedMarketArrays(
        idx,
        symbols,
        px,
        px,
        px,
        np.zeros_like(px),
        np.zeros(len(idx), dtype=bool),
        "gtd-reopen",
    )
    capacity = CandleFillCapacityV1(tuple((float(v),) for v in (0, 5, 0, 0, 3, 5)))
    args = dict(
        idx=idx,
        symbols=symbols,
        market_arrays=market,
        opens_arr=px,
        volumes_arr=px * 10,
        constraints=QuantityConstraints(symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1),
        leverages=np.ones(1),
        fee_rates=np.zeros(1),
        initial_capital=1000.0,
        maintenance_ratio=0.0,
        slippage=0.0,
        use_funding=False,
        chronology=clock(
            tuple((idx - pd.Timedelta(hours=4)).asi8.tolist()),
            "OHLC",
            fill_capacity=capacity,
        ),
        retain_terminal_orders=True,
        bar_input_policy=BarInputPolicyV1(16, 32),
    )
    prior = replace(stop, order_id="first")
    active = replace(stop, action=OrderAction.REPLACE, target_order_id="first")
    stale = replace(
        stop,
        timestamp=idx[3],
        order_id="late",
        action=OrderAction.REPLACE,
        target_order_id="first",
        tif=TimeInForce.GTD,
        expires_at=idx[2],
    )
    if waiting:
        stale = replace(
            stale,
            parent_order_id="later",
            activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL,
        )
    schema = "test.reopen.v1"
    session = Session(**args)
    try:
        for i in range(6):
            if i == 1:
                session.schedule(i, (entry, prior, active))
            if i == 3:
                session.schedule(i, (stale,))
            session.process_bar(i)
            if i in (2, 3, 4):
                packet = session.checkpoint_bar_inputs(
                    caller_schema=schema, caller_state=bytes([i])
                )
                session.close()
                session, state = Session.restore_bar_inputs_checkpoint(
                    packet,
                    expected_sha256=sha256(packet).digest(),
                    caller_schema=schema,
                    **args,
                )
                assert state == bytes([i])
        session.finalize_bar_inputs()
        assert [(row.order_id, row.price) for row in session.fills] == [
            ("entry", 100),
            ("stop", 100 + side * 20),
            ("stop", 100 + side * 4),
        ]
        (reject,) = [e for e in session.events if e.event_name == "reject"]
        assert (
            reject.order_id,
            reject.target_order_id,
            reject.metadata["reject_code"],
        ) == ("late", "first", 16)
        assert session.pos_path[:, 0].tolist() == [
            0,
            5 * side,
            5 * side,
            5 * side,
            2 * side,
            0,
        ]
        assert session.equity_path[-1] == 1068
    finally:
        session.close()
