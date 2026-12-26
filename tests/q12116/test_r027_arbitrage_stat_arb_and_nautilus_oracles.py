"""AG-R027: Hand-computed ledgers for StatArbPairSpec (native) and Nautilus arbitrage (basis + stat-arb).

Every expected value is derived from the documented contract using exact decimal arithmetic.

Native routes (fee 0.1% one way, slippage 0, leverage 10x, maintenance 5%):
  - Leg A @ 100 (ratio +1), Leg B @ 50 (ratio -1), gross = 300 -> A=+2, B=-2 (A=200, B=100)
  - Entry fee = 0.001 * 300 = 0.30.
  - At 1x atomic: required capital = IM 300 + fee 0.30 = 300.30.
    * 300.20 -> refused (0 fills, equity 300.20)
    * 300.40 -> accepted (exit @ A=110, B=45: gross +30, exit fee 0.31 -> 329.79)
  - At 1x best_effort with capital 250:
    * Leg A (200 + 0.2 = 200.2 <= 250) fills; Leg B (100 + 0.1 > 49.8) is refused!
    * On next bar A rises to 110 -> naked A +20. Exit fee 0.22 -> 269.58. (Verify exact engine behaviour.)
  - Maintenance liquidation (capital 50 at 10x, A=+2 @ 100, B=-2 @ 50, fee 0.30 -> eq 49.70):
    * Leg A low wick L: 49.70 - 2*(100-L) <= 0.05*(2L + 100) => 1.9*L <= 155.3 => L <= 81.7368...
      L=81.70 -> eq 13.10 <= 13.17 -> LIQUIDATED (0.0)
      L=81.80 -> eq 13.30 >  13.18 -> SURVIVES (49.70, exit fee 0.30 -> 49.40)
    * Adversarial Leg B high wick H (short leg!): 49.70 - 2*(H-50) <= 0.05*(200 + 2H) => 149.7 - 2H <= 10 + 0.1H
      => 2.1*H >= 139.7 => H >= 66.5238...
      H=66.55 -> eq 16.60 <= 16.655 -> LIQUIDATED (0.0)
      H=66.45 -> eq 16.80 >  16.645 -> SURVIVES (49.70, exit fee 0.30 -> 49.40)

Nautilus routes (ETHUSDT-PERP.BINANCE & SOLUSDT-PERP.BINANCE, both native taker 0.04% = 0.0004,
no funding, bypass_risk=False so portfolio_close_admission runs):
  - Basis: A=+2 ETH @ 100, B=-2 SOL @ 50 (gross 300, entry fee 0.12).
    * Win (A->110, B->45, exit @ bar 3): PnL +30, exit fee 0.0004*(220+90)=0.124 -> eq 10029.756.
    * Loss (A->90, B->55, exit @ bar 3): PnL -30, exit fee 0.0004*(180+110)=0.116 -> eq 9969.764.
  - StatArb (gross_notional=300, ratio=(1,-1) -> A=+2, B=-2): identical hand ledger!
  - portfolio_close_admission initial margin boundary (1x, capital around 300.12):
    * 300.11 -> eq - fees = 299.99 < 300 -> REFUSED (0 fills, eq 300.11).
    * 300.13 -> eq - fees = 300.01 >= 300 -> ACCEPTED (exit @ A=110,B=45 -> 329.886).
  - portfolio_close_admission maintenance refusal on growth (leverage=100x so IM=3 < MM=15!):
    * Capital 15.12 -> eq - fees = 15.00 <= MM 0.05*300 = 15.00 -> REFUSED (0 fills, eq 15.12).
    * Capital 15.13 -> eq - fees = 15.01 >  MM 15.00 -> ACCEPTED!
  - Maintenance breach / non-liquidation after entry (capital 50, lev 10, MM 5%):
    * Entry @ A=100, B=50 (fee 0.12 -> eq 49.88).
    * Bar 2 A drops to 80, B stays 50 -> eq = 49.88 - 40 = 9.88 <= MM 0.05*(160+100)=13 -> NOT liquidated!
    * Bar 3 A drops to 60 -> eq = -30.12 (negative equity!) -> liquidated is False!
"""
from __future__ import annotations

import pandas as pd
import pytest

from quantbt import (
    ArbExecutionPolicy,
    ArbitrageLeg,
    BasisArbitrageSpec,
    ContractType,
    HedgePolicy,
    HedgePolicyKind,
    PackageExecutionKind,
    QuantBTEndpoint,
    SizingPolicy,
    SizingPolicyKind,
    SpotPerpCashCarrySpec,
    StatArbPairSpec,
)
from quantbt.contracts._shared import ContractError

IDX = pd.date_range("2026-02-01T00:00Z", periods=5, freq="4h", tz="UTC")
ETH = "ETHUSDT-PERP.BINANCE"
SOL = "SOLUSDT-PERP.BINANCE"


def _flat(p):
    return (p, p, p, p)


def _bars(*rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=IDX[:len(rows)], dtype=float).assign(volume=1e6)


def _stat_spec(a_sym="A", b_sym="B", policy="best_effort", gross=300.0, ratio=(1.0, -1.0)):
    return StatArbPairSpec(
        arb_id="r027-stat",
        legs=(ArbitrageLeg(a_sym, ratio[0]), ArbitrageLeg(b_sym, ratio[1])),
        hedge_policy=HedgePolicy(HedgePolicyKind.DELTA_NEUTRAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_GROSS_NOTIONAL, notional=gross),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind(policy)),
    )


def _basis_spec(a_sym=ETH, b_sym=SOL, policy="best_effort", qty=2.0, ratio=(1.0, -1.0)):
    return BasisArbitrageSpec(
        arb_id="r027-basis",
        legs=(ArbitrageLeg(a_sym, ratio[0]), ArbitrageLeg(b_sym, ratio[1])),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL, freeze_on_entry=True),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=qty),
        execution_policy=ArbExecutionPolicy(kind=PackageExecutionKind(policy)),
    )


NATIVE_BACKENDS = pytest.mark.parametrize("backend", ("native_event", "native_vectorized"))


# --------------------------------------------------------------------------- 1. StatArbPairSpec native
@NATIVE_BACKENDS
@pytest.mark.parametrize("side,a_end,b_end,exit_fee,gross_pnl", [
    # Win: A +2 (100->110: +20), B -2 (50->45: +10), exit notional 310 -> fee 0.31.
    (1.0, 110.0, 45.0, 0.31, 30.0),
    # Loss mirror: A -2 (100->110: -20), B +2 (50->45: -10), exit notional 310 -> fee 0.31.
    (-1.0, 110.0, 45.0, 0.31, -30.0),
])
def test_r027_stat_arb_native_atomic_margin_boundary(backend, side, a_end, b_end, exit_fee, gross_pnl):
    data = {"A": _bars(_flat(100), _flat(100), _flat(a_end)), "B": _bars(_flat(50), _flat(50), _flat(b_end))}
    sig = pd.Series([0.0, side, 0.0], index=IDX[:3])
    spec = _stat_spec(policy="atomic_all_or_none")

    # 300.20 < IM 300 + fee 0.30 = 300.30 -> refused
    r_ref = QuantBTEndpoint.arbitrage(
        "stat_arb_pair", spec, backend=backend, initial_capital=300.20, leverage=1.0,
        maintenance_ratio=0.05, fee_rate=0.001, slippage_bps=0.0, use_funding=False,
    ).simulate(data=data, signal=sig)
    assert r_ref.equity.tolist() == pytest.approx([300.20, 300.20, 300.20], abs=1e-6)
    assert not r_ref.positions.to_numpy().any()

    # 300.40 >= 300.30 -> accepted
    r_acc = QuantBTEndpoint.arbitrage(
        "stat_arb_pair", spec, backend=backend, initial_capital=300.40, leverage=1.0,
        maintenance_ratio=0.05, fee_rate=0.001, slippage_bps=0.0, use_funding=False,
    ).simulate(data=data, signal=sig)
    assert r_acc.equity.tolist() == pytest.approx(
        [300.40, 300.10, 300.10 + gross_pnl - exit_fee], abs=1e-6
    )
    assert r_acc.positions["Position_A"].tolist() == pytest.approx([0.0, 2.0 * side, 0.0], abs=1e-9)
    assert r_acc.positions["Position_B"].tolist() == pytest.approx([0.0, -2.0 * side, 0.0], abs=1e-9)


@NATIVE_BACKENDS
def test_r027_stat_arb_native_best_effort_capital_250_leaves_naked_leg(backend):
    # Capital 250 at 1x, best_effort:
    # Leg A (2 @ 100 = 200, fee 0.20 -> 200.20 <= 250) fills;
    # Leg B (2 @ 50 = 100, fee 0.10 -> 100.10 > remaining 49.80) is refused.
    # Bar 2: A moves to 110 (+20 -> eq 269.80); exit A @ 110 (fee 0.22 -> 269.58).
    data = {"A": _bars(_flat(100), _flat(100), _flat(110), _flat(110)), "B": _bars(*[_flat(50)] * 4)}
    spec = _stat_spec(policy="best_effort")
    res = QuantBTEndpoint.arbitrage(
        "stat_arb_pair", spec, backend=backend,
        initial_capital=250.0, leverage=1.0, maintenance_ratio=0.05, fee_rate=0.001, slippage_bps=0.0, use_funding=False,
    ).simulate(data=data, signal=pd.Series([0.0, 1.0, 0.0, 0.0], index=IDX[:4]))
    assert res.positions["Position_A"].tolist() == pytest.approx([0.0, 2.0, 0.0, 0.0], abs=1e-9)
    assert res.positions["Position_B"].tolist() == pytest.approx([0.0, 0.0, 0.0, 0.0], abs=1e-9)
    assert res.equity.tolist() == pytest.approx([250.0, 249.80, 269.58, 269.58], abs=1e-6)


@NATIVE_BACKENDS
@pytest.mark.parametrize("leg,wick,liquidated", [
    # Long A wick low: L=81.70 -> eq 13.10 <= MM 13.17 (dead); L=81.80 -> eq 13.30 > MM 13.18 (alive).
    ("A", 81.70, True),
    ("A", 81.80, False),
    # Adversarial short B wick high: H=66.55 -> eq 16.60 <= MM 16.655 (dead); H=66.45 -> eq 16.80 > MM 16.645 (alive).
    ("B", 66.55, True),
    ("B", 66.45, False),
])
def test_r027_stat_arb_native_liquidation_both_legs(backend, leg, wick, liquidated):
    if leg == "A":
        data = {
            "A": _bars(_flat(100), _flat(100), _flat(100), (100, 100, wick, 100), _flat(100)),
            "B": _bars(*[_flat(50)] * 5),
        }
    else:
        data = {
            "A": _bars(*[_flat(100)] * 5),
            "B": _bars(_flat(50), _flat(50), _flat(50), (50, wick, 50, 50), _flat(50)),
        }
    spec = _stat_spec(policy="best_effort")
    res = QuantBTEndpoint.arbitrage(
        "stat_arb_pair", spec, backend=backend, initial_capital=50.0, leverage=10.0,
        maintenance_ratio=0.05, fee_rate=0.001, slippage_bps=0.0, use_funding=False,
    ).simulate(data=data, signal=pd.Series([0.0, 1.0, 1.0, 1.0, 0.0], index=IDX))
    expected = [50.0, 49.70, 49.70, 0.0, 0.0] if liquidated else [50.0, 49.70, 49.70, 49.70, 49.40]
    assert res.equity.tolist() == pytest.approx(expected, abs=1e-6)
    assert bool(res.liquidated) is liquidated


def test_r027_spot_perp_cash_carry_refuses_linear_package_account():
    spec = SpotPerpCashCarrySpec(
        arb_id="r027-spot-perp",
        legs=(
            ArbitrageLeg("A", 1.0, contract_type=ContractType.SPOT, role="spot"),
            ArbitrageLeg("B", -1.0, contract_type=ContractType.LINEAR, role="perp", funding_enabled=True),
        ),
        hedge_policy=HedgePolicy(HedgePolicyKind.BASE_QTY_EQUAL),
        sizing_policy=SizingPolicy(SizingPolicyKind.TARGET_BASE_QTY, base_qty=1.0),
    )
    data = {"A": _bars(*[_flat(100)] * 3), "B": _bars(*[_flat(100)] * 3)}
    with pytest.raises(ContractError) as exc:
        QuantBTEndpoint.arbitrage("spot_perp_cash_carry", spec, backend="native_event", use_funding=False).simulate(
            data=data, signal=pd.Series([0.0, 1.0, 0.0], index=IDX[:3])
        )
    assert exc.value.code == "ARBITRAGE_NATIVE_CURRENCY_REQUIRED"


# --------------------------------------------------------------------------- 2. Nautilus arbitrage (basis + stat-arb)
def _nautilus_arb(family, *, capital, leverage=10.0, maintenance_ratio=0.05, policy="best_effort",
                  use_funding=False, funding_rate=0.0, contract_size=None):
    pytest.importorskip("nautilus_trader")
    if family == "basis":
        spec = _basis_spec(ETH, SOL, policy=policy, qty=2.0)
        arb_type = "basis"
    else:
        spec = _stat_spec(ETH, SOL, policy=policy, gross=300.0)
        arb_type = "stat_arb_pair"
    kwargs = dict(initial_capital=capital, leverage=leverage, maintenance_ratio=maintenance_ratio,
                  use_funding=use_funding, funding_rate=funding_rate)
    if contract_size is not None:
        kwargs["contract_size"] = contract_size
    return QuantBTEndpoint.arbitrage(arb_type, spec, backend="nautilus", **kwargs)


FAMILIES = pytest.mark.parametrize("family", ("basis", "stat_arb_pair"))


@FAMILIES
@pytest.mark.parametrize("a_end,b_end,exit_fee,gross_pnl", [
    (110.0, 45.0, 0.124, 30.0),   # Win: 10000 - 0.12 + 30 - 0.124 = 10029.756
    (90.0, 55.0, 0.116, -30.0),   # Loss: 10000 - 0.12 - 30 - 0.116 = 9969.764
])
def test_r027_nautilus_arbitrage_hand_ledger_win_and_loss(family, a_end, b_end, exit_fee, gross_pnl):
    data = {
        ETH: _bars(_flat(100), _flat(100), _flat(a_end), _flat(a_end), _flat(a_end)),
        SOL: _bars(_flat(50), _flat(50), _flat(b_end), _flat(b_end), _flat(b_end)),
    }
    res = _nautilus_arb(family, capital=10_000.0).simulate(
        data=data, signal=pd.Series([0.0, 1.0, 1.0, 0.0, 0.0], index=IDX)
    )
    assert res.equity.tolist() == pytest.approx(
        [10_000.0, 9_999.88, 9_999.88 + gross_pnl, 9_999.88 + gross_pnl - exit_fee, 9_999.88 + gross_pnl - exit_fee],
        abs=1e-6,
    )
    assert res.positions[f"Position_{ETH}"].tolist() == pytest.approx([0.0, 2.0, 2.0, 0.0, 0.0], abs=1e-9)
    assert res.positions[f"Position_{SOL}"].tolist() == pytest.approx([0.0, -2.0, -2.0, 0.0, 0.0], abs=1e-9)
    assert float(res.fees.sum()) == pytest.approx(0.12 + exit_fee, abs=1e-9)
    assert not res.liquidated


@FAMILIES
@pytest.mark.parametrize("capital,accepted", [
    (300.11, False),  # 300.11 - 0.12 = 299.99 < IM 300.00 -> refused
    (300.13, True),   # 300.13 - 0.12 = 300.01 >= IM 300.00 -> accepted
])
def test_r027_nautilus_arbitrage_initial_margin_admission_boundary(family, capital, accepted):
    data = {
        ETH: _bars(_flat(100), _flat(100), _flat(110), _flat(110), _flat(110)),
        SOL: _bars(_flat(50), _flat(50), _flat(45), _flat(45), _flat(45)),
    }
    res = _nautilus_arb(family, capital=capital, leverage=1.0).simulate(
        data=data, signal=pd.Series([0.0, 1.0, 1.0, 0.0, 0.0], index=IDX)
    )
    assert "portfolio_close_admission" in res.metadata
    if accepted:
        assert res.positions[f"Position_{ETH}"].iloc[1] == pytest.approx(2.0, abs=1e-9)
        assert float(res.equity.iloc[-1]) == pytest.approx(capital - 0.12 + 30.0 - 0.124, abs=1e-6)
    else:
        assert not res.positions.to_numpy().any()
        assert float(res.equity.iloc[-1]) == pytest.approx(capital, abs=1e-6)


@FAMILIES
@pytest.mark.parametrize("capital,accepted", [
    (15.12, False),  # eq - fees = 15.00 <= MM 15.00 (at 100x, IM=3) -> refused
    (15.13, True),   # eq - fees = 15.01 >  MM 15.00 -> accepted
])
def test_r027_nautilus_arbitrage_maintenance_admission_boundary_on_growth(family, capital, accepted):
    data = {ETH: _bars(*[_flat(100)] * 5), SOL: _bars(*[_flat(50)] * 5)}
    res = _nautilus_arb(family, capital=capital, leverage=100.0, maintenance_ratio=0.05).simulate(
        data=data, signal=pd.Series([0.0, 1.0, 1.0, 1.0, 1.0], index=IDX)
    )
    if accepted:
        assert res.positions[f"Position_{ETH}"].iloc[-1] == pytest.approx(2.0, abs=1e-9)
        assert float(res.equity.iloc[-1]) == pytest.approx(capital - 0.12, abs=1e-6)
    else:
        assert not res.positions.to_numpy().any()
        assert float(res.equity.iloc[-1]) == pytest.approx(capital, abs=1e-6)


@FAMILIES
def test_r027_nautilus_arbitrage_admitted_then_sub_mm_negative_equity_not_liquidated(family):
    # Entry @ A=100, B=50 (fee 0.12 -> eq 49.88). Bar 2 A=80 (eq 9.88 <= MM 13). Bar 3 A=60 (eq -30.12!).
    data = {
        ETH: _bars(_flat(100), _flat(100), _flat(80), _flat(60), _flat(60)),
        SOL: _bars(*[_flat(50)] * 5),
    }
    res = _nautilus_arb(family, capital=50.0, leverage=10.0, maintenance_ratio=0.05).simulate(
        data=data, signal=pd.Series([0.0, 1.0, 1.0, 1.0, 1.0], index=IDX)
    )
    assert res.equity.tolist() == pytest.approx([50.0, 49.88, 9.88, -30.12, -30.12], abs=1e-6)
    assert res.positions[f"Position_{ETH}"].iloc[-1] == pytest.approx(2.0, abs=1e-9)
    assert res.liquidated is False


@FAMILIES
def test_r027_nautilus_arbitrage_contract_refusals(family):
    data = {ETH: _bars(*[_flat(100)] * 3), SOL: _bars(*[_flat(50)] * 3)}
    sig = pd.Series([0.0, 1.0, 0.0], index=IDX[:3])

    with pytest.raises(ContractError) as exc1:
        _nautilus_arb(family, capital=10_000.0, policy="atomic_all_or_none").simulate(data=data, signal=sig)
    assert exc1.value.code == "NAUTILUS_PACKAGE_EXECUTION_UNSUPPORTED"

    with pytest.raises(ContractError) as exc2:
        _nautilus_arb(family, capital=10_000.0, use_funding=True, funding_rate=0.001).simulate(data=data, signal=sig)
    assert exc2.value.code == "NAUTILUS_ARBITRAGE_FUNDING_UNSUPPORTED"

    with pytest.raises(NotImplementedError, match="unit contract multipliers"):
        _nautilus_arb(family, capital=10_000.0, contract_size={ETH: 10.0, SOL: 1.0}).simulate(data=data, signal=sig)
