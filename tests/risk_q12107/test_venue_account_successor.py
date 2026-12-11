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


def test_okx_deep_otm_scenario_keeps_native_margin_available():
    def grids(anchor, scenarios):
        forward = FinancialPrice(27_100., 0, 0, revision=1, maximum_age_ns=1000)
        option = OkxBlack76OptionV1(instrument=0, strike=27_054.759639595504, expiry_ns=86_400_000_000_000,
            right="call", forward=forward, volatility=replace(forward, value=.2),
            annual_rate=replace(forward, value=0.), mark_revision=1)
        shocks = tuple(OkxBlack76ShockV1(scenario_id=row.scenario_id, instrument=0,
            forward_multiplier=25_000. / forward.value if row.scenario_id == 1 else 1.)
            for row in scenarios)
        frame = okx_black76_stress_frame(anchor, scenarios, (option,), shocks)
        assert frame.scenarios[0].frame.marks[0].value == pytest.approx(7.881361156978181e-13, rel=1e-10, abs=0.)
        return (frame,)

    point = okx_point(_simulate(account_policy(cash=10_000, modeled_grids=grids)))
    assert point.available and point.issues == ()
    assert point.economic_nav == pytest.approx(9725.718749467156)
    assert point.maintenance_margin == 10.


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


def test_okx_selects_one_spot_branch_for_held_and_working_order_states():
    from tests.q12116.test_modeled_immediate_match_frontier import _command

    offset = OkxSpotOffsetV1(unit_id=1, currency=2, maximum_spot_in_use=.75)
    root = account_policy(coin=1, offsets=(offset,))
    data = root.financial
    command = _command(40, 1, 0, -1, 1, 10)
    open_book = replace(data.order_bundle, scheduled_commands=(command,))
    working = _simulate(FinancialExecutionRequestV1(financial=replace(data, order_bundle=open_book)))
    projected = working.portfolio_risk_snapshot(account=0, required_profile="okx_account_margin")
    assert projected.actual.maintenance_margin == 17.5
    assert dict(projected.actual.venue_components)["unit_1_spot_in_use"] == .75
    assert projected.declared_all_completed.values.maintenance_margin == 27.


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


def quota_request(horizon, *, cash=100, coin=1, extra_events=(), grids=None):
    from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
    from tests.q12116.test_modeled_immediate_match_frontier import _command

    terms = replace(loan_event(80, 1, "borrow_terms", (0, 2, 10, 0, 10, 0, 1000)),
                    law=f"order_quota_per_period:{'a' * 64}:1")
    order = _command(40, 3, 0, -1, 3, 100)
    order = replace(order, command=replace(order.command, symbol=2))
    quote = replace(_quote(65, 12, -1, 2, 100), symbol=2)
    cancel = replace(order, event_id=10041, source_id=20041, economic_at=16, available_at=16,
                     received_at=16, command=OrderExecutionCommand(command_id=41, order_id=40, action="cancel"))
    events = (terms, *(event for event in extra_events if event.available_at <= horizon))
    data = account_policy(coin=coin, cash=cash, horizon=horizon, events=events, modeled_grids=grids).financial
    base = data.order_bundle.instruments[0]
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="1", minimum_count=0)
    spot = replace(base, symbol=2, kind="spot", instrument=None, base=2, quote=1,
                   maker_fees=(fee,), taker_fees=(fee,))
    book = replace(data.order_bundle, instruments=(*data.order_bundle.instruments, spot),
                   scheduled_commands=(order, cancel) if horizon >= 16 else (order,),
                   opportunities=(quote,) if horizon >= 12 else ())
    return FinancialExecutionRequestV1(financial=replace(data, order_bundle=book))


def test_okx_working_loan_reserves_mr8_without_posting_and_draws_only_at_fill():
    from quantbt.core.risk import OKX_POTENTIAL_BORROW_CAPABILITY

    initial = quota_request(10)
    assert OKX_POTENTIAL_BORROW_CAPABILITY in initial.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(initial) as session:
        _advance(session)
        held = session.result()
        packet = session.checkpoint(caller_schema="test.okx.quota", caller_state=b"held")
    assert dict(okx_point(held).venue_components)["MR8_potential_usd"] == 200.
    assert dict(okx_point(held).venue_components)["MR8_IM_usd"] == 50.
    assert dict(okx_point(held).venue_components)["MR8_MM_usd"] == 40.
    assert next(x for x in _rows(held, "account.terminal_balances") if x["currency"] == 2)["principal"] == 0
    partial, caller = NativeFinancialStreamSessionV2.restore(initial, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="test.okx.quota")
    with partial:
        assert caller == b"held"
        partial.append(quota_request(15), expected_generation=0)
        _advance(partial)
        filled = partial.result()
        partial.append(quota_request(30), expected_generation=1)
        _advance(partial)
        canceled = partial.result(finalize=True)
    fills = [(row["correlation_id"], row["economic_at"], row["base_count"], row["price"])
             for row in _rows(filled, "account.operations") if row["kind"] == "SpotFill"]
    assert fills == [(40, 12, -2, "100")]
    assert [(fee["currency"], fee["count"]) for fee in _rows(filled, "account.fees")] == [(1, 2)]
    assert dict(okx_point(filled).venue_components)["MR8_potential_usd"] == 100.
    assert dict(okx_point(filled).venue_components)["MR8_IM_usd"] == 50.
    assert dict(okx_point(canceled).venue_components)["MR8_potential_usd"] == 0.
    assert dict(okx_point(canceled).venue_components)["MR8_IM_usd"] == 25.
    assert next(x for x in _rows(canceled, "account.terminal_balances") if x["currency"] == 2)["principal"] == 1
    rejected = _simulate(quota_request(30, cash=1))
    assert not any(row["kind"] in ("SpotFill", "Borrow") for row in _rows(rejected, "account.operations"))
    assert any(rejected.native.order_execution.report_reasons)


def test_okx_partial_fill_risk_keeps_mr8_for_the_unfilled_leaf():
    def grids(anchor, scenarios):
        def shifted(frame):
            option, linear = frame.marks
            option = replace(option, value=option.value + 5., economic_at=8, available_at=8, revision=2)
            return replace(frame, as_of=8, marks=(option, linear))
        return (OkxStressFrameV1(anchor=anchor, scenarios=scenarios, deltas=(.5, None)),
                OkxStressFrameV1(anchor=shifted(anchor), deltas=(.5, None),
                    scenarios=tuple(replace(row, frame=shifted(row.frame)) for row in scenarios)))

    new_mark = replace(loan_event(88, 8, "mark", (0, 1000)), reference="15", revision=2)
    inputs = dict(cash=138, coin=0, extra_events=(new_mark,), grids=grids)
    pending = _simulate(quota_request(11, **inputs))
    point = okx_point(pending)
    assert point.economic_nav == 108.
    assert point.initial_margin == 107.5
    assert dict(point.venue_components)["MR8_potential_usd"] == 300.
    rejected = _simulate(quota_request(15, **inputs))
    assert not any(row["kind"] in ("SpotFill", "Borrow") for row in _rows(rejected, "account.operations"))
    assert "order risk worsens maintenance deficit" in rejected.native.order_execution.report_reasons


@pytest.mark.parametrize("mark,stages", ((100., ()), (79., ("cancel",)), (77.3, ("cancel", "ioc"))))
def test_binance_cancels_cross_margin_open_loss_before_futures_ioc(mark, stages):
    from quantbt.core.order_maintenance import VENUE_LIQUIDATION_CANCEL_CAPABILITY
    from tests.q12116.test_modeled_immediate_match_frontier import _command

    order = _command(40, 1, 0, 1, 1, 150)
    order = replace(order, command=replace(order.command, symbol=2))
    observation = replace(loan_event(88, 6, "mark", (0, 1000)), reference=str(mark), revision=2)
    other = _command(41, 2, 0, 1, 1, 75)
    other = replace(other, command=replace(other.command, symbol=2))
    base = portfolio(cash=230, positions=((0, 10),), quote_haircut=.82,
                     commands=(order, other), events=(observation,))
    step = VenueLiquidationStepV1(quote=replace(_quote(51, 8, -1, 2, 100), maximum_age_ns=5),
        at_ns=10, check_event_id=951, order_id=51, task_id=51, command_id=51, maximum_lots=2)
    request = bind_venue_liquidation_sequence(base, source_id=1200, account=0, steps=(step,))
    assert VENUE_LIQUIDATION_CANCEL_CAPABILITY in request.handshake.required_capabilities
    with NativeFinancialStreamSessionV2(request) as owner:
        _advance(owner)
        result = owner.result()
        packet = owner.checkpoint(caller_schema="test.venue.closeout", caller_state=b"staged")
    restored, caller = NativeFinancialStreamSessionV2.restore(request, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="test.venue.closeout")
    with restored:
        assert caller == b"staged"
        cold = restored.result(finalize=True)
    terminal_count = result.native.order_execution.report_reasons.count("VENUE_MAINTENANCE_CANCEL_WORKING")
    canceled = "cancel" in stages
    assert terminal_count == 2 * canceled
    point = binance_point(result)
    open_loss = dict(point.venue_components)["open_loss_usd"]
    assert open_loss == (0. if canceled else pytest.approx(28.123))
    assert tuple(row[0] for row in _fills(result)) == ((51,) if "ioc" in stages else ())
    assert _fills(cold) == _fills(result)
    assert binance_point(cold) == point


def test_okx_rejects_spot_relief_when_the_whole_completion_branch_is_worse():
    from tests.q12116.test_modeled_immediate_match_frontier import _command

    def dislocated(anchor, scenarios):
        def stress(row):
            fx = row.frame.fx[:2] + (replace(row.frame.fx[2], value=80.),)
            return replace(row, frame=replace(row.frame, fx=fx))
        return (OkxStressFrameV1(anchor=anchor, scenarios=tuple(map(stress, scenarios)),
                                 deltas=(.5, None)),)

    offset = OkxSpotOffsetV1(unit_id=1, currency=2, maximum_spot_in_use=.75)
    data = account_policy(coin=1, offsets=(offset,), modeled_grids=dislocated).financial
    book = replace(data.order_bundle, scheduled_commands=(_command(40, 1, 0, -1, 1, 10),))
    result = _simulate(FinancialExecutionRequestV1(financial=replace(data, order_bundle=book)))
    report = result.portfolio_risk_snapshot(account=0, required_profile="okx_account_margin")
    assert dict(report.actual.venue_components)["unit_1_spot_in_use"] == 0.
    assert report.actual.maintenance_margin == 25.
    assert report.declared_all_completed.values.maintenance_margin == 34.5
