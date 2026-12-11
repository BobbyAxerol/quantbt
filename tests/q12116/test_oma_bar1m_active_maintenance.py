"""Active maintenance uses independent pricing and the existing BAR1M ledger."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MActiveMaintenanceInputsV1, Bar1MExecutableQuoteV1
from quantbt.contracts.bundle import QualifiedMiniBundle
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.data import DataCapabilityManifestV1, DataIntervalV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.contracts.point_risk import PointRiskMarketInputsV1, PointRiskSourceBindingV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import ActualFillBracket, ExecutionAlgorithmBundle, FillProfitTarget
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand, OrderExecutionFee
from quantbt.core.order_maintenance import BAR1M_REPEATED_CAPABILITY, maintenance_check
from quantbt.core.risk import MarginParameters
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports, task, template
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_modeled_suffix import PRE_RECEIPT, RECEIPT, SECOND, ZERO, suffix_market
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint
from tests.q12116.test_oma_joint_funding_risk import _clock, _clock_events, _rows
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_actions import actual_health


ENTRY, ORDINARY, CANCEL, REDUCTION = 100, 30, 40, 300
MARK_ID, FX_ID, MANDATE_ID = 400, 500, 600
MARK_AT, QUOTE_AT, MANDATE_AT = C2 + 20 * SECOND, C2 + 24 * SECOND, C2 + 25 * SECOND
ORDINARY_AT, CANCEL_AT = C2 - 6, C2 + 12 * SECOND
CALLER = "quantbt.test.bar1m_active_maintenance.v1"
CAPABILITY = "modeled_bar_path_active_maintenance_v1"
RETRY, RETRY_MANDATE = 301, 601


def derivative_bundle(name, groups, *, assets=ASSETS):
    spot = bundle(name, groups, assets=assets)
    manifest = DataCapabilityManifestV1.from_dict(json.loads(spot.manifest_bytes))
    request = replace(spot.request, requirements=tuple(
        replace(requirement, settlement_asset_id=assets[1]) for requirement in spot.request.requirements
    ))
    manifest = replace(manifest, layers=tuple(
        replace(layer, settlement_asset_id=assets[1]) for layer in manifest.layers
    ))
    return QualifiedMiniBundle(json.dumps(manifest.to_dict()).encode(), spot.rows_bytes, request)


def risk_points(*, first_mark="65", future_mark="65", late_mark=False, repeat=True):
    groups = []
    bindings = []
    for kind, role, unit, values, event_id, delay in (
        ("mark", "mark_price", "quote_per_base", (first_mark, future_mark), MARK_ID, 1),
        ("fx", "conversion", "report_per_quote", ("2", "2"), FX_ID, 2),
    ):
        points = []
        for sequence, value in enumerate(values if repeat else values[:1]):
            at = START + MARK_AT + sequence * MINUTE
            point = row(kind, 0, at, at + MINUTE, index=sequence, price=value,
                        kind=kind, role=role, unit=unit, clock_role="financial_assessment")
            available = START + MANDATE_AT + 1 if late_mark and kind == "mark" and sequence == 0 else at + delay
            point.update(known_ns=at, available_ns=available, received_ns=available + 3)
            points.append(point)
        groups.append(points)
        bindings.append((0 if kind == "mark" else 1, event_id))
    source = bundle("a201-points", tuple(groups))
    return PointRiskMarketInputsV1(
        source=source, clock_origin_ns=START,
        risk_interval=DataIntervalV1(START + MARK_AT, START + MARK_AT + (2 if repeat else 1) * MINUTE),
        bindings=tuple(
            PointRiskSourceBindingV1(requirement=requirement, native_id=native_id,
                                     source_id=10_000 + event_id, first_event_id=event_id, first_revision=2)
            for requirement, (native_id, event_id) in zip(source.request.requirements, bindings, strict=True)
        ),
    )


def maintenance_inputs(*, depth=4, first_mark="65", future_mark="65", future_high="130", late_mark=False,
                       quote_fault=None, missing_fx_cause=False, repeat_points=True):
    spot = suffix_market("OHLC", open_price="100", high="110", volume="20")
    bars = [source.to_dict() for source in spot.execution_minutes.rows]
    bars[0]["payload"]["low"] = "60"
    bars[1]["payload"].update(high=future_high, low="60", volume="10")
    quote = _quote(1, QUOTE_AT, -1, depth, 66) if depth else None
    quotes = ()
    if quote is not None:
        available = MANDATE_AT + 1 if quote_fault == "late" else QUOTE_AT + 2
        # The stale case looks fresh only if its age is measured from availability.
        maximum_age = MANDATE_AT - available if quote_fault == "stale" else 40 * SECOND
        quote = replace(quote, available_at=available, received_at=available + 1,
                        maximum_age_ns=maximum_age)
        quotes = (Bar1MExecutableQuoteV1(event=quote, known_at=QUOTE_AT + 1, source_record_id="quote-4-at-66"),)
    causes = (MARK_ID, *((FX_ID,) if not missing_fx_cause else ()), *((quote.event_id,) if quote is not None else ()))
    mandate = maintenance_check(
        event_id=MANDATE_ID, source_id=10_000 + MANDATE_ID, source_sequence=0, at=MANDATE_AT,
        account=0, symbol=0, order_id=REDUCTION, task_id=REDUCTION, command_id=REDUCTION,
        maximum_lots=10, limit_ticks=66, causes=causes,
    )
    active = Bar1MActiveMaintenanceInputsV1(
        point_risk=risk_points(first_mark=first_mark, future_mark=future_mark, late_mark=late_mark, repeat=repeat_points),
        executable_quotes=quotes, maintenance=mandate,
    )
    return replace(
        spot, modeled_lifecycle_policy="native_limit_lifecycle_v1", active_maintenance=active,
        parent_source=derivative_bundle("a201-parent", ([r.to_dict() for r in spot.parent_source.rows],)),
        parent_minutes=derivative_bundle("a201-parent-minutes", ([r.to_dict() for r in spot.parent_minutes.rows],)),
        execution_minutes=derivative_bundle("a201-execution", (bars,)),
    )


def active_request():
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    base = gross((), horizon=END, fees=(fee,)).financial
    orders = base.order_bundle
    risk = orders.initial_risk
    policy, = risk.profiles
    risk = replace(risk, profiles=(replace(policy, margin=MarginParameters(.2, .01)),))
    bracket = ActualFillBracket(
        activation="full_fill", anchor="activation_vwap", oco="fill", source="last",
        stop=LevelSpecV1("distance_ticks", 50), stop_rounding=RoundingMode.EXACT,
        stop_limit=LevelSpecV1("distance_ticks", 51),
        take_profits=(FillProfitTarget(
            trigger=LevelSpecV1("distance_ticks", 5), limit=LevelSpecV1("distance_ticks", 25),
            quantity=QuantitySpecV1("share", 2, 5), rounding=RoundingMode.EXACT,
        ),),
    )
    campaign = task(bracket, place=template(order_id=ENTRY, price_ticks=100, demand_count=10), locus="native",
                    starts_at=C2 - 4, submit_at=C2 - 4, deadline_at=END + 10, maximum_actions=8)
    orders = replace(
        orders, profile=replace(orders.profile, submit_latency_ns=0), initial_risk=risk,
        decision_times=(ORDINARY_AT, CANCEL_AT, PRE_RECEIPT),
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(campaign,)),
    )
    return FinancialExecutionRequestV1(financial=replace(
        base, order_bundle=orders, risk_request=replace(risk, frame=replace(risk.frame, as_of=END)),
        opening_balances=((0, 1, (300, *ZERO[1:])),),
    ))


def repeated_inputs(*, minute_offset=0, depth=2, future_mark="65", reuse_quote=False):
    inputs = maintenance_inputs(future_mark=future_mark)
    active = inputs.active_maintenance
    quote_at = QUOTE_AT + (MINUTE if minute_offset else 10 * SECOND)
    quotes = active.executable_quotes
    causes = (MARK_ID + minute_offset, FX_ID + minute_offset)
    if reuse_quote:
        causes += (quotes[0].event.event_id,)
    elif depth:
        quote = _quote(2, quote_at, -1, depth, 67)
        quote = replace(quote, available_at=quote_at + 2, received_at=quote_at + 3, maximum_age_ns=2 * SECOND)
        causes += (quote.event_id,)
        quotes += (Bar1MExecutableQuoteV1(event=quote, known_at=quote_at + 1, source_record_id="quote-2-at-67"),)
    retry = maintenance_check(
        event_id=RETRY_MANDATE, source_id=active.maintenance.source_id, source_sequence=1, at=quote_at + SECOND,
        account=0, symbol=0, order_id=RETRY, task_id=RETRY, command_id=RETRY,
        maximum_lots=10, limit_ticks=67, causes=causes,
    )
    return replace(inputs, active_maintenance=replace(active, additional_checks=(retry,), executable_quotes=quotes))


class RiskActor:
    def __init__(self):
        self.prefix = []
        self.fill_views = []
        self.seen = set()

    def on_order_event(self, context):
        at = context.received_at
        position = context.known_position_count(0, 0) or 0
        cash = sum(context.known_balance_count(0, 1, bucket) or 0 for bucket in range(3))
        obs = context.observations
        fresh = [
            int(ids[0]) for ids, code in zip(obs.received_report_ids.reshape(-1, 6),
                                            obs.received_report_codes.reshape(-1, 2), strict=True)
            if int(code[0]) == 3 and int(ids[0]) not in self.seen
        ]
        self.seen.update(fresh)
        if at < RECEIPT:
            self.prefix.append([at, position, cash, fresh])
        if fresh:
            self.fill_views.append([at, position, cash, fresh])
        if at == ORDINARY_AT:
            context.submit(place(ORDINARY, 0, price=70, lots=1).command)
        elif at == CANCEL_AT:
            context.submit(OrderExecutionCommand(command_id=CANCEL, action="cancel", order_id=ORDINARY))

    def caller(self):
        return json.dumps([self.prefix, self.fill_views, sorted(self.seen)], separators=(",", ":")).encode("ascii")

    @classmethod
    def restore(cls, payload):
        actor = cls()
        actor.prefix, actor.fill_views, seen = json.loads(payload)
        actor.seen = set(seen)
        return actor


def execute(request, inputs, feedback):
    actor = RiskActor()
    result = endpoint().simulate(financial_request=request, market_inputs=inputs, strategy=actor,
                                 feedback_policy=feedback)
    return result, actor


def assert_literal_reduction(result, actor, feedback, *, depth):
    first, *remaining = fills(result)
    assert (first["order_id"], first["side"], first["fill_price_ticks"], first["fill_delta_lots"]) == (ENTRY, 1, 100, 10)
    assert _clock(first) == (C3, C3, RECEIPT)
    assert [row["count"] for row in _rows(result, "account.fees")] == [2, 2][:1 + bool(depth)]
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    position, = _rows(result, "account.terminal_positions")
    if depth:
        reduction, = remaining
        assert (reduction["order_id"], reduction["side"], reduction["fill_price_ticks"], reduction["fill_delta_lots"]) == (
            REDUCTION, -1, 66, 4,
        )
        assert _clock(reduction) == (C3, C3, RECEIPT)
        assert (cash["available"], cash["reserved"], position["lots"], position["realized_native_count"]) == (160, 0, 6, -136)
        assert actual_health(result) == pytest.approx((-100, 7.8, 107.8))
    else:
        assert remaining == []
        assert (cash["available"], position["lots"], position["realized_native_count"]) == (298, 10, 0)
        assert actual_health(result) == pytest.approx((-104, 13, 117))

    assert actor.prefix[-1] == [PRE_RECEIPT, 0, 300, []]
    ids = [fill["report_id"] for fill in [first, *remaining]]
    if feedback == "SEQUENTIAL_FEEDBACK":
        expected_views = [[RECEIPT, 10, 298, ids[:1]]]
        if depth:
            expected_views.append([RECEIPT, 6, 160, ids[1:]])
    else:
        expected_views = [[RECEIPT, 6 if depth else 10, 160 if depth else 298, ids]]
    assert actor.fill_views == expected_views


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (0, 4), ids=("without-executable-quote", "with-four-lot-quote"))
def test_active_maintenance_uses_actual_entry_and_separate_quote(feedback, depth):
    inputs = maintenance_inputs(depth=depth, future_high="130" if depth else "120")
    result, actor = execute(active_request(), inputs, feedback)
    assert_literal_reduction(result, actor, feedback, depth=depth)
    assert result.metadata["bar1m_close_v1"]["native_active_maintenance"] == CAPABILITY
    metadata = result.metadata["bar1m_active_maintenance_v1"]
    assert metadata["maintenance_event_id"] == MANDATE_ID
    events = _clock_events(result)
    assert _clock(events[MARK_ID]) == (MARK_AT, MARK_AT + 1, MARK_AT + 4)
    assert _clock(events[FX_ID]) == (MARK_AT, MARK_AT + 2, MARK_AT + 5)
    assert _clock(events[MANDATE_ID]) == (MANDATE_AT,) * 3
    canceled, = [report for report in reports(result)
                 if (report["order_id"], report["command_id"], report["report_kind"]) == (ORDINARY, CANCEL, 7)]
    assert (canceled["report_kind"], *_clock(canceled)) == (7, C3, C3, RECEIPT)
    reduction = [report for report in reports(result) if report["order_id"] == REDUCTION]
    terminal_reason = "IMMEDIATE_REMAINDER_CANCELED" if depth else "NO_TRADABLE_REMAINDER"
    terminal, = [report for report in reduction if report["reason"] == terminal_reason]
    assert (terminal["filled_count"], terminal["working_count"], terminal["terminal_unfilled_count"]) == (
        depth, 0, 10 - depth,
    )
    if depth:
        quote, = inputs.active_maintenance.executable_quotes
        assert _clock(events[quote.event.event_id]) == (QUOTE_AT, QUOTE_AT + 2, QUOTE_AT + 3)
        policy_cancel, = [report for report in reports(result) if report["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
        assert policy_cancel["order_id"] not in (ENTRY, ORDINARY, REDUCTION)
        assert _clock(policy_cancel) == (C3, C3, RECEIPT)
        assert fills(result)[-1]["report_id"] > policy_cancel["report_id"]
        liquidation, = [row for row in result.native.modeled_bar_path_fills_v1()["rows"] if "maintenance" in row]
        assert liquidation["price_ticks"] == 66
        assert liquidation["maintenance"] == {
            "mandate_event_id": MANDATE_ID, "quote_event_id": quote.event.event_id,
            "quote_source_id": quote.event.source_id, "quote_source_sequence": quote.event.source_sequence,
            "quote_available_at": QUOTE_AT + 2, "quote_received_at": QUOTE_AT + 3,
        }


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_future_trade_path_and_mark_do_not_change_maintenance_prefix(feedback):
    request = active_request()
    base, actor = execute(request, maintenance_inputs(), feedback)
    revised, changed = execute(request, maintenance_inputs(future_mark="80", future_high="135"), feedback)
    assert (actor.prefix, actor.fill_views) == (changed.prefix, changed.fill_views)
    assert fills(base) == fills(revised)
    assert _rows(base, "account.terminal_balances") == _rows(revised, "account.terminal_balances")
    assert [actual_health(result)[0] for result in (base, revised)] == pytest.approx([-100, 80])
    assert base.metadata["execution_plan"]["plan_fingerprint"] != revised.metadata["execution_plan"]["plan_fingerprint"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_expired_risk_points_leave_the_committed_liquidation_and_disable_valuation(feedback):
    request = active_request()
    fresh, _ = execute(request, maintenance_inputs(), feedback)
    stale, _ = execute(request, maintenance_inputs(repeat_points=False), feedback)
    assert fills(stale) == fills(fresh)
    assert _rows(stale, "account.terminal_balances") == _rows(fresh, "account.terminal_balances")
    assert stale.nav is None
    unit, = stale.native.risk_summary()["actual"]["units"]
    assert unit["status"] == "Unavailable" and unit["nav"] is None
    assert any("StaleMark" in issue for issue in unit["issues"])
    assert any("StaleFx" in issue for issue in unit["issues"])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff,committed", ((C3 - 1, 0), (PRE_RECEIPT, 2)), ids=("pending-risk", "pending-receipt"))
def test_active_maintenance_checkpoint_keeps_one_cash_and_fee_history(feedback, cutoff, committed):
    request, inputs = active_request(), maintenance_inputs()
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    expected, actual_actor = execute(request, inputs, feedback)
    actor = RiskActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert len(fills(warm.result())) == committed
        assert actor.fill_views == []
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.caller() == actual_actor.caller()

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER,
    )
    with cold:
        actor = RiskActor.restore(caller)
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        outcome = cold.result(finalize=True)
        work = cold.continuation_work()
        assert work["inherited_nonzero_fills"] == committed
        assert work["physical_suffix"].original_nonzero_fills == 2 - committed
        assert facts(outcome) == facts(expected)
        assert actual_health(outcome) == pytest.approx(actual_health(expected))
        assert actor.caller() == actual_actor.caller()


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (C3 - 1, PRE_RECEIPT), ids=("pending-risk", "pending-receipt"))
@pytest.mark.parametrize("depth", (0, 4), ids=("zero-depth", "partial-depth"))
def test_maintenance_retires_standing_gtc_before_ioc(feedback, cutoff, depth):
    class RestingActor(RiskActor):
        def on_order_event(self, context):
            if context.received_at == ORDINARY_AT:
                # The simulated wick never reaches this resting buy.
                context.submit(place(ORDINARY, 0, price=59, lots=1).command)
            elif context.received_at != CANCEL_AT:
                super().on_order_event(context)

    request, inputs = active_request(), maintenance_inputs(depth=depth)
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    expected_actor = RestingActor()
    expected = endpoint().simulate(financial_request=request, market_inputs=inputs,
                                   strategy=expected_actor, feedback_policy=feedback)
    assert_literal_reduction(expected, expected_actor, feedback, depth=depth)
    cancel, = [row for row in reports(expected) if row["order_id"] == ORDINARY and row["report_kind"] == 7]
    assert cancel["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"
    assert (cancel["filled_count"], cancel["working_count"], cancel["terminal_unfilled_count"]) == (0, 0, 1)
    assert _clock(cancel) == (C3, C3, RECEIPT)
    terminal_reason = "IMMEDIATE_REMAINDER_CANCELED" if depth else "NO_TRADABLE_REMAINDER"
    terminal, = [row for row in reports(expected) if row["reason"] == terminal_reason]
    assert terminal["order_id"] == REDUCTION
    assert cancel["report_id"] < terminal["report_id"]
    if depth:
        assert cancel["report_id"] < fills(expected)[-1]["report_id"]

    actor = RestingActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert actor.fill_views == []
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.caller() == expected_actor.caller()

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER,
    )
    with cold:
        actor = RestingActor.restore(caller)
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(expected)
        assert actor.caller() == expected_actor.caller()


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("minute_offset", (0, 1), ids=("same-minute", "following-minute"))
def test_repeated_maintenance_uses_residual_position_and_new_depth(feedback, minute_offset):
    inputs = repeated_inputs(minute_offset=minute_offset)
    request = active_request()
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    assert BAR1M_REPEATED_CAPABILITY in prepared.request.handshake.required_capabilities
    result, actor = execute(request, inputs, feedback)
    assert result.metadata["bar1m_active_maintenance_v1"]["declared_maintenance_event_ids"] == (MANDATE_ID, RETRY_MANDATE)
    material = fills(result)
    assert [(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in material] == [
        (ENTRY, 100, 10), (REDUCTION, 66, 4), (RETRY, 67, 2),
    ]
    last_close = C3 + minute_offset * MINUTE
    last_receipt = RECEIPT + minute_offset * MINUTE
    assert _clock(material[-1]) == (last_close, last_close, last_receipt)
    position, = _rows(result, "account.terminal_positions")
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    assert (position["lots"], position["realized_native_count"], cash["available"], cash["reserved"]) == (4, -202, 92, 0)
    assert [row["count"] for row in _rows(result, "account.fees")] == [2, 2, 2]
    terminal, = [row for row in reports(result)
                 if row["order_id"] == RETRY and row["reason"] == "IMMEDIATE_REMAINDER_CANCELED"]
    assert (terminal["filled_count"], terminal["terminal_unfilled_count"]) == (2, 4)
    assert len([row for row in reports(result) if row["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]) == 1
    traced = [row["maintenance"] for row in result.native.modeled_bar_path_fills_v1()["rows"] if "maintenance" in row]
    assert [(row["mandate_event_id"], row["quote_event_id"]) for row in traced] == [
        (MANDATE_ID, inputs.active_maintenance.executable_quotes[0].event.event_id),
        (RETRY_MANDATE, inputs.active_maintenance.executable_quotes[1].event.event_id),
    ]
    assert actor.prefix[-1] == [PRE_RECEIPT, 0, 300, []]
    assert actor.fill_views[-1][:3] == [last_receipt, 4, 92]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("before_retry_mandate", (True, False), ids=("before-mandate", "before-receipt"))
def test_repeated_maintenance_warm_and_cold_do_not_replay_first_ioc(feedback, before_retry_mandate):
    request, inputs = active_request(), repeated_inputs(minute_offset=1)
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    expected, actual_actor = execute(request, inputs, feedback)
    cutoff = QUOTE_AT + MINUTE + 3 if before_retry_mandate else PRE_RECEIPT + MINUTE
    actor = RiskActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert len(fills(warm.result())) == (2 if before_retry_mandate else 3)
        assert actor.fill_views[-1][:3] == [RECEIPT, 6, 160]
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.caller() == actual_actor.caller()
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER,
    )
    with cold:
        actor = RiskActor.restore(caller)
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(expected)
        assert actor.caller() == actual_actor.caller()


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mark,depth,reason", (
    ("95", 2, None),
    ("65", 0, "NO_TRADABLE_REMAINDER"),
), ids=("recovered-headroom", "still-breached-with-zero-depth"))
def test_repeated_maintenance_needs_current_breach_and_local_depth(feedback, mark, depth, reason):
    result, _ = execute(active_request(), repeated_inputs(minute_offset=1, future_mark=mark, depth=depth), feedback)
    assert [row["order_id"] for row in fills(result)] == [ENTRY, REDUCTION]
    retry_reports = [row for row in reports(result) if row["order_id"] == RETRY]
    if reason is None:
        assert retry_reports == []
    else:
        terminal, = [row for row in retry_reports if row["reason"] == reason]
        assert (terminal["filled_count"], terminal["terminal_unfilled_count"]) == (0, 6)
    position, = _rows(result, "account.terminal_positions")
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    assert (position["lots"], cash["available"]) == (6, 160)


def test_repeated_maintenance_cannot_spend_quote_twice():
    with pytest.raises(ContractError, match="a quote can fund at most one"):
        prepare_bar1m_close(active_request(), repeated_inputs(reuse_quote=True),
                            feedback_policy="SEQUENTIAL_FEEDBACK")


def test_native_repeated_maintenance_rejects_a_quote_replay_with_another_event_id():
    feedback = "SEQUENTIAL_FEEDBACK"
    prepared = prepare_bar1m_close(active_request(), repeated_inputs(), feedback_policy=feedback)
    component = prepared.request.financial
    orders = component.order_bundle
    first, second = orders.opportunities
    alias = replace(first, event_id=second.event_id, source_id=second.source_id)
    lowered = replace(component, order_bundle=replace(orders, opportunities=(first, alias)))
    request = replace(prepared.request, financial=lowered)
    with pytest.raises(ValueError, match="maintenance quote already binds"):
        with NativeFinancialStreamSessionV2(request, feedback_policy=feedback) as stream:
            stream.state()


@pytest.mark.parametrize("identity", ("order_id", "task_id", "command_id"))
def test_repeated_maintenance_reserves_future_ids_on_both_routes(identity):
    class ConflictingActor:
        def on_order_event(self, context):
            command = place(ORDINARY, 0, price=70, lots=1).command
            context.submit(replace(command, **{identity: RETRY}))

    feedback = "SEQUENTIAL_FEEDBACK"
    request, inputs = active_request(), repeated_inputs(minute_offset=1)
    error = "callback cannot use reserved maintenance identities"
    with pytest.raises(ValueError, match=error):
        endpoint().simulate(financial_request=request, market_inputs=inputs, strategy=ConflictingActor(),
                            feedback_policy=feedback)
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 - 1) as stream:
        with pytest.raises(ValueError, match=error):
            stream.drain(ConflictingActor())


@pytest.mark.parametrize("options,error", (
    ({"late_mark": True}, "BAR1M_RISK_CAUSAL_ORDER"),
    ({"quote_fault": "late"}, "BAR1M_RISK_QUOTE_CLOCK"),
    ({"quote_fault": "stale"}, "BAR1M_RISK_QUOTE_CLOCK"),
    ({"missing_fx_cause": True}, "BAR1M_RISK_CAUSAL_ORDER"),
), ids=("future-mark", "unreceived-quote", "stale-quote", "missing-fx-cause"))
def test_maintenance_refuses_noncausal_authority_before_native(options, error, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("unqualified maintenance reached the native owner")

    monkeypatch.setattr("quantbt.backends.financial_order_adapter.native_financial_module", unexpected)
    actor = RiskActor()
    with pytest.raises(ContractError, match=error):
        endpoint().simulate(financial_request=active_request(), market_inputs=maintenance_inputs(**options),
                            strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
    assert actor.prefix == actor.fill_views == []



@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_trade_wick_cannot_activate_maintenance_with_a_healthy_qualified_mark(feedback):
    result, _ = execute(active_request(), maintenance_inputs(first_mark="81", future_high="120"), feedback)
    fill, = fills(result)
    assert fill["order_id"] == ENTRY
    assert all(row["order_id"] != REDUCTION and row["reason"] != "MODELED_BAR_MAINTENANCE_CANCEL"
               for row in reports(result))
    position, = _rows(result, "account.terminal_positions")
    assert position["lots"] == 10


def test_active_maintenance_checks_native_risk_age_at_posting_frontier():
    request = active_request()
    component = request.financial
    orders = component.order_bundle
    risk = orders.initial_risk
    mark, = risk.frame.marks
    # This age covers the raw mandate cursor, but expires before the C3 ledger.
    risk = replace(risk, frame=replace(risk.frame, marks=(replace(mark, maximum_age_ns=30 * SECOND),)))
    request = replace(request, financial=replace(component, order_bundle=replace(orders, initial_risk=risk)))
    with pytest.raises(ValueError, match="BAR1M_RISK_PRICE_COVERAGE"):
        prepare_bar1m_close(request, maintenance_inputs(), feedback_policy="SEQUENTIAL_FEEDBACK")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("quote_side", (-1, 1), ids=("wrong-side-bid", "eligible-ask"))
def test_active_maintenance_reduces_a_one_way_short_using_only_the_ask(feedback, quote_side):
    base = active_request()
    component = base.financial
    orders = component.order_bundle
    campaign, = orders.algorithm_bundle.tasks
    campaign = replace(campaign, template=replace(campaign.template, price_ticks=55, demand_count=5))
    orders = replace(orders, decision_times=(ORDINARY_AT, PRE_RECEIPT),
                     algorithm_bundle=replace(orders.algorithm_bundle, tasks=(campaign,)))
    request = replace(base, financial=replace(component, order_bundle=orders,
                      opening_balances=((0, 1, (350, *ZERO[1:])),)))

    market = maintenance_inputs(first_mark="145", future_mark="145", future_high="120")
    active = market.active_maintenance
    quote, = active.executable_quotes
    quote = replace(quote, event=replace(quote.event, side=quote_side, price_ticks=126))
    check = replace(active.maintenance, payload=(*active.maintenance.payload[:-1], 150))
    market = replace(market, active_maintenance=replace(active, maintenance=check, executable_quotes=(quote,)))

    class ShortActor:
        def on_order_event(self, context):
            if context.received_at == ORDINARY_AT:
                context.submit(place(ORDINARY, 0, side=-1, price=100, lots=10).command)
            elif context.received_at == PRE_RECEIPT:
                assert not context.known_position_count(0, 0)

    result = endpoint().simulate(financial_request=request, market_inputs=market,
                                 strategy=ShortActor(), feedback_policy=feedback)
    entry, *reductions = fills(result)
    assert (entry["order_id"], entry["side"], entry["fill_price_ticks"], entry["fill_delta_lots"]) == (
        ORDINARY, -1, 100, 10,
    )
    assert _clock(entry) == (C3, C3, RECEIPT)
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    position, = _rows(result, "account.terminal_positions")
    fees = [row["count"] for row in _rows(result, "account.fees")]
    if quote_side == 1:
        reduction, = reductions
        assert (reduction["order_id"], reduction["side"], reduction["fill_price_ticks"], reduction["fill_delta_lots"]) == (
            REDUCTION, 1, 126, 4,
        )
        assert _clock(reduction) == (C3, C3, RECEIPT)
        assert (cash["available"], cash["reserved"], position["lots"], position["realized_native_count"]) == (242, 0, -6, -104)
        assert fees == [2, 2]
    else:
        assert reductions == []
        assert any(row["order_id"] == REDUCTION and row["reason"] == "NO_TRADABLE_REMAINDER" for row in reports(result))
        assert (cash["available"], cash["reserved"], position["lots"], position["realized_native_count"]) == (348, 0, -10, 0)
        assert fees == [2]
