"""F1: a target exactly on the lot grid must fill. Fee by hand: two legs of qty*100*0.001."""

import pandas as pd
import pytest
from quantbt import (
    ArbitrageLeg,
    HedgePolicy,
    LinearPackageArbSpec,
    QuantBTEndpoint,
    SizingPolicy,
)
from .test_p0_linear_package import BACKENDS, IDX, PRICES, package, run


@pytest.mark.parametrize("backend", ("native_event", "native_vectorized"))
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize(
    "qty,step", ((16.3, 0.1), (16.4, 0.1), (33.73, 0.01), (16.002, 0.001))
)
def test_on_grid_quantity_fills(backend, side, qty, step):
    idx = pd.date_range("2026-01-01 01:00", periods=3, freq="h", tz="UTC")
    legs = tuple(ArbitrageLeg(s, r, qty_step=step) for s, r in (("A", 1), ("B", -1)))
    r = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1",
        backend=backend,
        initial_capital=1e6,
        leverage=1,
        maintenance_ratio=0.05,
        fee_rate=0.001,
        slippage_bps=0,
        spec=LinearPackageArbSpec(
            "f1",
            legs,
            HedgePolicy("signed_contracts"),
            SizingPolicy("target_base_qty", base_qty=qty),
        ),
    ).simulate(
        datetime_index=idx,
        closes={s: pd.Series(100.0, index=idx) for s in "AB"},
        signal=pd.Series([0, side, side], index=idx),
    )
    assert list(r.positions[["Position_A", "Position_B"]].iloc[-1]) == [
        side * qty,
        -side * qty,
    ]
    assert r.equity.iloc[-1] == pytest.approx(
        1e6 - 2 * qty * 100 * 0.001, abs=1e-9
    )  # two legs, 0.1% each


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("scale", [1, 10**12, 10**13])
def test_signal_rescaling_preserves_contracts(backend, scale):
    spec = package(sizing=SizingPolicy("target_base_qty", base_qty=scale))
    result = run(spec, backend, signal=[v / scale for v in (0, 1, 2, 1, 0)])
    assert result.positions.Position_A.tolist() == [0, 1, 2, 1, 0]
    assert result.equity.iloc[-1] == pytest.approx(998.4)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("later", [-2, -4])
def test_missing_close_cannot_rewrite_decided_ratio(backend, later):
    ratios = {"B": pd.Series([-1.0, later], index=IDX[1:3])}
    result = run(
        package(),
        backend,
        prices=dict(PRICES, D=[40, None, 40, 40, 40]),
        hedge_ratios=ratios,
    )
    assert result.positions.Position_B.tolist() == [0, 0, -1, 0, 0]
    assert result.metadata["arbitrage_plan"].entry_ratios.B.iloc[2] == -1


@pytest.mark.parametrize(
    "qty,step", [(16.2, 0.1), (33.73, 0.01), (16.002, 0.001), (0.3, 0.1)]
)
def test_public_grid_floor_never_adds_a_lot(qty, step):
    from math import nextafter
    from decimal import Decimal
    from quantbt import round_down_to_step

    assert round_down_to_step(qty, step) == qty
    previous = float(Decimal(str(qty)) - Decimal(str(step)))
    assert round_down_to_step(nextafter(qty, 0), step) == previous
