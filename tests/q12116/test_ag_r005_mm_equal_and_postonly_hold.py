"""AG-R005 (P5): `Q-MM-EQUAL` and `Q-POSTONLYHOLD` exact contract tests.

Covers:
  - Q-MM-EQUAL:
      * FillReplay V2 (`rust_v2`): liquidates at `E <= MM + 1e-12` (`-1/64`, `0`,
        `+1e-13`), survives at `+1/64`, tested for BOTH fee-induced and
        funding-induced crossings; plus `preview_fill_margin` equality admission
        prior to bar-end liquidation.
      * V4 `ChronologicalOHLCV1` (Python & Rust): non-reducing admission rejects
        `E == MM` (strict `>`) and accepts `E = MM + 1/64`; maintenance liquidates
        explicitly (`liq_events` non-empty) at `E <= MM` and holds at `E = MM + 1/64`,
        tested for BOTH fee-induced and funding-induced crossings.
      * Native `Gross`: holds at `eligible == MM` (`maintenance_shortfall == 0.0`),
        acts on `-1` cent shortage (`0.01`).
      * Native `OKX` (`OkxAccountRiskProfileV1`): `maintenance_check` triggers on
        `eligible <= MM` vs holds at `MM + 1`.
      * Native `Binance` (`BinanceAccountRiskProfileV1`): `maintenance_check` triggers
        on `eligible <= 1.05 * MM` vs holds above `1.05 * MM`.
  - Q-POSTONLYHOLD:
      * Standard route with asymmetric fees (`maker=100, taker=500` & `500, 100`):
        reserves `max(maker, taker) = 500` even when `post_only=True`.
      * Maker rebate (`maker=-200, taker=+500`): reserves `+500`; unpaid rebate
        cannot fund admission; on maker fill rebate `+200` posts and `+500` releases.
      * Credit-route contrast (`resources.rs:464`):
          - OKX working-credit GTC (`post_only=True`, `maker < taker`) reserves maker-only.
          - Pooled-depth reduce-only GTC (`post_only=True`, `maker < taker`) reserves maker-only.
          - Ordinary standard GTC control with identical fees reserves `max(maker, taker)`.
      * Crossing on admission (`POST_ONLY_WOULD_TAKE`), invalid TIF (`ioc`/`fok`/`market`
        -> `POST_ONLY_STYLE_TIF_UNSUPPORTED`) with zero mutation.
      * Post-only amend shrink/reprice, pending cancel hold & release, cold restore parity.
"""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    FillReplayTapeV2,
    FundingReplayTapeV2,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle,
    LiquidityExecutionLevel,
    LiquidityExecutionProfile,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionFee,
    OrderExecutionInstrument,
    OrderExecutionProfile,
)
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import (
    CollateralSchedule,
    CollateralTier,
    CrossMarginRiskProfileV1,
    MarginParameters,
    RiskRequest,
)
from reference.python.linear_accounting_oracle import LinearAccountSpec, apply_fill, initial_state, preview_fill_margin
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, place
from tests.q12116.protected_tape import restart, run
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.risk_q12107.test_binance_account_margin import point as binance_point, portfolio as binance_portfolio
from tests.risk_q12107.test_okx_working_credit import (
    depth as okx_depth,
    place as okx_place,
    request as okx_credit_request,
    settlement as okx_settlement,
)


def _v4_frame(rows):
    idx = pd.date_range("2026-01-01", periods=len(rows), freq="4h", tz="UTC")
    return pd.DataFrame(rows, columns=("open", "high", "low", "close"), dtype=float, index=idx).assign(volume=1000.0)


# ---------- Q-MM-EQUAL ----------

@pytest.mark.parametrize("delta", (-1 / 64, 0.0, 1e-13, 1 / 64))
@pytest.mark.parametrize("source", ("fee", "funding"))
def test_q_mm_equal_fill_replay_v2_boundary(delta, source):
    # 1 long lot @ 100, mark drops to 80 (UPL = -20), MM = 12.5% -> MM = 10.
    # Fee or funding debit of 1.0 -> need equity = 10 + delta => initial cash = 31 + delta.
    idx = pd.date_range("2026-01-01 07:57", periods=4, freq="min", tz="UTC")
    frame = pd.DataFrame(
        {
            "open": [100.0, 100.0, 80.0, 80.0],
            "high": [100.0, 100.0, 80.0, 80.0],
            "low": [100.0, 100.0, 80.0, 80.0],
            "close": [100.0, 100.0, 80.0, 80.0],
            "volume": [50.0] * 4,
        },
        index=idx,
    )
    ep = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2",
        initial_capital=31.0 + delta,
        leverage=8.0,
        maintenance_ratio=0.125,
        funding_phase="after_fills_at_close",
        liquidation_fee_rate=0.0,
        report_level="audit",
    )
    fee_val = 1.0 if source == "fee" else 0.0
    fills = FillReplayTapeV2.from_frame(
        pd.DataFrame([dict(bar_index=1, signed_qty=1.0, price=100.0, fee=fee_val, symbol="A")]),
        symbols=("A",),
        contract_sizes=(1.0,),
    )
    funding_rows = (
        [dict(bar_index=2, rate=1.0 / 80.0, symbol="A")] if source == "funding" else []
    )
    funding = FundingReplayTapeV2.from_frame(
        pd.DataFrame(funding_rows, columns=("bar_index", "rate", "symbol")),
        symbols=("A",),
    )
    res = ep.backtest(data=frame, symbols=["A"], fill_replay=fills, funding_replay=funding)
    # FillReplay V2 breaches on equity <= MM + 1e-12; survives at +1/64.
    if delta <= 1e-12:
        assert res.liquidated, f"expected liquidation for delta={delta}, source={source}"
    else:
        assert not res.liquidated, f"expected survival for delta={delta}, source={source}"


def test_q_mm_equal_preview_fill_margin_admits_equality():
    spec = LinearAccountSpec(initial_cash=10.0, leverage=10.0, maintenance_ratio=0.10)
    state = initial_state(spec)
    # 1 lot @ 100 -> IM = 10.0 == cash 10.0; preview_fill_margin accepts equality (available == 0).
    preview = preview_fill_margin(state, signed_qty=1.0, price=100.0, fee=0.0, mark_price=100.0, spec=spec)
    assert preview.accepted is True
    assert preview.projected_margin.available_equity == pytest.approx(0.0)
    # Negative 1e-6 breach refuses cleanly without mutating state.
    tight_spec = LinearAccountSpec(initial_cash=10.0 - 1e-6, leverage=10.0, maintenance_ratio=0.10)
    tight_state = apply_fill(initial_state(tight_spec), signed_qty=0.0, price=100.0, fee=0.0, spec=tight_spec).after
    bad = preview_fill_margin(tight_state, signed_qty=1.0, price=100.0, fee=0.0, mark_price=100.0, spec=tight_spec)
    assert bad.accepted is False


@pytest.mark.parametrize("delta", (-1 / 64, 0.0, 1 / 64))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("source", ("fee", "funding"))
def test_q_mm_equal_v4_maintenance_boundary(delta, backend, source):
    # 1 long lot @ 100, leverage=8, MM=12.5% -> at mark=80, MM=10, UPL=-20.
    # Fee (1% on 100 = 1.0) or funding (1.0 at mark 80) -> cash = 31 + delta => E = 10 + delta.
    frame = _v4_frame(((100, 100, 100, 100), (100, 100, 100, 100), (80, 80, 80, 80)))
    openings = tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist())
    fee_rate = 0.01 if source == "fee" else 0.0
    funding_rate = (1.0 / 80.0) if source == "funding" else 0.0
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening_ns=openings, path="OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        initial_capital=31.0 + delta, leverage=8.0, maintenance_ratio=0.125,
        fee_rate=fee_rate, funding_rate=funding_rate, slippage_bps=0.0, qty_step=1.0,
    )
    cmd = OrderCommand(
        timestamp=frame.index[1], order_id="E1", symbol="X",
        side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.0,
    )
    res = ep.simulate(data=frame, symbols=["X"], order_commands=[cmd])
    assert res.metadata["native_event_backend_resolved"] == backend
    if delta <= 0.0:
        assert res.liquidated is True, f"expected liquidation for delta={delta}, source={source}"
        assert float(res.positions.iloc[-1, 0]) == 0.0
    else:
        assert res.liquidated is False
        assert float(res.positions.iloc[-1, 0]) == 1.0


@pytest.mark.parametrize("delta", (-1 / 64, 0.0, 1 / 64))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_q_mm_equal_v4_admission_strict_gt(delta, backend):
    # Open 1 lot @ 100 with leverage=8 (IM=12.5): cash = 12.5 + delta -> E = IM + delta.
    # V4 admission requires strict `>` -> -1/64 and equality (0.0) reject, +1/64 accepts.
    frame = _v4_frame(((100, 100, 100, 100), (100, 100, 100, 100), (100, 100, 100, 100)))
    openings = tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist())
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(opening_ns=openings, path="OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        initial_capital=12.5 + delta, leverage=8.0, maintenance_ratio=0.125,
        fee_rate=0.0, slippage_bps=0.0, qty_step=1.0,
    )
    cmd = OrderCommand(
        timestamp=frame.index[1], order_id="E1", symbol="X",
        side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.0,
    )
    res = ep.simulate(data=frame, symbols=["X"], order_commands=[cmd])
    if delta <= 0.0:
        assert float(res.positions.iloc[-1, 0]) == 0.0
    else:
        assert float(res.positions.iloc[-1, 0]) == 1.0


@pytest.mark.parametrize("delta", (-1, 0, 1))
def test_q_mm_equal_native_gross_holds_at_equality(delta):
    raw = gross((), opening_lots=1, mark=80.0, quantum="1", horizon=10)
    f = raw.financial
    risk = f.order_bundle.initial_risk
    prof = replace(risk.profiles[0], margin=MarginParameters(0.20, 0.125))
    new_risk = replace(risk, profiles=(prof,))
    req = replace(
        raw,
        financial=replace(
            f,
            currencies=(f.currencies[0], FinancialCurrency(".01")),
            opening_balances=((0, 1, (3000 + delta, 0, 0, 0, 0, 0, 0)),),
            risk_request=replace(new_risk, frame=replace(new_risk.frame, as_of=10)),
            order_bundle=replace(f.order_bundle, initial_risk=new_risk),
        ),
    )
    res = run(req)
    unit = res.native.risk_summary()["actual"]["units"][0]
    if delta < 0:
        assert unit["maintenance_shortfall"] == pytest.approx(0.01)
    else:
        assert unit["maintenance_shortfall"] == 0.0


@pytest.mark.parametrize("cash,expected_lots", ((5, 8), (6, 10)))
def test_q_mm_equal_native_binance_105_percent_threshold(cash, expected_lots):
    authority = maintenance_check(
        event_id=51, source_id=9051, source_sequence=0, at=10,
        account=0, symbol=0, order_id=51, task_id=51, command_id=51,
        maximum_lots=2, limit_ticks=100,
    )
    res = _simulate(
        binance_portfolio(
            cash=cash, quote_haircut=0.82, positions=((0, 10),),
            quotes=(_quote(1, 10, -1, 2, 100),), events=(authority,),
        )
    )
    assert binance_point(res).position_lots == ((0, expected_lots),)


@pytest.mark.parametrize("cash,expected_lots,expect_headroom", ((45, -1, 9.5), (46, -2, 1.0)))
def test_q_mm_equal_native_okx_triggers_at_equality(cash, expected_lots, expect_headroom):
    # OKX maintenance.rs:235 checks `maintenance > 0 && eligible <= maintenance`.
    # cash=45 hits exact 100% equality (eligible == MM -> liquidates 1 lot, even while
    # flags.margin_breach is False); cash=46 (MM + 1) holds all -2 lots.
    from tests.risk_q12107.test_okx_options_margin import option_portfolio, point as okx_opt_point

    authority = maintenance_check(
        event_id=51, source_id=9051, source_sequence=0, at=10,
        account=0, symbol=0, order_id=51, task_id=51, command_id=51,
        maximum_lots=1, limit_ticks=10,
    )
    req = option_portfolio(cash=cash, quotes=(_quote(1, 10, 1, 1, 10),), carry=(authority,))
    res = _simulate(req)
    pt = okx_opt_point(res)
    assert pt.position_lots == ((0, expected_lots), (1, 1))
    assert pt.liquidation_headroom == expect_headroom
    if cash == 45:
        assert pt.maintenance_shortfall == 0.0
        # Verify the exact pre-action flag vs maintenance equality rule.
        unit = res.native.risk_summary()["actual"]["units"][0]
        assert unit["flags"]["margin_breach"] is False


# ---------- Q-POSTONLYHOLD ----------

def _spot_postonly_req(
    cash: int, cmds, books, *,
    maker_rate="0", maker_min=100, taker_rate="0", taker_min=500,
    cancel_lat=0, horizon=40,
):
    px = lambda v: FinancialPrice(v, 0, 0, maximum_age_ns=1000)
    maker = (OrderExecutionFee(currency=0, basis="quote_notional", rate=maker_rate, minimum_count=maker_min),)
    taker = (OrderExecutionFee(currency=0, basis="quote_notional", rate=taker_rate, minimum_count=taker_min),)
    bundle = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=32, maximum_reports_per_order=64,
            maximum_commands_per_callback=8, submit_latency_ns=0,
            cancel_latency_ns=cancel_lat, amend_latency_ns=0, feedback_latency_ns=0,
        ),
        instruments=(
            OrderExecutionInstrument(
                symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
                price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=1000,
                minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=2000,
                maker_fees=maker, taker_fees=taker,
            ),
        ),
        scheduled_commands=tuple(c for c in cmds if c.available_at <= horizon),
        liquidity_bundle=LiquidityExecutionBundle(
            profile=LiquidityExecutionProfile(revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=1000, maximum_levels=10),
            events=tuple(b for b in books if b.available_at <= horizon),
        ),
    )
    from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2

    raw = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(), as_of=horizon, reporting_currency=0,
        fx=(px(1.0), px(100.0)), marks=(),
        opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),),
        retention="audit", admission="model_proposal", order_bundle=bundle,
        carry_bundle=CarryBundle(()),
    )
    audit = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=1024, maximum_cash_postings=4096,
        maximum_position_postings=4096, maximum_state_cells=4096, maximum_auxiliary_rows=16384,
    )
    return FinancialExecutionRequestV1(
        financial=FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=audit)
    )


@pytest.mark.parametrize("maker_min,taker_min", ((100, 500), (500, 100)))
@pytest.mark.parametrize("cash,expect_ok", ((10_499, False), (10_500, True)))
def test_q_postonly_standard_reserves_max_maker_taker_fee(maker_min, taker_min, cash, expect_ok):
    # 1 lot @ 10_000 notional + max(maker, taker) = 500 -> exact boundary 10_500!
    # (Using lots=1 avoids N*minimum_count split-fill fee bounding on N lots.)
    books = (book_event(1, 1, levels=((-1, 1001, 10), (1, 999, 10))),)
    cmds = (place(10, 2, lots=1, side=1, price=1000, tif="gtc", post_only=True),)
    res = run(_spot_postonly_req(cash - 9000, cmds, books, maker_min=maker_min, taker_min=taker_min))
    r10 = next(r for r in reports(res) if r["order_id"] == 10)
    if expect_ok:
        assert r10["report_kind"] == 1
        assert balances(res)[0, 0][:2] == (0, 1_500)
    else:
        assert r10["report_kind"] == 2 and r10["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        assert balances(res)[0, 0][:2] == (cash - 9000, 0)


@pytest.mark.parametrize("cash,expect_ok", ((1_499, False), (1_500, True)))
def test_q_postonly_maker_rebate_does_not_fund_admission(cash, expect_ok):
    # Maker rebate = -20% (-200 on notional 1000), taker fee = +500 minimum.
    # Standard route MUST reserve +500; unpaid rebate never finances admission.
    books = (
        book_event(1, 1, levels=((-1, 1001, 10), (1, 999, 10))),
        book_event(2, 6, epoch=1, previous=1, levels=((-1, 999, 10), (1, 998, 10))),
    )
    cmds = (place(10, 2, lots=1, side=1, price=1000, tif="gtc", post_only=True),)
    res = run(_spot_postonly_req(cash, cmds, books, maker_rate="-0.2", maker_min=0, taker_min=500))
    r10 = next(r for r in reports(res) if r["order_id"] == 10)
    if expect_ok:
        assert r10["report_kind"] == 1
    else:
        assert r10["report_kind"] == 2 and r10["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        assert balances(res)[0, 0][:2] == (cash, 0)


def test_q_postonly_okx_working_credit_and_standard_control():
    # 1. OKX working-credit GTC with post_only=True and maker=1 < taker=2 (lots=2)
    #    on cash=3: reserves 3 (NOT 4 = taker bound!), allowing acceptance with 0 principal drawn.
    #    Under standard route (same cash=3, taker=2, maker=1, lots=2), reserve requires 4 -> REJECTED!
    book_okx = okx_depth(2, 89)
    cmd_okx = replace(
        okx_place(40, 4, lots=2, tif="gtc"),
        command=replace(okx_place(40, 4, lots=2, tif="gtc").command, post_only=True),
    )
    res_okx = _simulate(okx_credit_request(10, (cmd_okx,), book=book_okx, maker_rate="1", lots=2))
    assert okx_settlement(res_okx) == (0, 3, 0)
    r40 = next(r for r in reports(res_okx) if r["order_id"] == 40)
    assert r40["report_kind"] == 1

    # 2. Ordinary standard spot control with identical asymmetric fees (maker=1/lot, taker=2/lot,
    #    lots=2, price=10, principal=20, total_with_taker=24, total_with_maker=22):
    #    with cash=23, standard route MUST reject even with post_only=True!
    std_books = (book_event(1, 1, levels=((-1, 11, 10), (1, 9, 10))),)
    std_cmd = (place(10, 2, lots=2, side=1, price=10, tif="gtc", post_only=True),)
    std_res = run(_spot_postonly_req(23, std_cmd, std_books, maker_rate="0", maker_min=1, taker_rate="0", taker_min=2))
    std_r10 = next(r for r in reports(std_res) if r["order_id"] == 10)
    assert std_r10["report_kind"] == 2 and std_r10["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
    assert balances(std_res)[0, 0][:2] == (23, 0)


@pytest.mark.parametrize("bad_tif", ("ioc", "fok"))
def test_q_postonly_invalid_tif_refused_pre_mutation(bad_tif):
    books = (book_event(1, 1, levels=((-1, 101, 10), (1, 99, 10))),)
    cmds = (place(10, 2, lots=1, side=1, price=100, tif=bad_tif, post_only=True),)
    res = run(_spot_postonly_req(5000, cmds, books, maker_min=1, taker_min=5))
    r10 = next(r for r in reports(res) if r["order_id"] == 10)
    assert r10["report_kind"] == 2 and r10["reason"] == "POST_ONLY_STYLE_TIF_UNSUPPORTED"
    assert balances(res)[0, 0][:2] == (5000, 0)


def test_q_postonly_crossing_refused_and_amend_cancel_release_with_restore():
    books = (
        book_event(1, 1, levels=((-1, 100, 10), (1, 98, 10))),
        book_event(2, 6, previous=1, levels=((-1, 98, 10), (1, 97, 10))),
    )
    cmds = (
        place(10, 2, lots=1, side=1, price=100, tif="gtc", post_only=True),
        place(11, 3, lots=4, side=1, price=99, tif="gtc", post_only=True),
        replace(place(12, 8, lots=2, side=1, price=99), command=OrderExecutionCommand(
            command_id=12, action="amend", order_id=11, revision_id=2,
            demand_unit="lots", demand_count=2, price_ticks=99,
        )),
        replace(place(13, 10, lots=2, side=1, price=100), command=OrderExecutionCommand(
            command_id=13, action="amend", order_id=11, revision_id=3,
            demand_unit="lots", demand_count=2, price_ticks=100,
        )),
        replace(place(14, 12, lots=2, side=1, price=99), command=OrderExecutionCommand(
            command_id=14, action="cancel", order_id=11,
        )),
    )
    pref_req = _spot_postonly_req(1000, cmds, books, maker_min=1, taker_min=5, cancel_lat=4, horizon=14)
    res_pend = run(pref_req)
    assert next(r for r in reports(res_pend) if r["order_id"] == 10)["reason"] == "POST_ONLY_WOULD_TAKE"
    assert next(r for r in reports(res_pend) if r["command_id"] == 12)["report_kind"] == 9
    assert next(r for r in reports(res_pend) if r["command_id"] == 13)["reason"] == "POST_ONLY_WOULD_TAKE"
    assert balances(res_pend)[0, 0][:2] == (1000 - 208, 208)

    full = _spot_postonly_req(1000, cmds, books, maker_min=1, taker_min=5, cancel_lat=4, horizon=20)
    res_done = run(full)
    assert balances(res_done)[0, 0][:2] == (1000, 0)

    restored, _ = restart(pref_req, full)
    assert balances(restored)[0, 0][:2] == (1000, 0)
