"""HP10 engines consume dated stress grids, native debt and owned quotes."""

from dataclasses import fields, replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import VENUE_LIQUIDATION_SEQUENCE_CAPABILITY
from quantbt.core.risk import (
    OKX_ACCOUNT_MARGIN_CAPABILITY, CollateralSchedule, CollateralTier, OkxAccountRiskProfileV1,
    OkxLoanScheduleV1, OkxSpotOffsetV1, OkxStressFrameV1, RiskProfile,
)
from quantbt.core.venue_liquidation import VenueLiquidationStepV1, bind_venue_liquidation_sequence
from quantbt.options.margin_grid import OkxBlack76OptionV1, OkxBlack76ShockV1, okx_black76_stress_frame
from tests.q12116.test_modeled_immediate_match_frontier import _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

from .test_binance_account_margin import loan_event, point as binance_point, portfolio
from .test_okx_options_margin import option_portfolio


def account_policy(*, cash=100, horizon=30, coin=0, events=(), offsets=(), modeled_grids=None):
    data = option_portfolio(cash=cash, horizon=horizon).financial
    orders = data.order_bundle
    old = orders.initial_risk.profiles[0]
    fx = (*data.fx, replace(data.fx[1], value=100.))
    anchor = replace(old.anchor, fx=fx)
    scenarios = tuple(replace(row, frame=replace(row.frame, fx=(
        *row.frame.fx, replace(fx[2], value={1: 104., 6: 120.}.get(row.scenario_id, 100.)),
    )), collateral_factors=(1., 1., 1.)) for row in orders.initial_risk.scenarios)
    grids = ((OkxStressFrameV1(anchor=anchor, scenarios=scenarios, deltas=(.5, None)),)
             if modeled_grids is None else modeled_grids(anchor, scenarios))
    policy = OkxAccountRiskProfileV1(
        **{row.name: getattr(old, row.name) for row in fields(RiskProfile)
           if row.name not in ("collateral", "method")},
        collateral=(*old.collateral, CollateralSchedule(2, (CollateralTier(None, 1.),))),
        source_sha256=old.source_sha256, policy_sha256=content_digest((grids, offsets)),
        units=old.units, grids=grids, spot_offsets=offsets, loans=(
            OkxLoanScheduleV1(currency=2, initial_rate=.25,
                               maintenance=(CollateralTier(1., .10), CollateralTier(None, .20))),
        ))
    initial = replace(orders.initial_risk, profiles=(policy,), scenarios=(), frame=grids[0].anchor)
    terminal = replace(initial, frame=replace(initial.frame, as_of=horizon))
    marks = grids[0].anchor.marks
    return FinancialExecutionRequestV1(financial=replace(data,
        currencies=(*data.currencies, replace(data.currencies[1], principal_limit=10)),
        carry_bundle=CarryBundle(events), risk_request=terminal, fx=fx, marks=marks,
        opening_balances=(*data.opening_balances, (0, 2, (coin, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(orders, initial_risk=initial)))


def okx_point(result):
    return result.portfolio_risk_snapshot(account=0, required_profile="okx_account_margin").actual


def test_okx_spot_offset_is_capped_by_native_delta_equity_and_policy_limit():
    offset = OkxSpotOffsetV1(unit_id=1, currency=2, maximum_spot_in_use=.75)
    result = okx_point(_simulate(account_policy(coin=1, offsets=(offset,))))
    assert result.grid_as_of_ns == 0
    assert dict(result.venue_components)["unit_1_spot_in_use"] == .75
    assert result.maintenance_margin == 17.5
    assert result.initial_margin == pytest.approx(22.75)
    assert result.position_lots == ((0, -2), (1, 1))
    assert result.eligible_collateral == 180.


def test_okx_mr8_checks_proposed_loan_and_clears_actual_margin_on_repay():
    terms = loan_event(80, 1, "borrow_terms", (0, 2, 10, 0, 10, 0, 1000))
    once = loan_event(81, 2, "borrow", (0, 2, 1))
    excess = loan_event(82, 3, "borrow", (0, 2, 2))
    repay = loan_event(83, 7, "repay", (0, 2, 1, 1, 0))
    first = _simulate(account_policy(events=(terms, once, excess)))
    point = okx_point(first)
    debt, = [row for row in _rows(first, "account.terminal_balances") if row["currency"] == 2]
    assert debt["principal"] == 1
    assert dict(point.venue_components)["MR8_IM_usd"] == 25.
    assert dict(point.venue_components)["MR8_MM_usd"] == 10.
    assert (point.initial_margin, point.maintenance_margin) == (57.5, 35.)
    paid = _simulate(account_policy(events=(terms, once, excess, repay)))
    assert dict(okx_point(paid).venue_components)["MR8_IM_usd"] == 0.
    assert okx_point(paid).maintenance_margin == 25.


def dynamic_frames(anchor, scenarios, *, late=False):
    def grid(at, forward, revision):
        obs = FinancialPrice(forward, at, at, revision=revision, maximum_age_ns=1000)
        option = OkxBlack76OptionV1(instrument=0, strike=100., expiry_ns=10**16, right="call",
            forward=obs, volatility=replace(obs, value=0., available_at=at + int(late)),
            annual_rate=replace(obs, value=0.), mark_revision=revision)
        grid_anchor = replace(anchor, as_of=at)
        rows = tuple(replace(row, frame=replace(row.frame, as_of=at)) for row in scenarios)
        return okx_black76_stress_frame(grid_anchor, rows, (option,),
            tuple(OkxBlack76ShockV1(scenario_id=i, instrument=0, forward_multiplier=m)
                  for i, m in enumerate((1.05, 1., 1.1, 1., 1., 1.2, 1.), 1)))
    return grid(0, 110., 1), grid(12, 120., 2)


def test_okx_model_clock_switches_stress_grid_only_on_committed_mark_and_cold_restore():
    mark = replace(loan_event(88, 12, "mark", (0, 1000)), revision=2, reference="20")
    initial = account_policy(horizon=11, modeled_grids=dynamic_frames)
    final = account_policy(events=(mark,), modeled_grids=dynamic_frames)
    assert OKX_ACCOUNT_MARGIN_CAPABILITY in final.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(initial) as owner:
        _advance(owner)
        before = okx_point(owner.result())
        assert before.grid_as_of_ns == 0 and before.economic_nav == 80.
        packet = owner.checkpoint(caller_schema="test.okx.grid", caller_state=b"grid-zero")
    cold, state = NativeFinancialStreamSessionV2.restore(initial, packet, expected_sha256=sha256(packet).hexdigest(),
                                                         caller_schema="test.okx.grid")
    with cold:
        assert state == b"grid-zero"
        cold.append(final, expected_generation=0)
        _advance(cold)
        later = okx_point(cold.result(finalize=True))
    assert later.grid_as_of_ns == 12 and later.economic_nav == 60.
    assert later.maintenance_margin > before.maintenance_margin
    with pytest.raises(ValueError, match="available, fresh observation"):
        account_policy(modeled_grids=lambda a, s: dynamic_frames(a, s, late=True))


def liquidation(*, cash, replacement=False):
    quotes = (_quote(90, 9, -1, 2, 100),) if replacement else ()
    root = portfolio(cash=cash, positions=((0, 10),), quote_haircut=.82, quotes=quotes)
    steps = tuple(VenueLiquidationStepV1(quote=replace(_quote(order, at - 2, -1, 2, 100), maximum_age_ns=5),
        at_ns=at, check_event_id=900 + order, order_id=order, task_id=order, command_id=order,
        maximum_lots=2) for at, order in ((10, 51), (20, 52)))
    return bind_venue_liquidation_sequence(root, source_id=1200, account=0, steps=steps)


@pytest.mark.parametrize("cash,replacement,orders,lots", (
    (5, False, (51,), 8), (2, False, (51, 52), 6), (2, True, (52,), 8),
))
def test_closeout_sequence_rechecks_pool_and_uses_only_the_declared_quote(cash, replacement, orders, lots):
    request = liquidation(cash=cash, replacement=replacement)
    assert VENUE_LIQUIDATION_SEQUENCE_CAPABILITY in request.handshake.required_capabilities
    result = _simulate(request)
    assert tuple(row[0] for row in _fills(result)) == orders
    assert binance_point(result).position_lots == ((0, lots),)


def test_due_grid_without_its_mark_fails_closed():
    result = _simulate(account_policy(horizon=13, modeled_grids=dynamic_frames))
    risk = okx_point(result)
    assert not risk.available
    assert risk.grid_as_of_ns is None


def test_second_venue_liquidation_step_reads_debit_from_first_ioc():
    from quantbt.core.order_execution import OrderExecutionFee

    root = liquidation(cash=5)
    data = root.financial
    orders = data.order_bundle
    primary, *other = orders.instruments
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="0", minimum_count=1)
    book = replace(orders, instruments=(replace(primary, taker_fees=(fee,)), *other))
    request = replace(root, financial=replace(data, order_bundle=book))
    result = _simulate(request)
    assert tuple(row[0] for row in _fills(result)) == (51, 52)
    assert binance_point(result).position_lots == ((0, 6),)
    assert [(fee["currency"], fee["count"]) for fee in _rows(result, "account.fees")] == [(1, 1), (1, 1)]


def test_ordinary_gross_maintenance_quote_cause_keeps_its_existing_contract():
    from quantbt.core.order_maintenance import maintenance_check
    from tests.q12116.test_oma_ordinary_margin import gross

    quote = replace(_quote(7, 9, -1, 2, 100), maximum_age_ns=5)
    root = gross((), (quote,), opening_lots=10).financial
    check = maintenance_check(event_id=501, source_id=701, source_sequence=0, at=10,
        account=0, symbol=0, order_id=51, task_id=51, command_id=51, maximum_lots=2,
        limit_ticks=100, causes=(quote.event_id,))
    book = replace(root.order_bundle, profile=replace(root.order_bundle.profile, submit_latency_ns=0))
    request = FinancialExecutionRequestV1(financial=replace(root, order_bundle=book,
        opening_balances=((0, 1, (10, 0, 0, 0, 0, 0, 0)),), carry_bundle=CarryBundle((check,))))
    assert VENUE_LIQUIDATION_SEQUENCE_CAPABILITY not in request.handshake.required_capabilities
    assert _fills(_simulate(request)) == [(51, 0, 10, -2, "100")]


def test_okx_reports_held_spot_offset_and_bounds_working_orders_by_derivatives():
    from tests.q12116.test_modeled_immediate_match_frontier import _command

    offset = OkxSpotOffsetV1(unit_id=1, currency=2, maximum_spot_in_use=.75)
    root = account_policy(coin=1, offsets=(offset,))
    data = root.financial
    command = _command(40, 1, 0, -1, 1, 10)
    open_book = replace(data.order_bundle, scheduled_commands=(command,))
    working = _simulate(FinancialExecutionRequestV1(financial=replace(data, order_bundle=open_book)))
    projected = working.portfolio_risk_snapshot(account=0, required_profile="okx_account_margin")
    assert projected.actual.maintenance_margin == 25.
    assert dict(projected.actual.venue_components)["unit_1_spot_in_use"] == 0.
    assert projected.declared_all_completed.values.maintenance_margin == 34.5


def test_okx_black76_builder_reprices_volatility_with_observed_inputs():
    request = option_portfolio().financial
    risk = request.order_bundle.initial_risk
    atm = FinancialPrice(100., 0, 0, maximum_age_ns=1000)
    option = OkxBlack76OptionV1(instrument=0, strike=100., expiry_ns=31_536_000_000_000_000, right="call",
        forward=atm, volatility=replace(atm, value=.2), annual_rate=replace(atm, value=0.), mark_revision=1)
    scenarios = risk.scenarios[:1]
    grid = okx_black76_stress_frame(risk.frame, scenarios, (option,),
        (OkxBlack76ShockV1(scenario_id=scenarios[0].scenario_id, instrument=0, volatility_shift=.2),))
    assert grid.anchor.marks[0].value == pytest.approx(7.965567455405804)
    assert grid.scenarios[0].frame.marks[0].value == pytest.approx(15.851941887820605)
    assert grid.deltas[0] == pytest.approx(.539827837277029)
    base_grid = okx_black76_stress_frame(risk.frame, scenarios, (replace(option, premium_unit="base"),),
        (OkxBlack76ShockV1(scenario_id=scenarios[0].scenario_id, instrument=0, volatility_shift=.2),))
    assert base_grid.anchor.marks[0].value == pytest.approx(.07965567455405804)
    assert base_grid.scenarios[0].frame.marks[0].value == pytest.approx(.15851941887820605)
    assert base_grid.deltas[0] is None
