"""R3 EX24/25/32/35–38 through the ordinary and capacity closeout routes."""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt import AccountConfig, ChronologicalOHLCV1, LiquidationCloseoutV2, OrderSide, QuantBTEndpoint
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from .test_modeled_immediate_match_frontier import _command as scheduled_order
from .test_modeled_immediate_match_frontier import _fills as scheduled_fills
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_physical_action_partial_cancel import _order_state
from .test_r3_b_chronology import FLAT, _command, _market


def _simulate_bars(frame, orders, backend, *, capital, leverage, maintenance, fee=0., capacity=None):
    openings = (frame.index - (frame.index[1] - frame.index[0])).asi8
    cap = None if capacity is None else CandleFillCapacityV1(tuple((float(qty),) for qty in capacity))
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(tuple(openings.tolist()), "OHLC", fill_capacity=cap),
        input_mode="orders", profile="audit", backend=backend,
        account=AccountConfig(capital, leverage=leverage, maintenance_ratio=maintenance,
            liquidation_execution=None if cap is None else LiquidationCloseoutV2(additional_fee_rate=0.)),
        fee_rate=fee, slippage_bps=0.,
        use_funding=False, qty_step=1.,
    )
    return endpoint.simulate(data=frame, symbols=["X"], order_commands=orders)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("fee,quantity,equity", [(.01, 0, 100), (0., 1, 100)])
def test_ex24_fee_consumes_admission_capacity_without_posting_on_reject(backend, fee, quantity, equity):
    frame = _market(FLAT, FLAT)
    result = _simulate_bars(
        frame, [_command(frame, 1, "entry")], backend, capital=100., leverage=1.,
        maintenance=.005, fee=fee,
    )
    assert sum(fill.qty for fill in result.fills) == quantity
    assert result.positions["Position_X"].iloc[-1] == quantity
    assert result.equity.tolist() == [100., equity]
    assert result.fees.tolist() == [0., 0.]


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ex25_pure_reduction_is_feasible_below_initial_margin(backend):
    frame = _market(FLAT, FLAT, (140, 140, 140, 140))
    orders = [
        _command(frame, 1, "short", side=OrderSide.SELL),
        _command(frame, 2, "close", reduce_only=True),
    ]
    result = _simulate_bars(frame, orders, backend, capital=100., leverage=1., maintenance=.01)
    assert [(f.order_id, f.signed_qty, f.price) for f in result.fills] == [
        ("short", -1., 100.), ("close", 1., 140.),
    ]
    assert result.equity.tolist() == [100., 100., 60.]
    assert not result.liquidated
    assert result.positions["Position_X"].iloc[-1] == 0.


@pytest.mark.parametrize("second_lots,expected", [(20, "Working"), (21, "Terminal"), (30, "Terminal")])
def test_ex32_reservation_limits_admission_without_spending_cash(second_lots, expected):
    commands = (scheduled_order(10, 1, 0, 1, 30, 100), scheduled_order(20, 2, 0, 1, second_lots, 100))
    base = gross(commands)
    result = _simulate(replace(base, financial=replace(
        base.financial, opening_balances=((0, 1, (1000, 0, 0, 0, 0, 0, 0)),),
    )))
    assert _order_state(result, 10)[:3] == (0, 30, "Working")
    assert _order_state(result, 20)[2] == expected
    assert scheduled_fills(result) == []
    assert result.native.posting_count == 0
    actual, = result.native.risk_summary()["actual"]["units"]
    assert actual["nav"] == result.nav == 1000.
    assert actual["initial_margin"] == 0. and actual["position_lots"] == []


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ex35_intrabar_breach_interpolates_at_the_maintenance_threshold(backend):
    frame = _market(FLAT, FLAT, (100, 100, 70, 100))
    result = _simulate_bars(
        frame, [_command(frame, 1, "entry", qty=10.)], backend,
        capital=200., leverage=10., maintenance=.01, capacity=(0, 10, 10),
    )
    _, closeout = result.fills
    assert closeout.signed_qty == -10. and closeout.fee == 0.
    assert closeout.price == pytest.approx(float(Fraction(8000, 99)), abs=1e-9)
    assert result.liquidated


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ex36_to_38_pending_closeout_preserves_raw_equity_and_separates_writeoff(backend):
    frame = _market(FLAT, FLAT, (75, 75, 75, 75), (70, 70, 70, 70), (70, 70, 70, 70))
    for bars, quantities, equity in (
        (3, [0, 10, 6], [200, 200, -50]),
        (4, [0, 10, 6, 6], [200, 200, -50, -80]),
        (5, [0, 10, 6, 6, 0], [200, 200, -50, -80, 0]),
    ):
        prefix = frame.iloc[:bars]
        result = _simulate_bars(
            prefix, [_command(prefix, 1, "entry", qty=10.)], backend, capital=200.,
            leverage=10., maintenance=.01, capacity=(0, 10, 4, 0, 6)[:bars],
        )
        complete = bars == 5
        assert result.positions["Position_X"].tolist() == quantities
        assert result.equity.tolist() == equity
        expected_fills = [(10., 100., 0.), (-4., 75., 0.)]
        if complete:
            expected_fills.append((-6., 70., 0.))
        assert [(f.signed_qty, f.price, f.fee) for f in result.fills] == expected_fills
        assert result.liquidated is complete
        closeout = result.metadata["capacity_liquidation_v2"]
        assert closeout["insolvency_writeoff"] == (80. if complete else 0.)
        assert closeout.get("equity_after_final_fills") == (-80. if complete else None)
        audit = build_native_accounting_audit(result)
        assert audit.invariants["passed"]
        assert audit.ledger["insolvency_writeoff"].sum() == closeout["insolvency_writeoff"]
        report = completed_outcome_metrics(result)
        if complete:
            net, = [m["value"] for m in report["metrics"] if m["metric_id"].endswith(".net_pnl")]
            assert net == -280.
        else:
            assert all(m["value"] == 0 for m in report["metrics"] if m["metric_id"].endswith(".closed_count"))
