from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    ArbitrageSpec,
    BasisArbitrageSpec,
    ContractType,
    HedgePolicy,
    HedgePolicyKind,
    NativeEventBackend,
    NativeEventConfig,
    NativeVectorizedBackend,
    NativeVectorizedConfig,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    SpotPerpCashCarrySpec,
    StatArbPairSpec,
    build_arbitrage_order_plan,
)
from quantbt.core.schema import AccountConfig, ExecutionConfig


PERP = "BTCUSDT-PERP.BINANCE"
QUARTERLY = "BTCUSDT-QUARTERLY.BINANCE"


def _idx(periods=5, *, tz="UTC"):
    return pd.date_range("2024-01-01", periods=periods, freq="8h", tz=tz)


def _basis_spec(*, notional=10_000.0, fee_rate=0.0, qty_step=0.001, contract_size=1.0, execution_policy=None):
    return BasisArbitrageSpec(
        arb_id="BTC_BASIS_GOLDEN",
        legs=(
            ArbitrageLeg(
                symbol=PERP,
                ratio=-1.0,
                role="perp",
                contract_type=ContractType.LINEAR,
                contract_size=contract_size,
                qty_step=qty_step,
                min_qty=qty_step,
                min_notional=10.0,
                fee_rate=fee_rate,
                funding_enabled=True,
            ),
            ArbitrageLeg(
                symbol=QUARTERLY,
                ratio=1.0,
                role="quarterly",
                contract_type=ContractType.LINEAR,
                contract_size=contract_size,
                qty_step=qty_step,
                min_qty=qty_step,
                min_notional=10.0,
                fee_rate=fee_rate,
                funding_enabled=False,
            ),
        ),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(
            SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY,
            notional=notional,
            reference_symbol=PERP,
        ),
        execution_policy=execution_policy or ArbExecutionPolicy(kind=PackageExecutionKind.ATOMIC_ALL_OR_NONE),
    )


def _basis_closes(idx):
    return {
        PERP: pd.Series([100.0, 100.0, 105.0, 103.0, 103.0][: len(idx)], index=idx),
        QUARTERLY: pd.Series([102.0, 102.0, 104.0, 101.0, 101.0][: len(idx)], index=idx),
    }


def _basis_signal(idx):
    values = [0.0, 1.0, 1.0, 0.0, -1.0][: len(idx)]
    return pd.Series(values, index=idx)


def _event(initial_capital=50_000.0, leverage=10.0, slippage_bps=0.0, use_funding=True):
    return NativeEventBackend(
        NativeEventConfig(
            account=AccountConfig(initial_capital=initial_capital, leverage=leverage),
            execution=ExecutionConfig(slippage_bps=slippage_bps),
            fee_rate=0.0,
            use_funding=use_funding,
        )
    )


def _vectorized(initial_capital=50_000.0, leverage=10.0, slippage_bps=0.0, use_funding=True):
    return NativeVectorizedBackend(
        NativeVectorizedConfig(
            account=AccountConfig(initial_capital=initial_capital, leverage=leverage),
            execution=ExecutionConfig(slippage_bps=slippage_bps),
            fee_rate=0.0,
            use_funding=use_funding,
        )
    )


def test_phase_h_basis_fee_slippage_and_package_pnl_residual_are_exact():
    idx = _idx(4)
    spec = _basis_spec(fee_rate=0.001)
    result = _event(slippage_bps=100.0, use_funding=False).run_basis_arbitrage(
        datetime_index=idx,
        spec=spec,
        signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx),
        closes=_basis_closes(idx),
    )

    fills = result.fills
    assert fills[0].price == 99.0
    assert fills[1].price == 103.02
    assert fills[2].price == 104.03
    assert fills[3].price == 99.99
    assert result.fees.iloc[1] == pytest.approx(20.201999999999998)
    assert result.fees.iloc[3] == pytest.approx(20.402)
    assert result.metadata["package_pnl_report"]["pnl_residual"].abs().max() < 1e-10
    assert result.metadata["leg_pnl_report"]["fee"].sum() == pytest.approx(result.fees.sum())


def test_phase_h_positive_funding_is_paid_by_long_and_received_by_short():
    idx = _idx(4)
    closes = _basis_closes(idx)
    funding = {PERP: pd.Series([0.0, 0.0, 0.01, 0.0], index=idx)}

    short_perp = _event().run_basis_arbitrage(
        datetime_index=idx,
        spec=_basis_spec(),
        signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx),
        closes=closes,
        funding_rate=funding,
    )
    long_perp = _event().run_basis_arbitrage(
        datetime_index=idx,
        spec=_basis_spec(),
        signal=pd.Series([0.0, -1.0, -1.0, 0.0], index=idx),
        closes=closes,
        funding_rate=funding,
    )

    short_funding = short_perp.metadata["leg_pnl_report"][
        (short_perp.metadata["leg_pnl_report"]["timestamp"] == idx[2])
        & (short_perp.metadata["leg_pnl_report"]["symbol"] == PERP)
    ]["funding_pnl"].iloc[0]
    long_funding = long_perp.metadata["leg_pnl_report"][
        (long_perp.metadata["leg_pnl_report"]["timestamp"] == idx[2])
        & (long_perp.metadata["leg_pnl_report"]["symbol"] == PERP)
    ]["funding_pnl"].iloc[0]

    assert short_funding == pytest.approx(105.0)
    assert long_funding == pytest.approx(-105.0)


def test_phase_h_intrabar_liquidation_uses_adverse_high_low_across_package_legs():
    idx = _idx(4)
    closes = {
        PERP: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
        QUARTERLY: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
    }
    highs = {
        PERP: pd.Series([100.0, 100.0, 220.0, 100.0], index=idx),
        QUARTERLY: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
    }
    lows = {
        PERP: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
        QUARTERLY: pd.Series([100.0, 100.0, 1.0, 100.0], index=idx),
    }

    result = _event(initial_capital=2_000.0, leverage=10.0).run_basis_arbitrage(
        datetime_index=idx,
        spec=_basis_spec(notional=8_000.0),
        signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx),
        closes=closes,
        highs=highs,
        lows=lows,
    )

    assert result.liquidated is True
    assert result.liquidation_bar == 2
    assert result.equity.iloc[2] == 0.0


def test_phase_h_atomic_margin_preflight_rejects_whole_package_without_partial_exposure():
    idx = _idx(4)
    result = _event(initial_capital=1_000.0, leverage=1.0, use_funding=False).run_basis_arbitrage(
        datetime_index=idx,
        spec=_basis_spec(notional=1_000_000.0),
        signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx),
        closes=_basis_closes(idx),
    )

    order_report = result.metadata["order_report"]
    assert len(result.fills) == 0
    assert order_report.empty
    rejection_report = result.metadata["package_rejection_report"]
    assert set(rejection_report["reason"]) == {"insufficient_margin_atomic"}
    assert result.positions.abs().sum().sum() == 0.0
    assert result.metadata["package_target_units"].abs().sum().sum() == 0.0


def test_phase_h_best_effort_package_allows_component_partial_fill_on_margin_reject():
    idx = _idx(4)
    result = _event(initial_capital=1_500.0, leverage=1.0, use_funding=False).run_basis_arbitrage(
        datetime_index=idx,
        spec=_basis_spec(
            notional=1_000.0,
            execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.BEST_EFFORT),
        ),
        signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx),
        closes={
            PERP: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
            QUARTERLY: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
        },
    )

    order_report = result.metadata["order_report"]
    assert len(result.fills) == 2
    assert len(order_report) == 2
    assert order_report["fill_qty"].sum() == pytest.approx(20.0)
    rejection_report = result.metadata["package_rejection_report"]
    assert set(rejection_report["reason"]) == {"insufficient_margin_best_effort"}
    assert set(rejection_report["failed_legs"]) == {QUARTERLY}
    assert result.positions[f"Position_{PERP}"].iloc[1] == -10.0
    assert result.positions[f"Position_{QUARTERLY}"].iloc[1] == 0.0
    assert result.positions.iloc[-1].abs().sum() == 0.0


def test_phase_h_stat_arb_pair_uses_atomic_margin_preflight_in_event_and_vectorized():
    idx = _idx(4)
    closes = {
        "ETH": pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
        "SOL": pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
    }
    spec = StatArbPairSpec(
        arb_id="STAT_ARB_PREFLIGHT",
        legs=(
            ArbitrageLeg("ETH", 1.0, role="base", contract_type=ContractType.LINEAR),
            ArbitrageLeg("SOL", -1.0, role="hedge", contract_type=ContractType.LINEAR),
        ),
        hedge_policy=HedgePolicy(HedgePolicyKind.DELTA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=10_000.0),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind.ATOMIC_ALL_OR_NONE),
    )
    signal = pd.Series([0.0, 1.0, 1.0, 0.0], index=idx)

    event = _event(initial_capital=1_000.0, leverage=1.0, use_funding=False).run_stat_arb_pair_arbitrage(
        idx,
        spec,
        signal,
        closes,
    )
    vectorized = _vectorized(initial_capital=1_000.0, leverage=1.0, use_funding=False).run_stat_arb_pair_arbitrage(
        idx,
        spec,
        signal,
        closes,
    )

    assert len(event.fills) == 0
    assert event.metadata["order_report"].empty
    assert set(event.metadata["package_rejection_report"]["reason"]) == {"insufficient_margin_atomic"}
    assert event.positions.abs().sum().sum() == 0.0
    assert vectorized.positions.abs().sum().sum() == 0.0
    assert event.metadata["package_target_units"].equals(vectorized.metadata["package_target_units"])


def test_phase_h_precision_contract_size_and_timezone_alignment_are_explicit():
    idx_naive = pd.date_range("2024-01-01", periods=4, freq="8h")
    closes = {
        PERP: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx_naive),
        QUARTERLY: pd.Series([102.0, 102.0, 102.0, 102.0], index=idx_naive),
    }
    spec = _basis_spec(notional=1_000.0, qty_step=0.3, contract_size=10.0)

    plan = build_arbitrage_order_plan(
        datetime_index=idx_naive,
        spec=spec,
        signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx_naive),
        closes=closes,
    )

    assert str(plan.target_units.index.tz) == "UTC"
    assert plan.target_units.loc[pd.Timestamp("2024-01-01 08:00:00", tz="UTC"), PERP] == pytest.approx(-0.9)
    assert plan.orders[0].qty == pytest.approx(0.9)
    assert plan.rejections == ()

    with pytest.raises(ValueError, match="missing closes"):
        build_arbitrage_order_plan(
            datetime_index=idx_naive,
            spec=spec,
            signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx_naive),
            closes={PERP: closes[PERP]},
        )

    bad_closes = dict(closes)
    bad_closes[PERP] = pd.Series([100.0, np.nan, 100.0, 100.0], index=idx_naive)
    with pytest.raises(ValueError, match="finite and > 0"):
        build_arbitrage_order_plan(
            datetime_index=idx_naive,
            spec=spec,
            signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx_naive),
            closes=bad_closes,
        )


@pytest.mark.parametrize("backend", ["native_event", "native_vectorized"])
@pytest.mark.parametrize("use_override", [False, True])
def test_linear_basis_uses_a_common_base_quantity_and_executable_lot_grid(backend, use_override):
    index = _idx(4)
    sizes = {PERP: 2., QUARTERLY: 3.}
    spec = BasisArbitrageSpec(
        arb_id="different-contract-grids",
        legs=tuple(
            ArbitrageLeg(symbol, ratio, qty_step=1., contract_size=1. if use_override else sizes[symbol])
            for symbol, ratio in ((QUARTERLY, -1.), (PERP, 1.))
        ),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY,
                                   notional=1_000., reference_symbol=PERP),
    )
    prices = {PERP: [100., 100., 105., 110.], QUARTERLY: [110., 110., 105., 100.]}
    data = {
        symbol: pd.DataFrame({"close": price, "high": price, "low": price}, index=index)
        for symbol, price in prices.items()
    }
    endpoint = QuantBTEndpoint.arbitrage(
        "basis", spec, backend=backend, initial_capital=1_000., leverage=5., fee_rate=0.,
        use_funding=False, **({"contract_size": sizes} if use_override else {}),
    )
    result = endpoint.simulate(data=data, signal=pd.Series([0., 1., 1., 0.], index=index))
    # A ten-unit budget rounds to six physical units, the common step of two and three.
    assert result.positions[f"Position_{PERP}"].tolist() == [0., 3., 3., 0.]
    assert result.positions[f"Position_{QUARTERLY}"].tolist() == [0., -2., -2., 0.]
    assert result.equity.tolist() == pytest.approx([1_000., 1_000., 1_060., 1_120.])


@pytest.mark.parametrize("sizes, lots, notional", [((.07, .03), (3., 7.), 21.), ((.29, .29), (1., 1.), 29.)])
def test_common_lot_grid_accepts_exact_minimums(sizes, lots, notional):
    index = _idx(2)
    legs = (
        ArbitrageLeg(PERP, 1., contract_size=sizes[0], qty_step=1., min_qty=lots[0], min_notional=notional),
        ArbitrageLeg(QUARTERLY, -1., contract_size=sizes[1], qty_step=1., min_qty=lots[1], min_notional=notional),
    )
    plan = build_arbitrage_order_plan(
        index,
        BasisArbitrageSpec("exact-package-minimum", legs, HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
                           SizingPolicy(SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY, notional=notional)),
        pd.Series([0., 1.], index=index),
        {leg.symbol: pd.Series(100., index=index) for leg in legs},
    )
    assert plan.rejections == ()
    assert plan.target_units.iloc[1].to_dict() == {PERP: lots[0], QUARTERLY: -lots[1]}


def test_phase_h_inverse_quanto_contract_sizing_fails_explicitly_until_supported():
    idx = _idx(4)
    spec = ArbitrageSpec(
        arb_id="INVERSE_GAP",
        legs=(
            ArbitrageLeg(PERP, -1.0, contract_type=ContractType.INVERSE),
            ArbitrageLeg(QUARTERLY, 1.0, contract_type=ContractType.LINEAR),
        ),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=1.0),
    )

    with pytest.raises(NotImplementedError, match="inverse/quanto"):
        build_arbitrage_order_plan(
            datetime_index=idx,
            spec=spec,
            signal=pd.Series([0.0, 1.0, 1.0, 0.0], index=idx),
            closes={
                PERP: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
                QUARTERLY: pd.Series([100.0, 100.0, 100.0, 100.0], index=idx),
            },
        )


def test_phase_h_spot_perp_requires_native_currency_instead_of_two_linear_pnl_accounts():
    idx = _idx(5)
    closes = {
        "BTC-SPOT": pd.Series([100.0, 100.0, 101.0, 102.0, 102.0], index=idx),
        "BTC-PERP": pd.Series([101.0, 101.0, 102.0, 103.0, 103.0], index=idx),
    }
    spec = SpotPerpCashCarrySpec(
        arb_id="BTC_CASH_CARRY_GOLDEN",
        legs=(
            ArbitrageLeg(
                "BTC-SPOT",
                1.0,
                role="spot",
                contract_type=ContractType.SPOT,
                asset_class="crypto",
                qty_step=0.001,
                min_qty=0.001,
            ),
            ArbitrageLeg(
                "BTC-PERP",
                -1.0,
                role="perp",
                contract_type=ContractType.LINEAR,
                funding_enabled=True,
                qty_step=0.001,
                min_qty=0.001,
            ),
        ),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=SizingPolicy(
            SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY,
            notional=10_000.0,
            reference_symbol="BTC-SPOT",
        ),
    )
    signal = pd.Series([0.0, 1.0, 1.0, 1.0, 0.0], index=idx)
    funding = {"BTC-PERP": pd.Series([0.0, 0.0, 0.001, -0.001, 0.0], index=idx)}

    # Prior equality only compared two linear proxies, not custody/debt finance.
    # Actual spot/perp golden amounts now live in families_q12112.
    for backend in (_event(), _vectorized()):
        with pytest.raises(ValueError, match="ARBITRAGE_NATIVE_CURRENCY_REQUIRED"):
            backend.run_package_arbitrage(idx, spec, signal, closes, funding_rate=funding)
