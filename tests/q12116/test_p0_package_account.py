"""F3: post-cost equity exactly at maintenance after a non-dyadic PnL. F2: a liquidated account has no later ledger."""

import pandas as pd
import pytest
from quantbt import (
    ArbitrageLeg,
    HedgePolicy,
    LinearPackageArbSpec,
    QuantBTEndpoint,
    SizingPolicy,
)

B = pytest.mark.parametrize("backend", ("native_event", "native_vectorized"))


def run(backend, a, signal, capital, leverage, fee):
    idx = pd.date_range("2026-01-01 06:00", periods=len(a), freq="h", tz="UTC")
    spec = LinearPackageArbSpec(
        "x",
        (ArbitrageLeg("A", 1), ArbitrageLeg("B", -1)),
        HedgePolicy("signed_contracts"),
        SizingPolicy("target_base_qty", base_qty=1),
    )
    return QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1",
        backend=backend,
        spec=spec,
        initial_capital=capital,
        leverage=leverage,
        maintenance_ratio=0.05,
        fee_rate=fee,
        slippage_bps=0,
    ).simulate(
        datetime_index=idx,
        closes=dict(
            A=pd.Series(a, index=idx, dtype=float), B=pd.Series(100.0, index=idx)
        ),
        signal=pd.Series(signal, index=idx),
    ), idx


@B
@pytest.mark.parametrize("extra,qty,final", ((0, 1, 20.1697), (0.01, 2, 19.98)))
def test_maintenance_boundary_after_pnl(backend, extra, qty, final):
    # 20.6697 - 0.2 fee - 0.3 PnL = 20.1697. Doubling costs 0.1997, leaving 19.97 = 5% * 2 * 199.7: refused, one cent more: filled.
    r, _ = run(
        backend,
        [100, 100, 99.7, 99.7, 99.7],
        [0, 1, 1, 2, 2],
        20.6697 + extra,
        100,
        0.001,
    )
    assert (
        not r.liquidated
        and r.positions.Position_A.iloc[-1] == qty
        and r.equity.iloc[-1] == pytest.approx(final, abs=1e-9)
    )


@B
def test_initial_margin_boundary_after_pnl(backend):
    # 400.5001 - 0.2 + 0.1 - 0.2001 = 400.2 = 2 * (100.1 + 100): equality is enough.
    r, _ = run(
        backend, [100, 100, 100.1, 100.1, 100.1], [0, 1, 1, 2, 2], 400.5001, 1, 0.001
    )
    assert r.positions.Position_A.iloc[-1] == 2 and r.equity.iloc[-1] == pytest.approx(
        400.2, abs=1e-9
    )


@B
def test_liquidated_account_has_no_later_orders_or_rejections(backend):
    r, idx = run(
        backend, [100, 100, 10, 100, 100, 100], [0, 1, 1, -1, 50, 0], 24.0, 50, 0.001
    )
    assert r.liquidated and r.liquidation_bar == 2 and (r.equity.iloc[2:] == 0).all()
    # native_vectorized keeps its order rows in the plan, so its ledger is empty
    assert {o.timestamp for o in r.orders} <= {idx[1]} and r.metadata[
        "package_rejection_report"
    ].empty
    plan = r.metadata["arbitrage_plan"]
    assert {o.timestamp for o in plan.orders} == {idx[1]}
    assert not plan.rejections
    assert not plan.target_units.iloc[2:].to_numpy().any()
    if backend == "native_event":
        assert len(r.metadata["order_report"]) == len(r.orders) == 2


@B
@pytest.mark.parametrize("side,capital,expected", [(1, 300.3, 1), (-1, 300.29, 0)])
def test_mark_margin_with_asymmetric_slippage(backend, side, capital, expected):
    from .test_p0_linear_package import package, LEGS, IDX

    spec = package((LEGS[0], ArbitrageLeg("B", -1)))
    result = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1",
        backend=backend,
        spec=spec,
        initial_capital=capital,
        leverage=1,
        fee_rate=0,
        slippage_bps=10,
        use_funding=False,
        maintenance_ratio=0.05,
    ).simulate(
        datetime_index=IDX,
        closes={s: pd.Series(100.0, index=IDX) for s in "AB"},
        signal=pd.Series([0, side, side, side, side], index=IDX),
    )
    # Mark IM 300, slippage 0.3. Changing sides must not alter required equity.
    assert result.positions.Position_A.iloc[1] == expected
