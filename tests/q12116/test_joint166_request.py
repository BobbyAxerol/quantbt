"""Synthetic source contracts only; no native account or real-data decoding.

All five pilot arms use the supported 4096 orders/128 reports. These are not
long-run capacity proofs: measured pilot/full-tape forecasts and native guards
remain required for the unchanged 730D target and complete events/audit.
"""
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction

import pytest

from quantbt.core import order_bar_controller as bar
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee, OrderExecutionInstrument,
    OrderExecutionOpportunity, OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.order_execution_rules import (
    OrderExecutionFeeProfile, OrderExecutionFeeSchedule, OrderExecutionFeeTier,
)
from quantbt.core.order_risk_observations import OrderRiskObservationPlan
from quantbt.core.product_lifecycle import ProductBundle
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from tools.q121_runtime.apf166_funding import FundingQuote, JointCase, funding_events
from tools.q121_runtime.joint166_request import (
    CAPACITY_REASON, CONFIGURE_V2, MAXIMUM_CELLS, MAXIMUM_EVENTS, MAXIMUM_OPERATIONS,
    MAXIMUM_ORDERS, MAXIMUM_REPORTS_PER_ORDER, MAXIMUM_SNAPSHOTS, TA_ID_BASE,
    build_joint_request, source_preflight,
)

HOUR, MS, COUNT = bar.HOUR_NS, 1_000_000, 10**8


def _price(value, age=4 * HOUR):
    return FinancialPrice(value, 0, 0, revision=121166, maximum_age_ns=age)


def _carry(*, retention="audit"):
    fx, marks = (_price(1.), _price(100.)), (_price(100.),)
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0.0004", minimum_count=0)
    common = dict(definition_revision=1, price_quantum="0.01", quantity_quantum="0.001",
        minimum_lots=1, maximum_lots=1_000_000, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=12_500, maker_fees=(fee,), taker_fees=(fee,))
    bindings = (OrderExecutionInstrument(symbol=0, kind="spot", base=1, quote=0, **common),
                OrderExecutionInstrument(symbol=1, kind="position", instrument=0, **common))
    risk = RiskRequest(frame=RiskFrame(0, 0, fx, marks), profiles=(RiskProfile(
        account=0, profile_id=121163, revision=7, effective_at=0, available_at=0,
        maximum_age_ns=4 * HOUR, method="gross",
        collateral=(CollateralSchedule(0, (CollateralTier(None, .9),)),
                    CollateralSchedule(1, (CollateralTier(None, .8),))),
        margin=MarginParameters(1., .005, initial_addon=3.)),))
    command = OrderExecutionCommand(command_id=1, order_id=2, task_id=3, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=10_000, tif="ioc",
        demand_unit="quote_fee_inclusive", demand_count=2_000 * COUNT,
        reduce_only=False, post_only=False)
    scheduled = OrderExecutionScheduledCommand(command=command, event_id=90, source_id=9,
        source_sequence=1, economic_at=HOUR, available_at=HOUR, received_at=HOUR)
    opportunity = OrderExecutionOpportunity(event_id=100, source_id=8, source_sequence=1,
        economic_at=HOUR, available_at=HOUR, received_at=HOUR, liquidity_id=100,
        symbol=0, side=1, price_ticks=10_000, lots=1000, role="taker", maximum_age_ns=0)
    fees = OrderExecutionFeeProfile(account=0, currency=0, opening_volume_count=0,
        schedules=(OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0,
            tiers=(OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=(fee,), taker_fees=(fee,)),)),))
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=121163,
        maximum_orders=4096, maximum_reports_per_order=128, maximum_commands_per_callback=4,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=bindings, scheduled_commands=(scheduled,), opportunities=(opportunity,),
        decision_times=(HOUR,), started_at=0, maximum_events=128, initial_risk=risk,
        risk_observation_plan=OrderRiskObservationPlan(), fee_profiles=(fees,))
    events = (CarryEvent(1, "fx", (1, 4 * HOUR), HOUR, HOUR, 7, 1,
                  reference="100", received_at=HOUR),
              CarryEvent(2, "funding_entitlement", (0, 0, 0), 2 * HOUR, 2 * HOUR, 7, 2,
                  reference="100", received_at=2 * HOUR),
              CarryEvent(3, "funding_payment", (2,), 2 * HOUR, 2 * HOUR, 7, 3,
                  rate=".001", received_at=2 * HOUR))
    operation = FinancialOperation(70_000, 70_001, "fee", (0,), HOUR, HOUR,
                                   fees=((0, 1, 901),))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1e-8"),) * 2,
        operations=(operation,), as_of=3 * HOUR, reporting_currency=0, fx=fx, marks=marks,
        instruments=(FinancialInstrument(0, ".001"),),
        opening_balances=((0, 0, (20_000 * COUNT, 0, 0, 0, 0, 0, 0)),),
        admission="model_proposal", retention=retention, order_bundle=orders,
        carry_bundle=CarryBundle(events, maximum_events=128),
        observation_plan=FinancialObservationPlan(opening_at=0,
            grid_times=(HOUR, 2 * HOUR, 3 * HOUR), capture_events=False, maximum_snapshots=128))


def _inputs(name="Pnew5", *, v2=True):
    case = JointCase(name, 0, FundingQuote(".98", 0, 0, "a" * 64))
    ta = ()
    if case.entry_caps["ta_usd"]:
        config = bar.configure_event(controller_id=500, budget_count=case.entry_caps["ta_usd"] * COUNT,
            idbase=TA_ID_BASE, event_id=1000, source_id=999, source_sequence=1,
            economic_at=5 * MS, available_at=5 * MS, received_at=5 * MS)
        if v2:
            config = replace(config, kind=CONFIGURE_V2, payload=(*config.payload, 131_072))
        opening = bar.open_event(controller_id=500, bar_id=HOUR, open_ticks=10_000,
            signal_side=1, dist_num=1, dist_den=10, finite_capacity_lots=1000,
            event_id=1001, source_id=999, source_sequence=2, economic_at=HOUR,
            available_at=HOUR + 2 * MS, received_at=HOUR + 2 * MS)
        closing = bar.range_event(controller_id=500, bar_id=HOUR, open_ticks=10_000,
            high_ticks=10_100, low_ticks=9900, close_ticks=10_000, finite_capacity_lots=1000,
            event_id=1002, source_id=999, source_sequence=3, economic_at=2 * HOUR,
            available_at=2 * HOUR + MS, received_at=2 * HOUR + MS)
        ta = (config, opening, closing)
    usd_fx_event = CarryEvent(2000, "fx", (2, 2 * HOUR), HOUR, HOUR + MS, 121167, 1,
                              reference="1.02", received_at=HOUR + 2 * MS)
    return case, dict(ta_events=ta, initial_ta_mark=_price(100.),
        initial_usd_fx=_price(float(Fraction(1) / Fraction(".98")), 2 * HOUR),
        usd_fx_events=(usd_fx_event,))


@pytest.mark.parametrize("name", ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10"))
def test_source_counts_are_explicit_uniform_and_not_runtime_admission(name):
    base, (case, values) = _carry(), _inputs(name)
    counts = source_preflight(base, case, **values)
    assert counts.base_carry_events == 3
    assert counts.conversion_events == (0 if name == "P0" else 3)
    assert counts.usd_fx_events == 1
    active = int(name.startswith("Pnew"))
    assert (counts.ta_configurations, counts.ta_opens, counts.ta_ranges) == (active,) * 3
    assert counts.controller_audit_rows_upper == 7 * active
    assert counts.controller_audit_capacity == 131_072 * active
    assert counts.carry_events == 4 + counts.conversion_events + 3 * active
    assert counts.combined_input_events == counts.carry_events + 7
    assert (counts.financial_operations, counts.scheduled_commands, counts.order_opportunities,
            counts.decision_times, counts.fee_profiles, counts.observation_grid_points) == (1, 1, 1, 1, 1, 3)
    assert (counts.maximum_orders, counts.maximum_reports_per_order, counts.maximum_events,
            counts.maximum_operations, counts.maximum_snapshots, counts.maximum_cells) == (
                4096, 128, 750_000, 262_144, 200_000, 2_000_000)
    assert counts.capacity_reason == CAPACITY_REASON
    assert counts.maximum_reports_total == 524_288
    with pytest.raises(FrozenInstanceError):
        counts.maximum_orders = 4095


@pytest.mark.parametrize("name", ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10"))
@pytest.mark.parametrize("v2", (False, True))
def test_builder_retains_carry_facts_and_one_opening_account(name, v2):
    base, (case, values) = _carry(), _inputs(name, v2=v2)
    envelope = build_joint_request(base, case, **values)
    envelope.validate_components()
    result, old = envelope.financial, base.order_bundle
    assert result is not base and result.accounts == (0,)
    for field in ("operations", "opening_balances", "opening_positions", "opening_reservations",
                  "opening_transfer_claims", "reporting_currency", "profile_revision", "retention", "as_of"):
        assert getattr(result, field) is getattr(base, field)
    for field in ("opportunities", "scheduled_commands", "decision_times", "risk_observation_plan",
                  "fee_profiles", "definition_events"):
        assert getattr(result.order_bundle, field) is getattr(old, field)
    assert result.order_bundle.instruments[:2] == old.instruments
    assert all(left is right for left, right in zip(result.order_bundle.instruments, old.instruments))
    assert all(left is right for left, right in zip(result.carry_bundle.events, base.carry_bundle.events))
    added = result.carry_bundle.events[len(base.carry_bundle.events):]
    assert added == (*funding_events(case), *values["usd_fx_events"], *values["ta_events"])
    if values["ta_events"]:
        assert added[-len(values["ta_events"]):] == values["ta_events"]
    assert result.fx[-1] is values["initial_usd_fx"]
    assert result.marks[-1] is values["initial_ta_mark"]
    assert result.instruments[:1] == base.instruments
    assert result.currencies[:2] == base.currencies
    assert result.opening_balances == ((0, 0, (20_000 * COUNT, 0, 0, 0, 0, 0, 0)),)
    assert all(currency.principal_limit == 0 for currency in result.currencies)
    assert base.carry_bundle.maximum_events == 128 and old.profile.maximum_orders == 4096
    with pytest.raises(FrozenInstanceError):
        result.reporting_currency = 2


def test_extended_units_collateral_and_storage_do_not_change_gross_margin_or_clocks():
    base, (case, values) = _carry(), _inputs()
    result = build_joint_request(base, case, **values).financial
    old, risk = base.order_bundle.initial_risk, result.order_bundle.initial_risk
    assert risk.frame.fx[:2] == old.frame.fx and risk.frame.marks[:1] == old.frame.marks
    assert risk.frame.as_of == old.frame.as_of == 0 and risk.frame.risk_currency == 0
    assert risk.profiles[0].margin is old.profiles[0].margin
    assert risk.profiles[0].collateral[:2] == old.profiles[0].collateral
    assert risk.profiles[0].collateral[-1] == CollateralSchedule(2, (CollateralTier(None, 1.),))
    assert risk.profiles[0].revision == old.profiles[0].revision
    assert result.currencies[2] == FinancialCurrency("0.00000001")
    assert result.instruments[1] == FinancialInstrument(2, "0.001", "1")
    binding = result.order_bundle.instruments[2]
    assert (binding.symbol, binding.instrument, binding.kind, binding.base, binding.quote) == (2, 1, "position", None, None)
    assert (binding.price_quantum, binding.quantity_quantum) == ("0.01", "0.001")
    expected_fee = (OrderExecutionFee(currency=2, basis="quote_notional", rate="0.0004", minimum_count=0),)
    assert binding.maker_fees == binding.taker_fees == expected_fee
    assert result.order_bundle.profile.maximum_orders == MAXIMUM_ORDERS
    assert result.order_bundle.profile.maximum_reports_per_order == MAXIMUM_REPORTS_PER_ORDER
    assert result.carry_bundle.maximum_events == result.order_bundle.maximum_events == MAXIMUM_EVENTS
    assert result.maximum_operations == MAXIMUM_OPERATIONS
    assert type(result.observation_plan) is FinancialObservationPlanV2
    assert result.observation_plan.capture_events is True
    assert result.observation_plan.grid_times is base.observation_plan.grid_times
    assert result.observation_plan.maximum_snapshots == MAXIMUM_SNAPSHOTS
    assert result.observation_plan.maximum_cells == MAXIMUM_CELLS


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_retention_never_drops_requested_event_capture(retention):
    base, (case, values) = _carry(retention=retention), _inputs()
    result = build_joint_request(base, case, **values).financial
    assert result.retention == retention
    assert result.observation_plan.capture_events
    assert result.carry_bundle.events[-3:] == values["ta_events"]


@pytest.mark.parametrize("names", (("Pcash5", "Pnew5"), ("Pcash10", "Pnew10")))
def test_cash_and_new_have_matched_finite_conversion_and_unused_bindings(names):
    built = []
    for name in names:
        case, values = _inputs(name)
        built.append(build_joint_request(_carry(), case, **values).financial)
    cash, new = built
    left = [event for event in cash.carry_bundle.events if event.kind.startswith("redeem_")]
    right = [event for event in new.carry_bundle.events if event.kind.startswith("redeem_")]
    assert [(event.kind, event.rate, event.reference, event.payload[1:]) for event in left] == [
        (event.kind, event.rate, event.reference, event.payload[1:]) for event in right]
    assert left[0].payload == right[0].payload
    assert cash.order_bundle.instruments == new.order_bundle.instruments
    assert not any(event.kind.startswith("ta_bar") for event in cash.carry_bundle.events)
    assert not any(operation.kind == "capital" for result in built for operation in result.operations)


@pytest.mark.parametrize("field,value", (("reporting_currency", 2), ("accounts", (0, 1)),
    ("opening_positions", ((0, 0, 1, 100., 0),)), ("admission", "recorded_fact"),
    ("currencies", (FinancialCurrency(".01"), FinancialCurrency("1e-8"))),
    ("currencies", (FinancialCurrency("1e-8", principal_limit=1),) * 2),
    ("instruments", (FinancialInstrument(1, ".001"),)),
    ("product_bundle", ProductBundle(())), ("haircuts", (1.,))))
def test_wrong_currency_opening_product_and_units_are_rejected(field, value):
    case, values = _inputs()
    with pytest.raises((TypeError, ValueError)):
        source_preflight(replace(_carry(), **{field: value}), case, **values)


def test_no_hidden_usd_or_opening_debt():
    case, values = _inputs()
    for opening in (((0, 2, (20_000 * COUNT, 0, 0, 0, 0, 0, 0)),),
                    ((0, 0, (20_000 * COUNT, 0, 0, 1, 0, 0, 0)),)):
        with pytest.raises(ValueError, match="opening"):
            source_preflight(replace(_carry(), opening_balances=opening), case, **values)
    for kind in ("borrow", "repay", "accrue_interest", "capital"):
        operation = replace(_carry().operations[0], kind=kind)
        with pytest.raises(ValueError, match="debt|borrowing|capital"):
            source_preflight(replace(_carry(), operations=(operation,)), case, **values)


@pytest.mark.parametrize("kind,payload,fees", (("income_cashflow", (0, 2, 100), ()),
    ("position_fill", (0, 1, 1), ()), ("spot_fill", (0, 1, 2, 1), ()),
    ("fee", (0,), ((2, 1, 901),)), ("fee", (1,), ())))
def test_old_operations_cannot_become_hidden_usd_credits_or_ta_fills(kind, payload, fees):
    base, (case, values) = _carry(), _inputs()
    operation = replace(base.operations[0], kind=kind, payload=payload, fees=fees)
    with pytest.raises(ValueError, match="scope|currencies"):
        source_preflight(replace(base, operations=(operation,)), case, **values)


def test_correction_replacement_cannot_bypass_no_borrow_policy():
    base, (case, values) = _carry(), _inputs()
    replacement = replace(base.operations[0], operation_id=70_002, kind="borrow", payload=(0, 0, 1))
    correction = replace(base.operations[0], kind="correction", payload=(60_000,), replacement=replacement)
    with pytest.raises(ValueError, match="debt|borrowing"):
        source_preflight(replace(base, operations=(correction,)), case, **values)


@pytest.mark.parametrize("changes", (dict(kind="fx", payload=(2, HOUR)),
    dict(kind="mark", payload=(1, HOUR)), dict(kind="funding_entitlement", payload=(0, 1, 0)),
    dict(kind="borrow", payload=(0, 0, 1))))
def test_old_carry_facts_cannot_address_new_usd_ta_or_borrow(changes):
    base, (case, values) = _carry(), _inputs()
    changed = replace(base.carry_bundle.events[0], **changes)
    with pytest.raises(ValueError, match="scope|lifecycle"):
        source_preflight(replace(base, carry_bundle=replace(base.carry_bundle,
            events=(changed, *base.carry_bundle.events[1:]))), case, **values)


@pytest.mark.parametrize("part", ("currency", "fx", "marks", "method", "planner", "collateral"))
def test_wrong_risk_scope_cannot_be_silently_replaced(part):
    base, (case, values) = _carry(), _inputs()
    risk = base.order_bundle.initial_risk
    if part == "currency":
        risk = replace(risk, frame=replace(risk.frame, risk_currency=1))
    elif part in ("fx", "marks"):
        risk = replace(risk, frame=replace(risk.frame, **{part: (_price(99.),)}))
    elif part == "method":
        risk = replace(risk, profiles=(replace(risk.profiles[0], method="stress"),))
    elif part == "collateral":
        risk = replace(risk, profiles=(replace(risk.profiles[0], collateral=(
            CollateralSchedule(0, (CollateralTier(None, 1.),)),) * 2),))
    else:
        from quantbt.core.risk import RiskPlanner
        risk = replace(risk, planner=RiskPlanner(1))
    with pytest.raises((TypeError, ValueError)):
        changed = replace(base, order_bundle=replace(base.order_bundle, initial_risk=risk))
        source_preflight(changed, case, **values)


@pytest.mark.parametrize("changes", (dict(value=.98), dict(value=1.), dict(value=float("nan")),
    dict(available_at=1), dict(economic_at=-1), dict(maximum_age_ns=0),
    dict(maximum_age_ns=3 * HOUR), dict(revision=True)))
def test_fx_direction_clocks_and_age_are_caller_supplied_not_pegged(changes):
    case, values = _inputs()
    values["initial_usd_fx"] = replace(values["initial_usd_fx"], **changes)
    with pytest.raises((TypeError, ValueError)):
        source_preflight(_carry(), case, **values)


@pytest.mark.parametrize("changes", (dict(payload=(0, 2 * HOUR)), dict(payload=(2, 0)),
    dict(kind="income_cashflow"), dict(reference="NaN"), dict(rate=".01"),
    dict(available_at=4 * HOUR), dict(received_at=None), dict(source_sequence=True)))
def test_added_fx_cannot_hide_currency_changes_income_or_clock_errors(changes):
    case, values = _inputs()
    values["usd_fx_events"] = (replace(values["usd_fx_events"][0], **changes),)
    with pytest.raises((TypeError, ValueError)):
        source_preflight(_carry(), case, **values)


@pytest.mark.parametrize("collision", ("carry_id", "carry_source", "opportunity_id", "opportunity_source",
    "scheduled_id", "operation_id", "operation_source", "duplicate_added", "command_namespace", "liquidity_namespace",
    "controller_task"))
def test_collisions_fail_before_any_merge_without_rewriting_inputs(collision):
    base, (case, values) = _carry(), _inputs()
    row = values["usd_fx_events"][0]
    if collision == "carry_id":
        row = replace(row, event_id=base.carry_bundle.events[0].event_id)
    elif collision == "carry_source":
        row = replace(row, source_id=7, source_sequence=1)
    elif collision == "opportunity_id":
        row = replace(row, event_id=100)
    elif collision == "opportunity_source":
        row = replace(row, source_id=8, source_sequence=1)
    elif collision == "scheduled_id":
        row = replace(row, event_id=90)
    elif collision.startswith("operation_"):
        row = replace(row, event_id=70_000 if collision == "operation_id" else 70_001)
    elif collision == "command_namespace":
        old = base.order_bundle.scheduled_commands[0]
        changed = replace(old, command=replace(old.command, command_id=TA_ID_BASE))
        base = replace(base, order_bundle=replace(base.order_bundle, scheduled_commands=(changed,)))
    elif collision == "liquidity_namespace":
        old = base.order_bundle.opportunities[0]
        base = replace(base, order_bundle=replace(base.order_bundle,
            opportunities=(replace(old, liquidity_id=TA_ID_BASE),)))
    elif collision == "controller_task":
        old = base.order_bundle.scheduled_commands[0]
        changed = replace(old, command=replace(old.command, task_id=values["ta_events"][0].payload[0]))
        base = replace(base, order_bundle=replace(base.order_bundle, scheduled_commands=(changed,)))
    values["usd_fx_events"] = (row, row) if collision == "duplicate_added" else (row,)
    original_events = base.carry_bundle.events
    with pytest.raises(ValueError, match="collid|collision|namespace"):
        source_preflight(base, case, **values)
    assert base.carry_bundle.events is original_events


@pytest.mark.parametrize("changes", (dict(event_id=2**56), dict(event_id=2**58), dict(event_id=-1),
    dict(event_id=True), dict(source_id=2**63), dict(source_id=0), dict(source_id=-1),
    dict(source_sequence=2**64), dict(source_sequence=-1), dict(microstep=2**32), dict(microstep=65)))
def test_merged_events_use_native_order_bounds_and_combined_microstep_limit(changes):
    case, values = _inputs()
    values["usd_fx_events"] = (replace(values["usd_fx_events"][0], **changes),)
    with pytest.raises((TypeError, ValueError)):
        source_preflight(_carry(), case, **values)


@pytest.mark.parametrize("changes", (dict(event_id=0), dict(event_id=2**56 - 1),
    dict(source_id=2**63 - 1), dict(source_sequence=2**64 - 1)))
def test_typed_external_boundaries_do_not_invent_tighter_id_ranges(changes):
    # Structural representability only; native still owns causal admission.
    case, values = _inputs()
    values["usd_fx_events"] = (replace(values["usd_fx_events"][0], **changes),)
    assert source_preflight(_carry(), case, **values).usd_fx_events == 1


@pytest.mark.parametrize("field", ("operation_id", "source_event_id", "causation_id"))
def test_financial_ids_cannot_intrude_into_order_setup_namespace(field):
    base, (case, values) = _carry(), _inputs()
    changed = replace(base.operations[0], **{field: 2**56})
    with pytest.raises(ValueError):
        source_preflight(replace(base, operations=(changed,)), case, **values)


@pytest.mark.parametrize("field", ("command_id", "order_id"))
@pytest.mark.parametrize("offset,blocked", ((-1, False), (0, True), (4095, True), (4096, False)))
def test_controller_namespace_is_the_native_half_open_order_capacity(field, offset, blocked):
    base, (case, values) = _carry(), _inputs()
    old = base.order_bundle.scheduled_commands[0]
    changed = replace(old, command=replace(old.command, **{field: TA_ID_BASE + offset}))
    base = replace(base, order_bundle=replace(base.order_bundle, scheduled_commands=(changed,)))
    if blocked:
        with pytest.raises(ValueError, match="namespace"):
            source_preflight(base, case, **values)
    else:
        assert source_preflight(base, case, **values).scheduled_commands == 1


def test_task_identity_is_not_an_order_id_namespace():
    base, (case, values) = _carry(), _inputs()
    old = base.order_bundle.scheduled_commands[0]
    changed = replace(old, command=replace(old.command, task_id=TA_ID_BASE + 1))
    base = replace(base, order_bundle=replace(base.order_bundle, scheduled_commands=(changed,)))
    assert source_preflight(base, case, **values).scheduled_commands == 1


@pytest.mark.parametrize("index,value", ((1, 1), (2, 1), (3, 0), (4, 1), (5, 1), (6, 0), (6, 200_001), (6, True)))
def test_wrong_native_config_scope_budget_namespace_or_audit_capacity(index, value):
    case, values = _inputs()
    config, *rest = values["ta_events"]
    payload = list(config.payload)
    payload[index] = value
    values["ta_events"] = (replace(config, payload=tuple(payload)), *rest)
    with pytest.raises((TypeError, ValueError)):
        source_preflight(_carry(), case, **values)


@pytest.mark.parametrize("field", ("ta_events", "usd_fx_events"))
def test_mutable_added_tapes_are_rejected(field):
    case, values = _inputs()
    values[field] = list(values[field])
    with pytest.raises(TypeError, match="immutable"):
        source_preflight(_carry(), case, **values)


def test_control_arms_reject_ta_instead_of_silently_discarding_it():
    _, values = _inputs()
    for name in ("P0", "Pcash5", "Pcash10"):
        case, _ = _inputs(name)
        with pytest.raises(ValueError, match="must not contain TA"):
            source_preflight(_carry(), case, **values)


def test_v1_and_v2_configurations_are_recognized_without_mutating_the_old_helper():
    for v2, expected in ((False, 16_384), (True, 131_072)):
        case, values = _inputs(v2=v2)
        config = values["ta_events"][0]
        counts = source_preflight(_carry(), case, **values)
        assert counts.controller_audit_capacity == expected
        assert values["ta_events"][0] is config
        assert config.kind == (CONFIGURE_V2 if v2 else bar.CONFIGURE)


def test_unsupported_case_and_existing_ta_carry_cannot_enter_joint_scope():
    case, values = _inputs()
    changed = replace(case)
    object.__setattr__(changed, "name", "automatic_best_weight")
    with pytest.raises(ValueError, match="unsupported joint arm"):
        source_preflight(_carry(), changed, **values)
    base = _carry()
    existing = values["ta_events"][0]
    with pytest.raises(ValueError, match="Packet B modeled USD currency 2 must be declared"):
        source_preflight(replace(base, carry_bundle=CarryBundle((*base.carry_bundle.events, existing))),
                         case, **values)


def test_optional_static_haircut_and_lock_vectors_extend_only_new_currency():
    case, values = _inputs()
    base = replace(_carry(), haircuts=(.9, .8), locked_collateral=(False, True))
    result = build_joint_request(base, case, **values).financial
    assert result.haircuts == (.9, .8, 1.)
    assert result.locked_collateral == (False, True, False)
    assert base.haircuts == (.9, .8) and base.locked_collateral == (False, True)
