"""The retained-history audit on a real native owner: partial closeout, checkpoint, moved fees.

Entry: 2 at 100 on bar 3. The low of 80 cannot be covered by 30 of cash, and one lot leaves on each
of bars 4 and 5. Bar 4 sells one lot at 85 with a 1% closeout fee, 0.85, and pays 1 x 75 x 0.01
of funding at the close.
"""
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from quantbt import LiquidationCloseoutV2
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter
from quantbt.backends.native_bar_controller_history import validate_history
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.orders import OrderCommand
from quantbt.core.preprocessor import PreparedMarketArrays
from quantbt.core.schema import OrderSide, OrderType

from .test_native_window_closeout import _window

SCHEMA = "test.closeout.history.v1"


def arguments(start, capture):
    market, chronology = _window(True, 5)
    index = pd.to_datetime(market.timestamps_ns, utc=True)
    arrays = PreparedMarketArrays(index, market.symbols, market.closes, market.highs, market.lows,
                                  market.funding_rates, market.funding_event_mask, market.fingerprint)
    return dict(
        idx=index, symbols=market.symbols, market_arrays=arrays, opens_arr=market.opens, volumes_arr=market.volumes,
        constraints=QuantityConstraints(market.symbols, np.ones(1), np.zeros(1), np.zeros(1)),
        contract_sizes=np.ones(1), leverages=np.array([10.]), fee_rates=np.zeros(1), initial_capital=30.,
        maintenance_ratio=.1, slippage=0., use_funding=True, chronology=chronology,
        capture_executed_outcomes=capture, executed_outcome_currency="USD" if capture else None, start_bar=start,
        liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=.01), bar_input_policy=BarInputPolicyV1(16, 32))


def partial_closeout(start, capture):
    owner = RustReactiveSessionAdapter(**arguments(start, capture))
    for bar in range(start, 5):
        if bar == 3:
            owner.schedule(3, [OrderCommand(timestamp=owner.idx[3], symbol="X0", side=OrderSide.BUY,
                                            order_type=OrderType.MARKET, qty=2, order_id="entry")])
        owner.process_bar(bar)
    return owner


@pytest.mark.parametrize("capture", [True, False])
@pytest.mark.parametrize("start", [0, 2])
def test_partial_closeout_restores_the_same_audited_history(start, capture):
    owner = partial_closeout(start, capture)
    try:
        assert not owner.liquidated and [(f.qty, f.price, f.fee) for f in owner.fills] == [
            (2., 100., 0.), (1., 85., pytest.approx(.85))]
        entry, exit_ = 3 - start, 4 - start
        assert owner.fee_path[:exit_ + 1].tolist() == [0.] * exit_ + [pytest.approx(.85)]
        assert owner.funding_path[exit_] == pytest.approx(.75) and owner.pos_path[entry:exit_ + 1, 0].tolist() == [2., 1.]
        packet = owner.checkpoint_bar_inputs(caller_schema=SCHEMA, caller_state=b"state")
    finally:
        owner.close()
    restored, state = RustReactiveSessionAdapter.restore_bar_inputs_checkpoint(
        packet, expected_sha256=sha256(packet).digest(), caller_schema=SCHEMA, **arguments(start, capture))
    try:
        assert state == b"state"
        validate_history(restored)
        assert [(f.qty, f.price) for f in restored.fills] == [(2., 100.), (1., 85.)]
    finally:
        restored.close()


@pytest.mark.parametrize("start", [0, 2])
def test_moving_a_fee_to_another_bar_blocks_the_checkpoint(start):
    owner = partial_closeout(start, False)
    try:
        validate_history(owner)
        entry, exit_ = 3 - start, 4 - start
        owner.fee_path[entry] += .1
        owner.fee_path[exit_] -= .1
        assert owner.fee_path[:exit_ + 1].sum() == pytest.approx(.85)
        with pytest.raises((ValueError, AssertionError), match="fill/fee accounting bar"):
            owner.checkpoint_bar_inputs(caller_schema=SCHEMA, caller_state=b"state")
    finally:
        owner.close()
