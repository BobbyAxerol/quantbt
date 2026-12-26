"""A failed projection onto the common grid must not generate exits."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import HedgePolicy, HedgePolicyKind, PackageExecutionKind
from quantbt.core.arbitrage import build_arbitrage_order_plan
from tests.test_phase8_arbitrage_phase_c import PERP, QUARTERLY, _basis_spec


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("kind", [PackageExecutionKind.ATOMIC_ALL_OR_NONE, PackageExecutionKind.BEST_EFFORT])
@pytest.mark.parametrize("beta", [1.234567, 0.9371284650172938])
def test_unaffordable_common_lot_preserves_inventory_until_flat(side, kind, beta):
    index = pd.date_range("2024-01-01", periods=5, freq="8h", tz="UTC")
    base = _basis_spec()
    spec = replace(
        base,
        execution_policy=replace(
            base.execution_policy, kind=kind, allow_partial_fill=kind is PackageExecutionKind.BEST_EFFORT
        ),
        hedge_policy=HedgePolicy(kind=HedgePolicyKind.DELTA_NEUTRAL, freeze_on_entry=False),
    )
    plan = build_arbitrage_order_plan(
        datetime_index=index,
        spec=spec,
        signal=pd.Series([0, side, side, 2 * side, 0], index=index, dtype=float),
        closes={PERP: pd.Series(100.0, index), QUARTERLY: pd.Series(50.0, index)},
        hedge_ratios={PERP: pd.Series(-1.0, index), QUARTERLY: pd.Series([1.0] * 3 + [beta] * 2, index)},
    )
    held = [-100 * side, 100 * side]
    flat = [0, 0]
    assert plan.target_units[[PERP, QUARTERLY]].values.tolist() == [flat, held, held, held, flat]
    assert [order.timestamp for order in plan.orders] == [index[1]] * 2 + [index[4]] * 2
    rejection, = plan.rejections
    assert rejection.timestamp == index[3]
    assert rejection.reason == "precision_or_min_notional"
    assert set(rejection.failed_legs) == {PERP, QUARTERLY}
    for detail in rejection.metadata["details"].values():
        assert detail == {"below_package_quantum": 0.0}
