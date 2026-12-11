"""Actual modeled fixing visits own BAR1M accrual and its revisions."""

from dataclasses import asdict, replace
import json
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.carry import BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import ACTIVE_MAINTENANCE_CONTRACT, prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row

from .test_bar1m_pooled_composition import cold_result
from .test_bar1m_pooled_trading import PoolReader, _side_bound_pool, pool_case
from .test_hedge_bar1m import SHORT, scenario, simulate
from .test_oma_bar1m_active_maintenance import C2, C3, END, ENTRY, RECEIPT, REDUCTION, derivative_bundle
from .test_oma_bar1m_cross_pool_delayed_maintenance import END as POOL_END
from .test_oma_bar1m_cross_pool_funding import FIXING_AT as POOL_FIXING_AT
from .test_oma_bar1m_intraminute_funding import (
    CORRECTION, ENTITLEMENT, NEXT_ENTITLEMENT, NEXT_PAYMENT, PAYMENT, SCHEMA,
    Actor, corrected_funding_inputs, endpoint, execute, market, request,
)
from .test_oma_bar1m_multi_close import C4
from .test_oma_joint_funding_risk import _clock, _rows


def episodes(result):
    page = result.native.modeled_bar_funding_episodes_v1()
    if page is None:
        return []
    assert page["schema"] == "quantbt.modeled_bar_funding_episodes.v1"
    assert page["evidence_class"] == "modeled_path"
    return page["rows"]


def opening_operation(result, order):
    report, = [row for row in fills(result) if row["order_id"] == order]
    fill, = [row for row in result.native.modeled_bar_path_fills_v1()["rows"]
             if row["report_id"] == report["report_id"]]
    return fill["operation_id"]


def assert_cash_custody(result, rows):
    operations = [row for row in _rows(result, "account.operations") if row.get("channel") == "Funding"]
    assert {row["operation_id"] for row in operations} == {
        row["cash_operation_id"] for row in rows if row["amount_count"]
    }
    postings = _rows(result, "account.cash_postings")
    for row in rows:
        if not row["amount_count"]:
            assert row["cash_operation_id"] is None
            assert row["account_report_id"] is None
            continue
        operation, = [op for op in operations if op["operation_id"] == row["cash_operation_id"]]
        posting, = [item for item in postings if item["operation_id"] == operation["operation_id"]]
        source = row["settlement"]
        assert (operation["correlation_id"], operation["economic_at"], operation["available_at"]) == (
            source["source_event_id"], source["booked_at"], source["booked_at"],
        )
        assert (posting["account"], posting["currency"]) == (row["account"], row["settlement_currency"])
        assert posting["after_count"] - posting["before_count"] == row["amount_count"]
        assert row["account_report_id"] is not None


def with_later_fixing(inputs, received_at):
    active = inputs.active_maintenance
    funding = active.funding
    return replace(inputs, active_maintenance=replace(active, funding=replace(
        funding, entitlement=replace(funding.entitlement, received_at=received_at),
    )))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_late_fixing_holds_both_fill_and_funding_reports_until_received(feedback):
    fixing_at = RECEIPT + 6
    cutoff = RECEIPT + 1
    inputs = with_later_fixing(market(), fixing_at)
    prepared = prepare_bar1m_close(request(), inputs, feedback_policy=feedback)
    assert BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY in prepared.request.handshake.required_capabilities
    result, views = execute(inputs, feedback)
    assert [row for row in views if row[0] == cutoff] == [[cutoff, 0, 200]]
    assert views[-1] == [fixing_at, 6, 126]
    assert [(row["order_id"], _clock(row)) for row in fills(result)] == [
        (ENTRY, (C3, C3, fixing_at)), (REDUCTION, (C3, C3, fixing_at)),
    ]
    funded, = episodes(result)
    assert (funded["eligible_lots"], funded["amount_count"]) == (10, -2)
    assert funded["fixing"]["source_received_at"] == fixing_at
    bill_clock = funded["settlement"]
    assert bill_clock["source_received_at"] < fixing_at
    assert (bill_clock["booked_at"], bill_clock["received_at"]) == (C3, fixing_at)
    assert_cash_custody(result, [funded])
    assert result.metadata[ACTIVE_MAINTENANCE_CONTRACT]["funded_episode_attribution"] == "NATIVE_POSITION_EPISODE"

    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        partial = warm.result()
        assert episodes(partial) == []
        assert partial.metadata[ACTIVE_MAINTENANCE_CONTRACT]["funded_episode_attribution"] == "NATIVE_POSITION_EPISODE"
        checkpoint = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert actor.views == views
        assert episodes(warm.result(finalize=True)) == [funded]

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
    with cold:
        assert episodes(cold.result()) == []
        actor = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert actor.views == views
        assert episodes(cold.result(finalize=True)) == [funded]


def test_extended_fixing_frontier_requires_native_support_before_owner_open(monkeypatch):
    feedback = FEEDBACK_POLICIES[0]
    fixing_at = RECEIPT + 6
    control = prepare_bar1m_close(request(), with_later_fixing(market(payment_received=fixing_at), fixing_at),
                                  feedback_policy=feedback)
    assert BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY not in control.request.handshake.required_capabilities
    assert control.metadata()[ACTIVE_MAINTENANCE_CONTRACT]["funded_episode_attribution"] == "UNSUPPORTED"
    prepared = prepare_bar1m_close(request(), with_later_fixing(market(), fixing_at), feedback_policy=feedback)
    handshake = prepared.request.handshake
    predecessor = replace(handshake, required_capabilities=tuple(
        capability for capability in handshake.required_capabilities
        if capability != BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY
    ))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
        q121_boundary_descriptor=lambda: asdict(predecessor),
    ))
    with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY}"):
        Bar1MCloseStreamV1(prepared, horizon=C2)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("entry_after_entitlement", (False, True), ids=("opens-first", "fixes-first"))
def test_same_seal_funding_uses_the_actual_episode_at_fixing(feedback, entry_after_entitlement):
    result, _ = execute(market(entry_after_entitlement=entry_after_entitlement), feedback)
    funded, = episodes(result)
    assert (funded["fixing"]["booked_at"], funded["settlement"]["booked_at"]) == (C3, C3)
    assert funded["fixing"]["visit_dispatch"] < funded["settlement"]["visit_dispatch"]
    assert (funded["eligible_lots"], funded["amount_count"]) == (
        (0, 0) if entry_after_entitlement else (10, -2)
    )
    opening = opening_operation(result, ENTRY)
    assert funded["opening_operation_id"] == (None if entry_after_entitlement else opening)
    assert_cash_custody(result, [funded])


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_original_episode_holds_signed_correction_until_receipt_through_restore(feedback):
    inputs = corrected_funding_inputs()
    correction, = inputs.active_maintenance.funding.corrections
    target = request()
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=Actor(),
                                 feedback_policy=feedback)
    rows = episodes(result)
    assert [(r["payment_event_id"], r["revision"], r["fixing"]["source_event_id"],
             r["eligible_lots"], r["amount_count"]) for r in rows] == [
        (PAYMENT, 0, ENTITLEMENT, 10, -2),
        (NEXT_PAYMENT, 0, NEXT_ENTITLEMENT, 6, -6),
        (PAYMENT, 1, ENTITLEMENT, 10, -2),
    ]
    assert {r["opening_operation_id"] for r in rows} == {opening_operation(result, ENTRY)}
    original, _, revised = rows
    assert revised["fixing"] == original["fixing"]
    assert revised["settlement"]["source_event_id"] == CORRECTION
    assert (revised["settlement"]["source_economic_at"],
            revised["settlement"]["source_available_at"],
            revised["settlement"]["source_received_at"],
            revised["settlement"]["booked_at"], revised["settlement"]["received_at"]) == (
        correction.economic_at, correction.available_at, correction.received_at, C4, C4 + 40,
    )
    assert_cash_custody(result, rows)

    cutoff = C4 + 26
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert episodes(warm.result()) == [original]
        checkpoint = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert episodes(warm.result(finalize=True)) == rows

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA,
    )
    with cold:
        actor = Actor(json.loads(caller))
        assert episodes(cold.result()) == [original]
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert episodes(cold.result(finalize=True)) == rows


def four_revision_market():
    inputs = corrected_funding_inputs()
    active = inputs.active_maintenance
    original = active.funding.payment
    corrections = list(active.funding.corrections)
    # Revision 2 is a zero delta, revision 3 changes the bill into a
    # credit, and revision 4 returns it to a debit.
    for rate in ("0.004", "-0.001", "0.003"):
        previous = corrections[-1]
        corrections.append(replace(
            previous, event_id=previous.event_id + 1, source_sequence=previous.source_sequence + 1,
            revision=previous.revision + 1, rate=rate, causes=(original.event_id, previous.event_id),
            economic_at=previous.economic_at + MINUTE, available_at=previous.available_at + MINUTE,
            received_at=previous.received_at + MINUTE,
        ))

    final_seal = C4 + 3 * MINUTE
    bars = [bar.to_dict() for bar in inputs.execution_minutes.rows]
    bars[-1]["effective_to_ns"] = START + C4 + MINUTE
    for seal in range(C4 + MINUTE, final_seal + 1, MINUTE):
        bars.append(row("trade", START + seal - MINUTE, START + seal, START + seal + MINUTE,
                        index=len(bars), price="100", volume="0"))

    # Carry the existing declared prices forward through each additional
    # minute using independent mark/FX source observations.
    points = active.point_risk
    groups = [[point.to_dict() for point in points.source.rows if point.kind == kind]
              for kind in ("mark", "fx")]
    for group in groups:
        for _ in range(3):
            previous = group[-1]
            following = {**previous, "record_id": f"{group[0]['record_id']}-revision-{len(group)}"}
            for clock in ("event_ns", "effective_from_ns", "effective_to_ns",
                          "known_ns", "available_ns", "received_ns"):
                following[clock] += MINUTE
            group.append(following)
    point_source = bundle("funding-episode-four-vintages-points", tuple(groups))
    point_risk = replace(points, source=point_source,
                         risk_interval=DataIntervalV1(points.risk_interval.start_ns,
                                                      points.risk_interval.end_ns + 3 * MINUTE))
    market = replace(inputs,
                     execution_minutes=derivative_bundle("funding-episode-four-vintages-bars", (bars,)),
                     execution_interval=DataIntervalV1(inputs.execution_interval.start_ns, START + final_seal),
                     active_maintenance=replace(active, point_risk=point_risk,
                                                funding=replace(active.funding, corrections=tuple(corrections))))
    target = request()
    end = final_seal + 100
    component = target.financial
    terminal = component.risk_request
    orders = component.order_bundle
    algorithms = orders.algorithm_bundle
    campaign, = algorithms.tasks
    orders = replace(orders, algorithm_bundle=replace(
        algorithms, tasks=(replace(campaign, deadline_at=end + 10),),
    ))
    target = replace(target, financial=replace(
        component, as_of=end, order_bundle=orders,
        risk_request=replace(terminal, frame=replace(terminal.frame, as_of=end)),
    ))
    return target, market, end


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_four_corrections_anchor_signed_deltas_to_the_original_episode(feedback):
    target, inputs, end = four_revision_market()
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=Actor(),
                                 feedback_policy=feedback)
    rows = episodes(result)
    original, = [row for row in rows if row["payment_event_id"] == PAYMENT and row["revision"] == 0]
    bill = [row for row in rows if row["payment_event_id"] == PAYMENT]
    assert [(row["settlement"]["source_event_id"], row["revision"], row["amount_count"])
            for row in bill] == [(PAYMENT, 0, -2), (CORRECTION, 1, -2), (CORRECTION + 1, 2, 0),
                                (CORRECTION + 2, 3, 5), (CORRECTION + 3, 4, -4)]
    opening = opening_operation(result, ENTRY)
    for revision, row in enumerate(bill[1:], 1):
        seal = C4 + (revision - 1) * MINUTE
        assert row["fixing"] == original["fixing"]
        assert (row["opening_operation_id"], row["eligible_lots"]) == (opening, 10)
        assert (row["settlement"]["booked_at"], row["settlement"]["received_at"]) == (seal, seal + 40)
    assert_cash_custody(result, rows)
    payments = _rows(result, "carry.funding_payments")
    assert [(payment["payment_id"], payment["revision"], payment["amount"]) for payment in payments] == [
        (PAYMENT, 4, -3), (NEXT_PAYMENT, 0, -6),
    ]
    balance, = _rows(result, "account.terminal_balances")
    assert (balance["account"], balance["currency"], balance["available"]) == (0, 1, 119)

    cutoff = C4 + 2 * MINUTE + 26
    expected_prefix = [row for row in rows if row["settlement"]["received_at"] <= cutoff]
    assert [row["revision"] for row in expected_prefix if row["payment_event_id"] == PAYMENT] == [0, 1, 2]
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert episodes(warm.result()) == expected_prefix
        checkpoint = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(end, expected_generation=0)
        warm.drain(actor)
        assert episodes(warm.result(finalize=True)) == rows

    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA,
    )
    with cold:
        assert episodes(cold.result()) == expected_prefix
        cold.append(end, expected_generation=0)
        cold.drain(Actor(json.loads(caller)))
        assert episodes(cold.result(finalize=True)) == rows


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("late_fixing", (False, True), ids=("ordered", "late-one-side"))
def test_physical_long_and_short_on_one_instrument_keep_separate_episodes(feedback, late_fixing):
    target, inputs = scenario()
    fixing_at = C3 + 30
    if late_fixing:
        inputs = with_later_fixing(inputs, fixing_at)
        prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
        assert BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY in prepared.request.handshake.required_capabilities
    result, _ = simulate(target, inputs, feedback)
    rows = episodes(result)
    assert {(r["position_side"], r["eligible_lots"], r["amount_count"], r["opening_operation_id"])
            for r in rows} == {
        ("long", 10, -10, opening_operation(result, ENTRY)),
        ("short", -6, 6, opening_operation(result, SHORT)),
    }
    assert {(r["account"], r["instrument"], r["settlement_currency"]) for r in rows} == {(0, 0, 1)}
    if late_fixing:
        assert {r["settlement"]["received_at"] for r in rows} == {fixing_at}
        assert {r["fixing"]["source_received_at"] for r in rows} == {
            fixing_at, inputs.active_maintenance.additional_funding[0].entitlement.received_at,
        }
    assert_cash_custody(result, rows)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_three_traded_wallets_have_independent_native_funding_custody(feedback):
    target, inputs = _side_bound_pool(*pool_case(third_traded=True, funding=True))
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    result = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=PoolReader(),
                                 feedback_policy=feedback)
    rows = episodes(result)
    assert {(r["account"], r["instrument"], r["position_side"], r["settlement_currency"],
             r["eligible_lots"], r["amount_count"]) for r in rows} == {
        (0, 0, "long", 1, 10, -9),
        (1, 1, "short", 2, -10, 11),
        (1, 2, "long", 3, 6, -6),
    }
    postings = _rows(result, "account.position_postings")
    for row in rows:
        opening, = [p for p in postings if p["operation_id"] == row["opening_operation_id"]]
        assert (opening["account"], opening["instrument"], opening["position_side"]) == (
            row["account"], row["instrument"], row["position_side"],
        )
        assert opening["before_lots"] == 0 and opening["after_lots"] == row["eligible_lots"]
    assert_cash_custody(result, rows)
    restored = cold_result(prepared, PoolReader, POOL_FIXING_AT + 5, POOL_END)
    assert episodes(restored) == rows
