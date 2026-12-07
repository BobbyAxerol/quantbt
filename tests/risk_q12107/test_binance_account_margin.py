"""Binance unified-account components with native custody, orders and loan authority."""

from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_hedge import COIN_M_HEDGE_CAPABILITY, funding_entitlement_by_side, hedge_order_sides
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.risk import (
    BINANCE_ACCOUNT_MARGIN_CAPABILITY,
    BINANCE_COIN_FUNDING_CAPABILITY,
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


def test_working_spot_open_loss_uses_combined_tiers_at_each_completion_and_restore():
    first = spot_order(1)
    second = replace(first, event_id=10020, source_id=20020,
                     command=replace(first.command, command_id=20, order_id=20, task_id=20))

    def tiered_book(horizon):
        quotes = tuple(replace(_quote(i, at, 1, 1, 100), symbol=2)
                       for i, at in enumerate((10, 20), start=1) if at <= horizon)
        data = portfolio(commands=(first, second), quotes=quotes, horizon=horizon, quote_haircut=1.).financial
        book = data.order_bundle
        profile, = book.initial_risk.profiles
        collateral = (*profile.collateral[:2], CollateralSchedule(2, (
            CollateralTier(100., 1.), CollateralTier(None, .5),
        )))
        profile = replace(profile, collateral=collateral,
                          policy_sha256=content_digest((profile.policy_sha256, collateral)))
        return FinancialExecutionRequestV1(financial=replace(data,
            order_bundle=replace(book, initial_risk=replace(book.initial_risk, profiles=(profile,))),
            risk_request=replace(data.risk_request, profiles=(profile,))))

    def check_risk(result, *, equity, open_loss, masks):
        snapshot = result.portfolio_risk_snapshot(account=0, required_profile="binance_account_margin")
        components = dict(snapshot.actual.venue_components)
        assert components["equity_before_open_loss_usd"] == pytest.approx(equity)
        assert components["open_loss_usd"] == pytest.approx(open_loss)
        assert snapshot.actual.eligible_collateral == pytest.approx(950.8)
        assert {row.mask: row.values.eligible_collateral
                for row in snapshot.declared_completion_paths} == pytest.approx(dict.fromkeys(masks, 950.8))

    prefix, partial, final = (tiered_book(horizon) for horizon in (5, 15, 25))
    schema = "test.binance.spot-tiers"
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        working = owner.result()
        assert [_order_state(working, order)[:3] for order in (10, 20)] == [(0, 1, "Working")] * 2
        # Both buys pay 200.20 USD. The two BTC lots are worth 100 + 50 USD across the tiers.
        check_risk(working, equity=1001., open_loss=50.2, masks=(0, 1, 2, 3))
        packet = owner.checkpoint(caller_schema=schema, caller_state=b"two pending spot buys")
    cold, state = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=schema)
    with cold:
        assert state == b"two pending spot buys"
        check_risk(cold.result(), equity=1001., open_loss=50.2, masks=(0, 1, 2, 3))
        cold.append(partial, expected_generation=0)
        _advance(cold)
        # One completed buy occupies the first tier while the second is still working.
        check_risk(cold.result(), equity=1000.9, open_loss=50.1, masks=(0, 1))
        cold.append(final, expected_generation=1)
        _advance(cold)
        resumed = cold.result(finalize=True)
    for result in (_simulate(final), resumed):
        check_risk(result, equity=950.8, open_loss=0., masks=(0,))
        assert [_order_state(result, order)[:3] for order in (10, 20)] == [(1, 0, "Terminal")] * 2
        assert [(row["currency"], row["available"], row["reserved"])
                for row in _rows(result, "account.terminal_balances")] == [(1, 800, 0), (2, 2, 0)]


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


def coin_m_portfolio():
    from quantbt.core.risk import MaintenanceTierV1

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
    return FinancialExecutionRequestV1(financial=replace(data, instruments=instruments, currencies=currencies,
        opening_positions=((0, 1, 100, 50_000., 0),),
        opening_balances=((0, 1, (1000, 0, 0, 0, 0, 0, 0)), (0, 2, (10_000, 0, 0, 0, 0, 0, 0))),
        order_bundle=book, risk_request=terminal, marks=marks, fx=fx))


def test_coin_m_holding_uses_coin_notional_tiers_and_index_inside_unified_admission():
    from quantbt.core.risk import BINANCE_COIN_MARGIN_CAPABILITY

    request = coin_m_portfolio()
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


def coin_market(*, tif=None, horizon=30, cash=1000, coin_cash=10_000, closeout=False, quote=True):
    from quantbt.core.order_execution import OrderExecutionFee

    data = coin_m_portfolio().financial
    book = data.order_bundle
    fee = OrderExecutionFee(currency=2, basis="quote_notional", rate=".004", minimum_count=0)
    binding = replace(book.instruments[0], symbol=1, instrument=1, lower_price_ticks=40_000,
                      upper_price_ticks=40_000, maker_fees=(fee,), taker_fees=(fee,))
    orders = ()
    if tif is not None:
        reduce = _command(41, 10, 0, -1, 2, 40_000, tif=tif, reduce_only=True)
        orders = (replace(reduce, command=replace(reduce.command, symbol=1)),)
    events = ()
    if closeout:
        events = (maintenance_check(event_id=52, source_id=9052, source_sequence=0,
            at=10, account=0, symbol=1, order_id=52, task_id=52, command_id=52,
            maximum_lots=2, limit_ticks=40_000),)
    quotes = (replace(_quote(1, 10, -1, 2, 40_000), symbol=1),) if quote else ()
    book = replace(book, instruments=(binding,), scheduled_commands=orders, opportunities=quotes)
    balances = ((0, 1, (cash, 0, 0, 0, 0, 0, 0)), (0, 2, (coin_cash, 0, 0, 0, 0, 0, 0)))
    return FinancialExecutionRequestV1(financial=replace(data, as_of=horizon, order_bundle=book,
        opening_balances=balances, risk_request=replace(data.risk_request, frame=replace(
            data.risk_request.frame, as_of=horizon)), carry_bundle=CarryBundle(events)))


@pytest.mark.parametrize("closeout,order,cash,coin_cash", ((False, 41, 1000, 10_000), (True, 52, 0, 5140)))
def test_coin_m_fixed_tick_ioc_books_inverse_realized_cash_and_rate_fee(closeout, order, cash, coin_cash):
    from quantbt.core.risk import BINANCE_COIN_IOC_CAPABILITY

    kwargs = dict(tif=None if closeout else "ioc", cash=cash, coin_cash=coin_cash, closeout=closeout)
    prefix = coin_market(horizon=5, quote=False, **kwargs)
    final = coin_market(**kwargs)
    assert BINANCE_COIN_IOC_CAPABILITY in final.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        packet = owner.checkpoint(caller_schema="test.binance.coin-m", caller_state=b"before-ioc")
    cold, state = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="test.binance.coin-m")
    with cold:
        assert state == b"before-ioc"
        cold.append(final, expected_generation=0)
        _advance(cold)
        result = cold.result(finalize=True)
    assert _fills(result) == [(order, 0, 10, -2, "40000")]
    assert point(result).position_lots == ((1, 98),)
    # Native realized PnL is -.001 BTC, fees are .00002 BTC.
    coin, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 2]
    assert (coin["available"], coin["reserved"]) == (coin_cash - 102, 0)
    assert [(fee["currency"], fee["count"]) for fee in _rows(result, "account.fees")] == [(2, 2)]


def test_coin_m_model_rejects_resting_order_until_inverse_price_bounds_are_qualified():
    result = _simulate(coin_market(tif="gtc"))
    assert _fills(result) == []
    assert "INVERSE_REQUIRES_VENUE_FIXED_LOT_IMMEDIATE" in result.native.order_execution.report_reasons


@pytest.mark.parametrize("known_at", (6, 11), ids=("at-fixing", "late-fixing"))
def test_coin_m_funding_uses_fixed_inverse_face_value_and_books_correction_once(known_at):
    fixing = CarryEvent(201, "funding_entitlement", (0, 1, 100), 6, known_at, 1501, 0,
                        reference="40000")
    bill_at = max(8, known_at + 1)
    bill = CarryEvent(202, "funding_payment", (201,), 8, bill_at, 1501, 1, rate=".004", causes=(201,))
    correction = CarryEvent(203, "funding_correction", (202,), 14, 15, 1501, 2,
                            rate=".008", revision=1, causes=(202,))

    def at(horizon):
        body = coin_market(tif="ioc", horizon=horizon, quote=horizon >= 10).financial
        if horizon < 10:
            body = replace(body, order_bundle=replace(body.order_bundle, scheduled_commands=()))
        events = tuple(row for row in (fixing, bill, correction) if row.available_at <= horizon)
        return FinancialExecutionRequestV1(financial=replace(body, carry_bundle=CarryBundle(events)))

    prefix, final = at(7), at(18)
    assert BINANCE_COIN_FUNDING_CAPABILITY in final.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema="test.binance.coin-funding", caller_state=b"before payment")
    cold, caller = NativeFinancialStreamSessionV2.restore(prefix, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="test.binance.coin-funding")
    with cold:
        assert caller == b"before payment"
        cold.append(final, expected_generation=0)
        _advance(cold)
        completed = cold.result(finalize=True)
    for result in (completed, _simulate(final)):
        assert _fills(result) == [(41, 0, 10, -2, "40000")]
        assert point(result).position_lots == ((1, 98),)
        entitlement, = _rows(result, "carry.entitlements")
        assert (entitlement["entitlement_id"], entitlement["instrument"], entitlement["lots"]) == (201, 1, 100)
        payment, = _rows(result, "carry.funding_payments")
        assert (payment["payment_id"], payment["amount"], payment["revision"]) == (202, -200, 1)
        # 100 lots × $100 ÷ $40,000 = .25 coin at fixing. The .004 bill is
        # −100 atoms and the .008 revision adds −100. Later fill costs 102.
        postings = [row for row in _rows(result, "account.operations") if row.get("channel") == "Funding"]
        assert [(row["currency"], row["count"], row["economic_at"], row["available_at"]) for row in postings] == [
            (2, -100, 8, bill_at), (2, -100, 14, 15),
        ]
        cash = {row["currency"]: row["available"] for row in _rows(result, "account.terminal_balances")}
        assert cash == {1: 1000, 2: 9698}


@pytest.mark.parametrize("known_at", (9, 16), ids=("at-fixing", "late-fixing"))
def test_coin_m_explicit_sides_share_gross_margin_and_fund_at_fixed_side_lots(known_at):
    from quantbt.core.order_execution import OrderExecutionFee

    data = coin_market(quote=False).financial
    old_book = data.order_bundle
    previous = old_book.initial_risk.profiles[0]
    futures = (replace(previous.futures[1], schedule=replace(previous.futures[1].schedule, instrument=0)),)
    collateral = (previous.collateral[0], replace(previous.collateral[2], currency=1))
    profile = replace(previous, futures=futures, loans=(), collateral=collateral,
                      policy_sha256=content_digest((futures, collateral, "shared-gross-coin-hedge")))
    marks, fx = (data.marks[1],), (data.fx[0], data.fx[2])
    initial = replace(old_book.initial_risk, frame=replace(old_book.initial_risk.frame, marks=marks, fx=fx),
                      profiles=(profile,))
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate=".004", minimum_count=0)
    binding = replace(old_book.instruments[0], symbol=0, instrument=0, maker_fees=(fee,), taker_fees=(fee,))
    orders = (_command(40, 3, 0, 1, 3, 40000, tif="ioc"), _command(41, 6, 0, -1, 2, 40000, tif="ioc"),
              _command(42, 14, 0, -1, 1, 40000, tif="ioc", reduce_only=True))
    quotes = (_quote(4, 3, 1, 3, 40000), _quote(5, 6, -1, 2, 40000), _quote(6, 14, -1, 1, 40000))
    setup = hedge_order_sides(account=0, symbol=0, started_at=old_book.started_at,
                              sides=((40, "long"), (41, "short"), (42, "long")))
    fixings = tuple(funding_entitlement_by_side(
        CarryEvent(event, "funding_entitlement", (0, 0, lots), 9, known_at, 1600, seq, reference="40000"), side,
    ) for seq, (event, side, lots) in enumerate(((201, "long", 3), (202, "short", -2))))
    bill_at = max(10, known_at + 1)
    payments = tuple(CarryEvent(203 + seq, "funding_payment", (entitlement,), 10, bill_at, 1600, seq + 2,
                               causes=(entitlement,), rate=".004") for seq, entitlement in enumerate((202, 201)))

    def at(horizon):
        book = replace(old_book, instruments=(binding,), initial_risk=initial,
                       scheduled_commands=tuple(row for row in orders if row.available_at <= horizon),
                       opportunities=tuple(row for row in quotes if row.available_at <= horizon))
        rows = tuple(row for row in (setup, *fixings, *payments) if row.available_at <= horizon)
        return FinancialExecutionRequestV1(financial=replace(data, as_of=horizon,
            instruments=(replace(data.instruments[1], settlement=1),), currencies=(data.currencies[0], data.currencies[2]),
            marks=marks, fx=fx, risk_request=replace(initial, frame=replace(initial.frame, as_of=horizon)),
            opening_positions=(), opening_balances=((0, 1, (10000, 0, 0, 0, 0, 0, 0)),),
            order_bundle=book, carry_bundle=CarryBundle(rows)))

    prefix, final = at(12), at(23)
    assert COIN_M_HEDGE_CAPABILITY in final.handshake.required_capabilities
    assert BINANCE_COIN_FUNDING_CAPABILITY in final.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        initial_risk = point(owner.result())
        assert initial_risk.initial_margin == pytest.approx(51.25)
        assert initial_risk.maintenance_margin == pytest.approx(2.5625)
        assert initial_risk.position_lots == ((0, 1),)
        assert [(row.instrument, row.position_side, row.lots) for row in initial_risk.position_side_lots] == [
            (0, "long", 3), (0, "short", -2),
        ]
        packet = owner.checkpoint(caller_schema="test.coin.side", caller_state=b"two open sides")
    cold, caller = NativeFinancialStreamSessionV2.restore(prefix, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="test.coin.side")
    with cold:
        assert caller == b"two open sides"
        cold.append(final, expected_generation=0)
        _advance(cold)
        restored = cold.result(finalize=True)
    for result in (restored, _simulate(final)):
        fills = [row for row in _rows(result, "account.operations")
                 if row["kind"] == "PositionFillBySide" and row["parent_row"] is None]
        assert [(row["correlation_id"], row["account"], row["economic_at"], row["position_side"],
                 row["lots"], row["price"]) for row in fills] == [
            (40, 0, 3, "long", 3, "40000"),
            (41, 0, 6, "short", -2, "40000"),
            (42, 0, 14, "long", -1, "40000"),
        ]
        assert [(row["position_side"], row["lots"]) for row in _rows(result, "account.terminal_positions")] == [
            ("long", 2), ("short", -2),
        ]
        assert {row["position_side"]: row["lots"] for row in _rows(result, "carry.entitlements")} == {"long": 3, "short": -2}
        assert {row["entitlement"]: row["amount"] for row in _rows(result, "carry.funding_payments")} == {201: -3, 202: 2}
        risk = point(result)
        assert risk.initial_margin == pytest.approx(41.)
        assert risk.maintenance_margin == pytest.approx(2.05)
        assert risk.position_lots == ((0, 0),)
        assert [(row.instrument, row.position_side, row.lots) for row in risk.position_side_lots] == [
            (0, "long", 2), (0, "short", -2),
        ]
        wallet, = _rows(result, "account.terminal_balances")
        assert wallet["available"] == 9993
        assert [row["count"] for row in _rows(result, "account.fees")] == [3, 2, 1]


def banded_coin(*, horizon=30, second_fill=True, buy=False):
    data = coin_market(horizon=horizon, quote=False).financial
    book = data.order_bundle
    binding = replace(book.instruments[0], lower_price_ticks=35_000, upper_price_ticks=44_000)
    place = _command(41, 1, 0, 1 if buy else -1, 2 if buy else 4, 44_000 if buy else 39_000)
    place = replace(place, command=replace(place.command, symbol=1))
    orders, quotes = (place,), ()
    if not buy:
        quotes = (replace(_quote(11, 5, -1, 2, 39_000), symbol=1),)
        if second_fill:
            amend = _command(42, 8, 0, -1, 4, 41_000)
            amend = replace(amend, command=OrderExecutionCommand(command_id=42, action="amend", order_id=41,
                price_ticks=41_000, demand_count=4, demand_unit="lots", revision_id=2))
            cancel = _command(43, 18, 0, -1, 1, 41_000)
            cancel = replace(cancel, command=OrderExecutionCommand(command_id=43, action="cancel", order_id=41))
            orders += (amend, cancel)
            quotes += (replace(_quote(12, 9, -1, 1, 40_000), symbol=1),
                       replace(_quote(13, 10, -1, 1, 42_000), symbol=1))
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=replace(
        book, instruments=(binding,), scheduled_commands=orders, opportunities=quotes)))


def test_banded_coin_gtc_uses_reciprocal_fee_bound_at_buy_floor():
    from quantbt.core.risk import BINANCE_COIN_BAND_CAPABILITY

    request = banded_coin(buy=True)
    assert BINANCE_COIN_BAND_CAPABILITY in request.handshake.required_capabilities
    result = _simulate(request)
    assert _order_state(result, 41)[:3] == (0, 2, "Working")
    coin, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 2]
    # Fee per lot at 35,000 rounds up to two coin counts for the split bound.
    assert (coin["available"], coin["reserved"]) == (9996, 4)


def test_banded_coin_gtc_partial_amend_cancel_and_cold_restore():
    prefix = banded_coin(horizon=7, second_fill=False)
    final = banded_coin()
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        assert _fills(owner.result()) == [(41, 0, 5, -2, "39000")]
        checkpoint = owner.checkpoint(caller_schema="test.coin.band", caller_state=b"partial")
    cold, caller = NativeFinancialStreamSessionV2.restore(prefix, checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="test.coin.band")
    with cold:
        assert caller == b"partial"
        cold.append(final, expected_generation=0)
        _advance(cold)
        completed = cold.result(finalize=True)
    assert _fills(completed) == [(41, 0, 5, -2, "39000"), (41, 0, 10, -1, "42000")]
    assert _order_state(completed, 41)[:3] == (3, 0, "Terminal")
    coin, = [row for row in _rows(completed, "account.terminal_balances") if row["currency"] == 2]
    assert (coin["available"], coin["reserved"]) == (9846, 0)
    assert point(completed).position_lots == ((1, 97),)
