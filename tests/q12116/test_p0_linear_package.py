"""Public linear packages. Independent signed contract, cash and rollback oracles."""

from math import nextafter
from dataclasses import replace
from decimal import Decimal
from itertools import permutations

import pandas as pd
import pytest

from quantbt import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    HedgePolicy,
    LinearPackageArbSpec,
    QuantBTEndpoint,
    SizingPolicy,
)

IDX = pd.date_range("2026-01-01 06:00", periods=5, freq="h", tz="UTC")
LEGS = (
    ArbitrageLeg("A", 1, contract_size=2, funding_enabled=True),
    ArbitrageLeg("B", -2),
    ArbitrageLeg("C", 3),
    ArbitrageLeg("D", -1),
)
PRICES = {"A": 100, "B": 50, "C": 20, "D": 40}
BACKENDS = ("native_event", "native_vectorized")


def package(legs=LEGS, **kwargs):
    return LinearPackageArbSpec(
        "custom",
        legs,
        HedgePolicy("signed_contracts"),
        kwargs.pop("sizing", SizingPolicy("target_base_qty", base_qty=1)),
        **kwargs,
    )


def run(
    spec,
    backend,
    signal=(0, 1, 1, 0, 0),
    prices=None,
    capital=1000.0,
    rate=0.0,
    slip=0.0,
    leverage=1.0,
    maintenance_ratio=0.05,
    **kwargs,
):
    prices = prices or {leg.symbol: PRICES[leg.symbol] for leg in spec.legs}
    closes = {s: pd.Series(v, index=IDX, dtype=float) for s, v in prices.items()}
    ep = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1",
        backend=backend,
        spec=spec,
        initial_capital=capital,
        leverage=leverage,
        maintenance_ratio=maintenance_ratio,
        fee_rate=0.001,
        use_funding=bool(rate),
        funding_rate=rate,
        slippage_bps=slip,
    )
    return ep.simulate(
        datetime_index=IDX, closes=closes, signal=pd.Series(signal, index=IDX), **kwargs
    )


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("reverse", (True, False))
def test_four_legs(backend, side, reverse):
    legs = LEGS[::-1] if reverse else LEGS
    p = dict(PRICES, A=[100, 100, 110, 110, 110], D=[40, 40, 30, 30, 30])
    r = run(package(legs), backend, signal=[0, side, side, 0, 0], prices=p, rate=0.01)
    # Gross 400 at entry, 410 at exit. Only A pays funding at 08Z on 220.
    assert r.equity.tolist() == pytest.approx(
        [1000, 999.6, 999.6 + side * 27.8, 999.19 + side * 27.8, 999.19 + side * 27.8]
    )
    for leg in legs:
        q = leg.ratio * side
        assert r.positions["Position_" + leg.symbol].tolist() == [0, q, q, 0, 0]
    assert r.metadata["spread_report"]["gross_notional"].tolist() == [0, 400, 410, 0, 0]
    assert r.metadata["package_pnl_report"]["pnl_residual"].abs().max() < 1e-8


@pytest.mark.parametrize("backend", BACKENDS)
def test_atomic_boundaries(backend):
    for capital in (400.39, nextafter(400.4, 0), 400.40):
        r = run(package(), backend, capital=capital)
        if capital < 400.40:
            assert not r.positions.to_numpy().any()
            assert r.equity.tolist() == [capital] * 5
        else:
            assert r.positions.Position_D.iloc[1] == -1
    for leg in (replace(LEGS[-1], min_qty=2), replace(LEGS[-1], tick_size=3)):
        r = run(package((*LEGS[:-1], leg)), backend)
        assert not r.positions.to_numpy().any()
        assert not r.metadata["package_rejection_report"].empty
        assert r.equity.tolist() == [1000.0] * 5


@pytest.mark.parametrize("backend", BACKENDS)
def test_delta_minimum_and_flat(backend):
    r = run(
        package((*LEGS[:-1], replace(LEGS[-1], min_qty=0.5))),
        backend,
        [0, 1, 1.25, 1.25, 0],
    )
    assert r.positions.Position_A.tolist() == [0, 1, 1, 1, 0]
    assert r.equity.iloc[-1] == pytest.approx(999.2)


@pytest.mark.parametrize("backend", BACKENDS)
def test_joint_grid_and_gap(backend):
    legs = tuple(replace(x, qty_step=0.25) for x in LEGS)
    spec = package(legs, sizing=SizingPolicy("target_gross_notional", notional=499))
    r = run(spec, backend, prices=dict(PRICES, D=[40, None, 40, 40, 40]))
    assert r.positions.Position_A.tolist() == [0, 0, 1, 0, 0]
    assert r.positions.Position_B.tolist() == [0, 0, -2, 0, 0]


def test_reject_unsupported():
    for extra in (
        dict(venue="other"),
        dict(quote_currency="USD"),
        dict(contract_type="spot"),
    ):
        with pytest.raises(ValueError):
            package((*LEGS[:-1], replace(LEGS[-1], **extra)))
    with pytest.raises(ValueError):
        package(execution_policy=ArbExecutionPolicy("sequential"))
    assert (
        QuantBTEndpoint.arbitrage_support_matrix()["LinearPackageArbSpec"][
            "account_profile"
        ]
        == "linear_package_v1"
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_reference_multiplier_and_frozen_ratio(backend):
    spec = package(
        LEGS[:2],
        sizing=SizingPolicy(
            "target_notional_to_base_qty", notional=200, reference_symbol="A"
        ),
    )
    ratio = pd.Series([-1.0, -3.0], index=IDX[[1, 2]])
    r = run(spec, backend, [0, 1, 1, -1, 0], hedge_ratios={"B": ratio})
    assert r.positions.Position_A.tolist() == [0, 1, 1, -1, 0]
    assert r.positions.Position_B.tolist() == [0, -1, -1, 3, 0]
    assert r.equity.iloc[-1] == pytest.approx(998.8)


@pytest.mark.parametrize("backend", BACKENDS)
def test_six_leg_trade_and_last_leg_failure(backend):
    legs = (*LEGS, ArbitrageLeg("E", 4), ArbitrageLeg("F", -5))
    prices = dict(PRICES, E=5, F=4)
    for minimum in (20, 20.01):
        spec = package((*legs[:-1], replace(legs[-1], min_notional=minimum)))
        r = run(spec, backend, prices=prices)
        if minimum > 20:
            assert not r.positions.to_numpy().any()
            assert r.equity.tolist() == [1000.0] * 5
        else:
            assert r.positions.iloc[1].tolist() == [1, -2, 3, -1, 4, -5]
            assert r.equity.iloc[-1] == pytest.approx(999.12)


@pytest.mark.parametrize("backend", BACKENDS)
def test_exact_maintenance_is_not_enough(backend):
    r = run(package(), backend, capital=20.4, leverage=100, maintenance_ratio=0.05)
    assert not r.positions.to_numpy().any()
    assert r.equity.tolist() == [20.4] * 5


@pytest.mark.parametrize("backend", BACKENDS)
def test_failed_then_smaller_target_reuses_full_cash(backend):
    r = run(package(), backend, signal=[0, 2, 1, 0, 0], capital=500)
    assert r.positions.Position_D.tolist() == [0, 0, -1, 0, 0]
    assert r.equity.tolist() == pytest.approx([500, 500, 499.6, 499.2, 499.2])


@pytest.mark.parametrize("backend", BACKENDS)
def test_package_liquidation_does_not_revive_target(backend):
    r = run(
        package(),
        backend,
        capital=50,
        leverage=10,
        maintenance_ratio=0.05,
        prices=dict(PRICES, A=[100, 100, 70, 100, 100]),
    )
    assert r.liquidated and r.liquidation_bar == 2
    assert not r.positions.iloc[2:].to_numpy().any()
    assert r.equity.iloc[-1] == 0


def test_invalid_hedge_tape():
    for ratios in (
        {"unknown": -1},
        {"B": 0},
        {"B": float("nan")},
        {"B": 1},
        {"B": pd.Series([1, 2], index=IDX[[1, 1]])},
    ):
        with pytest.raises(ValueError):
            run(package(LEGS[:2]), "native_event", hedge_ratios=ratios)


@pytest.mark.parametrize("backend", BACKENDS)
def test_atomic_reallocation_uses_released_margin(backend):
    for legs in (LEGS[:2], LEGS[:2][::-1]):
        r = run(
            package(legs),
            backend,
            signal=[0, 1, 2, 2, 0],
            capital=301,
            hedge_ratios={
                "A": pd.Series([0.625], index=IDX[2:3]),
                "B": pd.Series([-0.5], index=IDX[2:3]),
            },
        )
        assert r.positions.Position_A.tolist() == [0, 1, 1.25, 1.25, 0]
        assert r.positions.Position_B.tolist() == [0, -2, -1, -1, 0]
        assert r.equity.iloc[-1] == pytest.approx(300.3)


@pytest.mark.parametrize("backend", BACKENDS)
def test_bad_signal_never_flattens_book(backend):
    with pytest.raises(ValueError, match="signal"):
        run(package(), backend, signal=[0, 1, float("nan"), 1, 0])


@pytest.mark.parametrize("backend", BACKENDS)
def test_base_weight_converts_contracts(backend):
    r = run(replace(package(), hedge_policy=HedgePolicy("base_qty_equal")), backend)
    assert r.positions.Position_A.iloc[1] == 0.5
    assert r.equity.iloc[-1] == pytest.approx(999.4)


@pytest.mark.parametrize("backend", BACKENDS)
def test_rejected_ioc_cannot_revive_at_cheaper_mark(backend):
    r = run(
        package(), backend, capital=350, prices=dict(PRICES, A=[100, 100, 50, 50, 50])
    )
    assert not r.positions.to_numpy().any()
    assert r.equity.tolist() == [350] * 5


@pytest.mark.parametrize("backend", BACKENDS)
def test_ratio_report_tracks_filled_book(backend):
    r = run(package(), backend, hedge_ratios={"B": pd.Series([-3.0], index=IDX[2:3])})
    assert r.metadata["arbitrage_plan"].entry_ratios.B.iloc[2] == -2


@pytest.mark.parametrize("backend", BACKENDS)
def test_slippage_and_fee_override(backend):
    r = run(package((replace(LEGS[0], fee_rate=0.002), *LEGS[1:])), backend, slip=10)
    # Round trip on constant marks. Slippage 0.8 + fee 1.2.
    assert r.equity.iloc[-1] == pytest.approx(998)
    assert r.metadata["package_pnl_report"]["pnl_residual"].abs().max() < 1e-8


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("extra", [-0.05, 0.0, 0.05, 0.09, 0.15, 0.18, 0.20])
@pytest.mark.parametrize("future", [60, 110])
def test_flat_package_pays_exit_cost_even_when_it_crosses_zero(backend, extra, future):
    # Entry pays .20, then the spread loses 20. The two exit fees are .08
    # and .10. Neither the first nor the second leg can be stranded.
    spec = package((ArbitrageLeg("A", 1), ArbitrageLeg("B", -1)))
    result = run(
        spec, backend, prices={"A": [100, 100, 80, 80, future], "B": 100},
        capital=20.2 + extra, leverage=20, maintenance_ratio=0,
    )
    assert result.positions.Position_A.tolist() == [0, 1, 1, 0, 0]
    assert result.positions.Position_B.tolist() == [0, -1, -1, 0, 0]
    assert result.equity.iloc[2:].tolist() == pytest.approx([extra, extra - .18, extra - .18])
    assert result.metadata["package_rejection_report"].empty


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("price", [100003, 100004, 100005, 100007])
@pytest.mark.parametrize("remaining", [0.0, 0.5])
@pytest.mark.parametrize("short", [False, True])
def test_atomic_preflight_is_final_at_fee_boundary(backend, price, remaining, short):
    spec = package((ArbitrageLeg("A", 1), ArbitrageLeg("B", -1)))
    # Price falls on the exit bar. In thousandths of a cash unit, entry costs
    # 2 * price and the final fees equal the remaining equity before the cut.
    exit_fee = int((2 * price - 20000) * (1 - remaining))
    capital = (20000000 + 2 * price + exit_fee) / 1000
    if short:
        capital = nextafter(capital, 0.0)
    result = run(
        spec, backend, signal=[0, 1, 1, remaining, remaining],
        prices={"A": [price] * 3 + [price - 20000] * 2, "B": price},
        capital=capital, leverage=20, maintenance_ratio=0 if remaining else 0.0001,
    )
    expected = 1.0 if short else remaining
    assert result.positions.Position_A.tolist() == [0, 1, 1, expected, expected]
    assert result.positions.Position_B.tolist() == [0, -1, -1, -expected, -expected]
    assert len(result.metadata["package_rejection_report"]) == int(short)
    assert result.equity.iloc[-1] == pytest.approx(exit_fee / 1000 if short else 0, abs=1e-9)


@pytest.mark.parametrize("value", ["False", "0", 0, 1, None])
def test_package_funding_requires_explicit_boolean(value):
    with pytest.raises(ValueError, match="funding_enabled"):
        package((replace(LEGS[0], funding_enabled=value), *LEGS[1:]))


@pytest.mark.parametrize("field", [
    "ratio", "contract_size", "qty_step", "tick_size", "min_qty", "min_notional", "fee_rate",
])
def test_package_boolean_is_not_a_leg_amount(field):
    import numpy as np

    for value in (True, np.bool_(True)):
        with pytest.raises(ValueError, match=field):
            package((replace(LEGS[0], **{field: value}), *LEGS[1:]))


@pytest.mark.parametrize("sizing", [
    SizingPolicy("target_base_qty", base_qty=True),
    SizingPolicy("target_gross_notional", notional=True),
    SizingPolicy("target_notional_to_base_qty", notional=True, reference_symbol="A"),
])
def test_package_boolean_is_not_a_budget(sizing):
    with pytest.raises(ValueError, match="quantity or notional"):
        package(sizing=sizing)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("enabled", [True, False])
def test_package_zero_fee_independent_of_funding_flag(backend, enabled):
    legs = (replace(LEGS[0], funding_enabled=enabled, fee_rate=0.0), *LEGS[1:])
    result = run(package(legs), backend, rate=0.01)
    # A pays no fee. Other legs cost (100 + 60 + 40) * 0.001 each way.
    after_fixing = 999.8 - (2 if enabled else 0)
    assert result.equity.tolist() == pytest.approx(
        [1000, 999.8, after_fixing, after_fixing - 0.2, after_fixing - 0.2], abs=1e-10
    )


@pytest.mark.parametrize("field,value", [
    ("use_funding", "False"), ("fee_rate", True), ("fee", False),
    ("slippage_bps", True), ("initial_capital", True), ("maintenance_ratio", True),
    ("leverage", True), ("funding_rate", True), ("funding_rate", {"A": True}),
    ("funding_rate", pd.Series(False, index=IDX)),
    ("funding_rate", {"A": pd.Series([0, 0, True, 0, 0], index=IDX, dtype=object)}),
])
def test_package_controls_checked_before_coercion(field, value):
    with pytest.raises(ValueError, match=field):
        QuantBTEndpoint.arbitrage(arb_type="linear_package_v1", spec=package(), **{field: value})


@pytest.mark.parametrize("backend", BACKENDS)
def test_package_restored_flags_checked_before_matching(backend):
    import pickle

    previous = package()
    # Emulate trusted local state written before strict leg validation.
    object.__setattr__(previous, "legs",
                       (replace(LEGS[0], funding_enabled="False"), *LEGS[1:]))
    with pytest.raises(ValueError, match="funding_enabled"):
        run(pickle.loads(pickle.dumps(previous)), backend, rate=0.01)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("kind", ["scalar", "series", "mixed", "nullable"])
def test_dynamic_weight_cannot_turn_short_into_long(backend, kind):
    value = {
        "scalar": True,
        "series": pd.Series(True, index=IDX),
        "mixed": pd.Series([-2, True, -2, -2, -2], index=IDX, dtype=object),
        "nullable": pd.Series(True, index=IDX, dtype="boolean"),
    }[kind]
    with pytest.raises(ValueError, match="hedge_ratios"):
        run(package(), backend, hedge_ratios={"B": value})


@pytest.mark.parametrize("kind", [
    "settled", "settled_dict", "categorical", "fee", "scalar", "by_symbol", "leg", "sizing",
])
def test_package_nested_boolean_controls(kind):
    import numpy as np
    from quantbt.core.funding_clock import FundingEventRates

    rates = FundingEventRates(pd.Series([True], index=IDX[2:3], dtype=object))
    controls = {
        "settled": {"funding_rate": rates},
        "settled_dict": {"funding_rate": {"A": rates}},
        "categorical": {"funding_rate": pd.Series(pd.Categorical([0., True, True, 0., 0.]), index=IDX)},
        "fee": {"fee_rate": np.array(True)},
        "scalar": {"contract_size": True},
        "by_symbol": {"contract_size": {"A": np.bool_(True)}},
    }
    with pytest.raises(ValueError, match="funding_rate|fee_rate|contract_size|quantity"):
        if kind == "leg":
            package((replace(LEGS[0], fee_rate=np.array(True)), *LEGS[1:]))
        elif kind == "sizing":
            package(sizing=SizingPolicy("target_base_qty", base_qty=np.array(True)))
        else:
            QuantBTEndpoint.arbitrage(arb_type="linear_package_v1", spec=package(), **controls[kind])


@pytest.mark.parametrize("backend", BACKENDS)
def test_package_numeric_overrides_settle_once(backend):
    import numpy as np
    from quantbt.core.funding_clock import FundingEventRates

    ep = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1", spec=package(), backend=backend,
        initial_capital=1000, fee_rate=np.float64(0.001), contract_size={"A": np.int64(3)},
        use_funding=True, funding_rate={"A": FundingEventRates(pd.Series([0.01], index=IDX[2:3]))},
    )
    result = ep.simulate(
        datetime_index=IDX, closes={s: pd.Series(v, index=IDX, dtype=float) for s, v in PRICES.items()},
        signal=pd.Series([0, 1, 1, 0, 0], index=IDX),
        hedge_ratios={"B": pd.Series(-2, index=IDX, dtype="Int64")},
    )
    assert result.positions["Position_B"].tolist() == [0, -2, -2, 0, 0]
    # Gross 500 with multiplier 3. Funding 3 at 08Z and a fee of 0.5 each way.
    assert result.equity.tolist() == pytest.approx([1000, 999.5, 996.5, 996, 996], abs=1e-10)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("route", ["series", "frame", "column"])
@pytest.mark.parametrize("case", ["first", "last", "mask", "imaginary", "sparse"])
def test_package_close_authority_before_alignment(backend, route, case):
    prices = {s: pd.Series(float(v), index=IDX) for s, v in PRICES.items()}
    if case in ("first", "last"):
        other = pd.Series(1.0, index=IDX[1:2])
        pair = [other, prices["A"]]
        prices["A"] = pd.concat(pair if case == "first" else pair[::-1]).sort_index(kind="stable")
    elif case == "mask":
        prices["A"] = pd.Series(True, index=IDX)
    elif case == "imaginary":
        prices["A"] = prices["A"] + 2j
    else:
        prices["A"] = prices["A"].drop(IDX[1])
    inputs = {"closes": prices}
    if route != "series":
        frames = {s: v.to_frame("Close") for s, v in prices.items()}
        if route == "column":
            frames = {s: v.rename_axis("Timestamp").reset_index() for s, v in frames.items()}
        inputs = {"data": frames}
    ep = QuantBTEndpoint.arbitrage(
        arb_type="linear_package_v1", spec=package(), backend=backend,
        initial_capital=1000, leverage=1, fee_rate=0.001, slippage_bps=0, use_funding=False,
    )
    signal = pd.Series([0, 1, 1, 0, 0], index=IDX)
    if case == "sparse":
        result = ep.simulate(datetime_index=IDX, signal=signal, **inputs)
        assert result.positions.Position_A.tolist() == [0, 0, 1, 0, 0]
        assert result.equity.tolist() == pytest.approx([1000, 1000, 999.6, 999.2, 999.2])
    else:
        with pytest.raises(ValueError, match="unique|real numeric"):
            ep.simulate(datetime_index=IDX, signal=signal, **inputs)


@pytest.mark.parametrize("backend", BACKENDS)
def test_package_complex_direction_cannot_trade_its_real_component(backend):
    with pytest.raises(ValueError, match="real numeric"):
        run(package(), backend, signal=[0, 1+2j, 1+2j, 0, 0])


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("order", list(permutations(range(4))))
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("boundary", (-1, 0, 1))
def test_atomic_reversal_with_funding_at_initial_margin(backend, order, side, boundary):
    # Entry gross 400. At 08Z A pays on the old 200, then all legs reverse
    # to twice their size. Trading notional 1200, final IM 800.
    entry_fee = Decimal("0.4")
    bill = Decimal(2 * side)
    reversal_fee = Decimal("1.2")
    minimum = Decimal(800) + entry_fee + bill + reversal_fee
    cap = float(minimum)
    if boundary:
        cap = nextafter(cap, 0 if boundary < 0 else float("inf"))
    accepted = Decimal(str(cap)) >= minimum
    r = run(
        package(tuple(LEGS[i] for i in order)),
        backend,
        signal=(0, side, -2 * side, 0, 0),
        capital=cap,
        rate=0.01,
    )
    for leg in LEGS:
        q = side * leg.ratio
        assert r.positions["Position_" + leg.symbol].tolist() == [
            0,
            q,
            -2 * q if accepted else q,
            0,
            0,
        ]
    opened = Decimal(str(cap)) - entry_fee
    after = opened - bill - (reversal_fee if accepted else 0)
    flat = after - entry_fee * (2 if accepted else 1)
    assert r.equity.tolist() == pytest.approx(
        [cap, float(opened), float(after), float(flat), float(flat)], rel=0, abs=1e-12
    )
    assert r.metadata["package_rejection_report"].empty == accepted
    assert r.metadata["package_pnl_report"]["pnl_residual"].abs().max() < 1e-12
