"""Binance unified-account components with native custody, orders and loan authority."""

from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.risk import (
    BINANCE_ACCOUNT_MARGIN_CAPABILITY,
    BinanceAccountRiskProfileV1,
    BinanceFuturesMarginV1,
    BinanceLoanMarginV1,
    CollateralSchedule,
    CollateralTier,
    MarginParameters,
    RiskProfile,
)
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state

from .test_venue_linear_admission import model


def portfolio(*, cash=1000, btc=0, positions=(), marks=(100, 100), commands=(), quotes=(), events=(),
              quote_haircut=.99, horizon=30, debt=0, interest=0):
    data = gross((), horizon=horizon).financial
    book = data.order_bundle
    first, = book.instruments
    second = replace(first, symbol=1, instrument=1)
    spot = replace(first, symbol=2, kind="spot", instrument=None, base=2, quote=1)
    prices = tuple(replace(data.marks[0], value=float(mark)) for mark in marks)
    fx = (data.fx[0], replace(data.fx[1], value=1.001), replace(data.fx[1], value=100))
    schedule = model("binance").maintenance_schedule
    futures = tuple(BinanceFuturesMarginV1(schedule=replace(schedule, instrument=i), initial_rate=.1)
                    for i in range(2))
    collateral = tuple(CollateralSchedule(i, (CollateralTier(None, factor),))
                       for i, factor in enumerate((1., quote_haircut, .95)))
    attrs = {row.name: getattr(book.initial_risk.profiles[0], row.name) for row in fields(RiskProfile)
             if row.name not in ("method", "collateral", "margin")}
    profile = BinanceAccountRiskProfileV1(
        **attrs, collateral=collateral, margin=MarginParameters(0., 0.),
        source_sha256=schedule.manifest_sha256, policy_sha256=content_digest((futures, collateral, "HP9c")),
        futures=futures, loans=(BinanceLoanMarginV1(currency=2, initial_rate=.5, maintenance_rate=.1),),
    )
    initial = replace(book.initial_risk, profiles=(profile,),
                      frame=replace(book.initial_risk.frame, marks=prices, fx=fx))
    terminal = replace(initial, frame=replace(initial.frame, as_of=horizon))
    book = replace(book, instruments=(first, second, spot), scheduled_commands=commands, opportunities=quotes,
                   initial_risk=initial, profile=replace(book.profile, submit_latency_ns=0))
    component = replace(data, fx=fx, marks=prices, instruments=data.instruments * 2, order_bundle=book,
        currencies=(*data.currencies, replace(data.currencies[1], principal_limit=10)),
        opening_positions=tuple((0, instrument, lots, 100., 0) for instrument, lots in positions),
        opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)), (0, 2, (btc, 0, 0, debt, interest, 0, 0))),
        risk_request=terminal, carry_bundle=CarryBundle(events))
    return FinancialExecutionRequestV1(financial=component)


def point(result):
    return result.portfolio_risk_snapshot(account=0, required_profile="binance_account_margin").actual


def test_account_rollup_nets_asset_upl_and_debt_before_collateral_and_sums_margin():
    result = _simulate(portfolio(cash=1000, btc=3, debt=1, interest=1, positions=((0, 2), (1, -1)),
                                 marks=(110, 90)))
    risk = point(result)
    assert risk.eligible_collateral == pytest.approx(1115.7197)
    assert risk.initial_margin == pytest.approx(131.031)
    assert risk.maintenance_margin == pytest.approx(21.24124)
    assert dict(risk.venue_components) == pytest.approx({
        "equity_before_open_loss_usd": 1115.7197, "open_loss_usd": 0.,
        "futures_initial_margin_usd": 31.031, "futures_maintenance_margin_usd": 1.24124,
        "loan_initial_margin_usd": 100., "loan_maintenance_margin_usd": 20.,
    })


def spot_order(quantity=3):
    command = _command(10, 1, 0, 1, quantity, 100)
    return replace(command, command=replace(command.command, symbol=2))


def test_working_open_loss_is_removed_at_spot_fill_and_survives_cold_restore():
    order = spot_order()
    initial = portfolio(commands=(order,), horizon=5)
    quote = replace(_quote(1, 10, 1, 3, 100), symbol=2)
    suffix = portfolio(commands=(order,), quotes=(quote,))
    assert BINANCE_ACCOUNT_MARGIN_CAPABILITY in initial.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(initial) as owner:
        _advance(owner)
        working = owner.result()
        assert _order_state(working, 10)[:3] == (0, 3, "Working")
        assert dict(point(working).venue_components)["open_loss_usd"] == pytest.approx(12.297)
        assert point(working).eligible_collateral == pytest.approx(978.693)
        packet = owner.checkpoint(caller_schema="test.binance.account", caller_state=b"spot-working")
    cold, caller = NativeFinancialStreamSessionV2.restore(initial, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="test.binance.account")
    with cold:
        assert caller == b"spot-working"
        assert point(cold.result()) == point(working)
        cold.append(suffix, expected_generation=0)
        _advance(cold)
        filled = cold.result(finalize=True)
        assert _order_state(filled, 10)[:3] == (3, 0, "Terminal")
        assert dict(point(filled).venue_components)["open_loss_usd"] == 0
        assert point(filled).eligible_collateral == pytest.approx(978.693)
        assert [(row["currency"], row["available"], row["reserved"])
                for row in _rows(filled, "account.terminal_balances")] == [(1, 700, 0), (2, 3, 0)]


def loan_event(i, at, kind, payload):
    return CarryEvent(event_id=i, source_id=9000 + i, source_sequence=0, kind=kind, payload=payload,
                      economic_at=at, available_at=at, received_at=at)


def test_explicit_borrow_checks_account_margin_before_posting_new_principal():
    events = (loan_event(50, 1, "borrow_terms", (0, 2, 10, 0, 10, 0, 1000)),
              loan_event(51, 2, "borrow", (0, 2, 1)),
              loan_event(52, 3, "borrow", (0, 2, 2)))
    result = _simulate(portfolio(cash=100, events=events))
    debt, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 2]
    assert (debt["available"], debt["principal"]) == (1, 1)
    assert point(result).initial_margin == 50.
    assert point(result).maintenance_margin == 10.


@pytest.mark.parametrize("cash,lots", ((5, 8), (6, 10)))
def test_explicit_liquidation_ioc_uses_binance_105_percent_threshold(cash, lots):
    authority = maintenance_check(event_id=51, source_id=9051, source_sequence=0,
        at=10, account=0, symbol=0, order_id=51, task_id=51, command_id=51, maximum_lots=2, limit_ticks=100)
    result = _simulate(portfolio(cash=cash, quote_haircut=.82, positions=((0, 10),),
        quotes=(_quote(1, 10, -1, 2, 100),), events=(authority,)))
    assert point(result).position_lots == ((0, lots),)
    assert _fills(result) == ([(51, 0, 10, -2, "100")] if lots == 8 else [])


def test_coin_m_holding_uses_coin_notional_tiers_and_index_inside_unified_admission():
    from quantbt.core.risk import BINANCE_COIN_MARGIN_CAPABILITY, MaintenanceTierV1

    base = portfolio(cash=1000)
    data = base.financial
    book = data.order_bundle
    original = book.initial_risk.profiles[0]
    first, second = original.futures
    schedule = replace(second.schedule, basis="inverse_settlement_notional", tiers=(
        MaintenanceTierV1(.20, .005), MaintenanceTierV1(1., .01, .001),
    ))
    profile = replace(original, futures=(first, replace(second, schedule=schedule)),
                      policy_sha256=content_digest((original.policy_sha256, schedule)))
    currencies = (*data.currencies[:2], replace(data.currencies[2], quantum="0.00001", principal_limit=0))
    instruments = (data.instruments[0], replace(data.instruments[1], settlement=2, product="inverse", multiplier="100"))
    marks = (data.marks[0], replace(data.marks[1], value=40_000.))
    fx = (*data.fx[:2], replace(data.fx[2], value=41_000.))
    initial = replace(book.initial_risk, profiles=(profile,), frame=replace(book.initial_risk.frame, marks=marks, fx=fx))
    terminal = replace(initial, frame=replace(initial.frame, as_of=data.as_of))
    first_market, _, spot = book.instruments
    add = _command(42, 1, 0, 1, 1, 100)
    book = replace(book, initial_risk=initial, instruments=(first_market, spot), scheduled_commands=(add,),
                   opportunities=(_quote(1, 10, 1, 1, 100),))
    request = FinancialExecutionRequestV1(financial=replace(data, instruments=instruments, currencies=currencies,
        opening_positions=((0, 1, 100, 50_000., 0),),
        opening_balances=((0, 1, (1000, 0, 0, 0, 0, 0, 0)), (0, 2, (10_000, 0, 0, 0, 0, 0, 0))),
        order_bundle=book, risk_request=terminal, marks=marks, fx=fx))
    assert BINANCE_COIN_MARGIN_CAPABILITY in request.handshake.required_capabilities
    result = _simulate(request)
    assert _fills(result) == [(42, 0, 10, 1, "100")]
    risk = point(result)
    # Inverse UPL: 100*100*(1/50000-1/40000) = -.05 BTC.
    # Coin IM: .25*.1, coin MM: .25*.01-.001 before the distinct index conversion.
    assert risk.eligible_collateral == pytest.approx(1000 * 1.001 * .99 + .05 * 41_000 * .95)
    assert risk.initial_margin == pytest.approx(.025 * 41_000 + 10 * 1.001)
    assert risk.maintenance_margin == pytest.approx(.0015 * 41_000 + .4 * 1.001)
    assert risk.position_lots == ((0, 1), (1, 100))
    assert risk.venue_policy == "binance_account_usdm_coinm_spot_margin_v1"
