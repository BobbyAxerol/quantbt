"""An order-size floor cannot silently remove a leg from an atomic package."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import PackageExecutionKind, QuantBTEndpoint
from quantbt.core.arbitrage import build_arbitrage_order_plan
from tests.test_phase8_arbitrage_phase_c import PERP, QUARTERLY, _basis_spec

INDEX = pd.date_range("2025-01-01", periods=4, freq="h", tz="UTC")
CLOSES = {s: pd.Series(100.0, INDEX) for s in (PERP, QUARTERLY)}


def basis(multiplier, step=0.001, partial=False):
    spec = _basis_spec()
    policy = spec.execution_policy
    if partial:
        policy = replace(policy, kind=PackageExecutionKind.BEST_EFFORT, allow_partial_fill=True)
    hedge = replace(spec.legs[1], contract_size=multiplier, qty_step=step, min_qty=step)
    return replace(spec, legs=(spec.legs[0], hedge), execution_policy=policy)


def plan(spec, signals, floor):
    return build_arbitrage_order_plan(
        INDEX, spec, pd.Series(signals, INDEX), CLOSES, min_abs_delta=floor
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("partial", [False, True])
@pytest.mark.parametrize("multiplier", [100, 200, 400])
def test_contract_floor_applies_before_atomic_emission(side, partial, multiplier):
    result = plan(basis(multiplier, partial=partial), [0, side, side, 0], 0.5)
    if multiplier == 100:
        assert len(result.orders) == 4 and not result.rejections
    else:
        rejection, = result.rejections
        assert rejection.failed_legs == (QUARTERLY,)
        assert len(result.orders) == (2 if partial else 0)
        assert all(o.symbol == PERP for o in result.orders)
    assert not result.target_units.iloc[-1].any()


@pytest.mark.parametrize("side", [-1, 1])
def test_resize_rejection_preserves_hedge_until_flat(side):
    result = plan(basis(200), [0, 2 * side, 3 * side, 0], 0.5)
    assert result.target_units.values.tolist() == [
        [0, 0], [-200 * side, side], [-200 * side, side], [0, 0]
    ]
    rejection, = result.rejections
    assert rejection.timestamp == INDEX[2]
    assert rejection.failed_legs == (QUARTERLY,)
    assert [o.timestamp for o in result.orders] == [INDEX[1]] * 2 + [INDEX[3]] * 2


def test_signal_units_are_not_contracts():
    result = plan(basis(1), [0, 0.125, 0.25, 0], 0.5)
    assert result.target_units.values.tolist() == [[0, 0], [-12.5, 12.5], [-25, 25], [0, 0]]
    assert len(result.orders) == 6


@pytest.mark.parametrize("floor", [float("nan"), float("inf"), -1])
def test_nonfinite_or_negative_floor_rejected(floor):
    with pytest.raises(ValueError, match="min_abs_delta"):
        plan(basis(1), [0, 1, 1, 0], floor)


@pytest.mark.parametrize("side", [-1, 1])
def test_public_basis_never_opens_a_naked_leg_at_default_floor(side):
    endpoint = QuantBTEndpoint.arbitrage(
        arb_type="basis", spec=basis(1e14, step=1e-13),
        initial_capital=20000.0, leverage=10.0, use_funding=False,
    )
    data = {s: pd.DataFrame(dict(open=c, high=c, low=c, close=c, volume=1000.0)) for s, c in CLOSES.items()}
    result = endpoint.simulate(data=data, signal=pd.Series([0, side, side, 0], INDEX))
    assert result.metadata["fills_count"] == 0
    assert result.equity.iloc[-1] == 20000.0


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("target,threshold", [(1.1, 0.1), (0.25, 0.5)])
def test_rebalance_cannot_leave_an_uncloseable_or_unhedged_residual(side, target, threshold):
    # 1.1 - 1 equals the decimal threshold. Reducing 1 to .25 would
    # leave a target below the floor and prevent the following flat.
    result = plan(basis(100), [0, side, side * target, 0], threshold)
    assert result.target_units.values.tolist() == [
        [0, 0], [-100 * side, side], [-100 * side, side], [0, 0]
    ]
    assert len(result.orders) == 4
    rejection, = result.rejections
    assert rejection.timestamp == INDEX[2] and rejection.failed_legs == (QUARTERLY,)


@pytest.mark.parametrize("backend", ["native_event", "native_vectorized"])
@pytest.mark.parametrize("amount,accepted", [
    (1.0000000000009, False), (1.000000000001, False), (1.0000000000011, True),
])
def test_account_rechecks_decimal_delta_before_rotation(backend, amount, accepted):
    from tests.q12116.test_p0_atomic_limits import IDX, dynamic, run

    result = run(dynamic(), backend, hedge_ratios={
        "A": pd.Series([amount], IDX[2:3]),
        "B": pd.Series([-3.0], IDX[2:3]),
    })
    assert result.positions.Position_B.iloc[2] == (-3 if accepted else -2)
    assert result.equity.iloc[-1] == pytest.approx(999.1 if accepted else 999.2)
    report = result.metadata["package_rejection_report"]
    if accepted:
        assert report.empty
    else:
        assert report.timestamp.tolist() == [IDX[2]]
