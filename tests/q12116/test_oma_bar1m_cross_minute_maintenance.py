"""A native isolated maintenance detection can survive a sealed minute."""

import base64
from dataclasses import asdict, replace
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MFundingInputsV1
from quantbt.core.carry import CarryEvent
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import BAR1M_CROSS_MINUTE_CAPABILITY, bar1m_maintenance_detection
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports

from .test_oma_bar1m_active_maintenance import (
    C2, C3, END, ENTRY, FX_ID, MARK_ID, PRE_RECEIPT, RECEIPT, SECOND, RiskActor,
    active_request, endpoint, maintenance_inputs,
)
from .test_oma_bar1m_close_stream import facts
from .test_oma_bar1m_multi_close import C4
from .test_oma_joint_funding_risk import _clock, _clock_events, _rows


DETECTION_AT = C2 + 22 * SECOND
QUOTE_AT = C3 + 26 * SECOND
ARRIVAL_AT = C3 + 28 * SECOND
ARRIVAL_EVENT = 601
ARRIVAL_ORDER = 301
ENTITLEMENT = 800
PAYMENT = 801
CALLER = "test.bar1m.cross-minute-maintenance.v1"


def cross_minute_case(*, first_mark="65", future_mark="65", depth=4, funded=False,
                      arrival_at=ARRIVAL_AT, quote_age=40 * SECOND):
    request = active_request()
    component = request.financial
    orders = replace(component.order_bundle, decision_times=(PRE_RECEIPT, C4 + 19))
    request = replace(request, financial=replace(component, order_bundle=orders))

    inputs = maintenance_inputs(depth=depth, first_mark=first_mark, future_mark=future_mark,
                                future_high="120")
    active = inputs.active_maintenance
    check = active.maintenance
    detection = bar1m_maintenance_detection(replace(
        check, economic_at=DETECTION_AT, available_at=DETECTION_AT, received_at=DETECTION_AT,
        causes=(MARK_ID, FX_ID),
    ), arrival_event_id=ARRIVAL_EVENT, arrival_at=arrival_at)
    quotes = tuple(replace(row, known_at=QUOTE_AT + 1, event=replace(
        row.event, economic_at=QUOTE_AT, available_at=QUOTE_AT + 2, received_at=QUOTE_AT + 3,
        maximum_age_ns=quote_age,
    )) for row in active.executable_quotes)
    causes = (MARK_ID + 1, FX_ID + 1, detection.event_id, *(row.event.event_id for row in quotes))
    funding = None
    if funded:
        entitled_at = C3 + 23 * SECOND
        entitlement = CarryEvent(ENTITLEMENT, "funding_entitlement", (0, 0, 10),
                                 entitled_at, entitled_at, 18_000, 0, reference="100",
                                 received_at=entitled_at + 1)
        payment = CarryEvent(PAYMENT, "funding_payment", (ENTITLEMENT,), arrival_at - 1,
                             arrival_at, 18_000, 1, rate="0.002", received_at=C4 + 25,
                             causes=(ENTITLEMENT,))
        funding = Bar1MFundingInputsV1(entitlement=entitlement, payment=payment)
        causes += (PAYMENT,)
    arrival = replace(check, event_id=ARRIVAL_EVENT, source_sequence=1,
                      economic_at=arrival_at, available_at=arrival_at, received_at=arrival_at,
                      payload=(0, 0, ARRIVAL_ORDER, ARRIVAL_ORDER, ARRIVAL_ORDER, 10, 66), causes=causes)
    return request, replace(inputs, active_maintenance=replace(
        active, maintenance=detection, additional_checks=(arrival,), executable_quotes=quotes,
        funding=funding,
    ))


def execute(request, inputs, feedback):
    actor = RiskActor()
    result = endpoint().simulate(financial_request=request, market_inputs=inputs,
                                 strategy=actor, feedback_policy=feedback)
    return result, actor


def cash_and_position(result):
    cash, = [row for row in _rows(result, "account.terminal_balances") if row["currency"] == 1]
    position, = _rows(result, "account.terminal_positions")
    return cash["available"], cash["reserved"], position["lots"], position["realized_native_count"]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("first_mark,future_mark,depth,funded,expected", (
    ("65", "65", 4, False, (160, 0, 6, -136)),
    ("65", "65", 0, False, (298, 0, 10, 0)),
    ("65", "80", 4, False, (298, 0, 10, 0)),
    ("80", "65", 4, False, (298, 0, 10, 0)),
    ("65", "65", 4, True, (158, 0, 6, -136)),
), ids=("reduces", "zero-depth", "recovers", "healthy-at-detection", "funding-before-arrival"))
def test_cross_minute_arrival_uses_actual_risk_and_eligible_depth(feedback, first_mark, future_mark, depth,
                                                                 funded, expected):
    request, inputs = cross_minute_case(first_mark=first_mark, future_mark=future_mark, depth=depth,
                                       funded=funded)
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    assert BAR1M_CROSS_MINUTE_CAPABILITY in prepared.request.handshake.required_capabilities
    result, actor = execute(request, inputs, feedback)
    assert cash_and_position(result) == expected
    reduction = expected[2] == 6
    assert [row["count"] for row in _rows(result, "account.fees")] == ([2, 2] if reduction else [2])
    material = fills(result)
    assert [(row["order_id"], row["side"], row["fill_price_ticks"], row["fill_delta_lots"])
            for row in material] == [(ENTRY, 1, 100, 10), *([(ARRIVAL_ORDER, -1, 66, 4)] if reduction else [])]
    assert _clock(material[0]) == (C3, C3, RECEIPT)
    assert actor.fill_views[0][:3] == [RECEIPT, 10, 298]
    if reduction:
        received_at = C4 + (25 if funded else 20)
        assert _clock(material[-1]) == (C4, C4, received_at)
        assert actor.fill_views[-1][:3] == [received_at, 6, expected[0]]
    arrival_reports = [row for row in reports(result) if row["order_id"] == ARRIVAL_ORDER]
    if not depth:
        terminal, = [row for row in arrival_reports if row["reason"] == "NO_TRADABLE_REMAINDER"]
        assert (terminal["filled_count"], terminal["terminal_unfilled_count"]) == (0, 10)
    elif not reduction:
        assert not arrival_reports
    clocks = _clock_events(result)
    assert _clock(clocks[inputs.active_maintenance.maintenance.event_id]) == (DETECTION_AT,) * 3
    assert _clock(clocks[ARRIVAL_EVENT]) == (ARRIVAL_AT,) * 3
    if funded:
        assert _rows(result, "carry.funding_payments") == [
            {"payment_id": PAYMENT, "entitlement": ENTITLEMENT, "amount": -2, "revision": 0},
        ]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("horizon", (C3, C4 + 19), ids=("pending-arrival", "pending-feedback"))
def test_cross_minute_pending_native_witness_restores(feedback, horizon):
    request, inputs = cross_minute_case()
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    expected, expected_actor = execute(request, inputs, feedback)
    actor = RiskActor()
    with Bar1MCloseStreamV1(prepared, horizon=horizon) as warm:
        warm.drain(actor)
        assert [row["order_id"] for row in fills(warm.result())] == (
            [ENTRY] if horizon == C3 else [ENTRY, ARRIVAL_ORDER]
        )
        assert len(actor.fill_views) == int(horizon >= RECEIPT)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.caller() == expected_actor.caller()

    archive = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    restored, caller = Bar1MCloseStreamV1.restore(
        prepared, archive, expected_sha256=archive.fingerprint, caller_schema=CALLER,
    )
    with restored:
        actor = RiskActor.restore(caller)
        restored.append(END, expected_generation=0)
        restored.drain(actor)
        assert facts(restored.result(finalize=True)) == facts(expected)
        assert actor.caller() == expected_actor.caller()


def detached_reader():
    record = json.load(sys.stdin)
    import quantbt
    from _quantbt_native import _quantbt_native as native

    assert str(Path(quantbt.__file__).resolve()) == record["core"]
    assert str(Path(native.__file__).resolve()) == record["native"]
    request, inputs = cross_minute_case()
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=record["feedback"])
    checkpoint = Bar1MCloseCheckpointV1.from_manifest(record["manifest"], base64.b64decode(record["packet"]))
    cold, caller = Bar1MCloseStreamV1.restore(prepared, checkpoint, expected_sha256=record["seal"], caller_schema=CALLER)
    with cold:
        actor = RiskActor.restore(caller)
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        result = cold.result(finalize=True)
        assert cash_and_position(result) == (160, 0, 6, -136)
        assert [row["order_id"] for row in fills(result)] == [ENTRY, ARRIVAL_ORDER]
        assert actor.fill_views[-1][:3] == [C4 + 20, 6, 160]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_cross_minute_detection_recovers_in_a_detached_process(feedback):
    import quantbt
    from _quantbt_native import _quantbt_native as native

    request, inputs = cross_minute_case()
    prepared = prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3) as owner:
        actor = RiskActor()
        owner.drain(actor)
        checkpoint = owner.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
    record = dict(manifest=checkpoint.manifest(), seal=checkpoint.fingerprint, feedback=feedback,
                  packet=base64.b64encode(checkpoint.packet).decode("ascii"),
                  core=str(Path(quantbt.__file__).resolve()), native=str(Path(native.__file__).resolve()))
    admitted_paths = [str(Path(record[field]).parents[1]) for field in ("core", "native")]
    child_path = list(dict.fromkeys([*admitted_paths, *sys.path]))
    entry = f"import sys; sys.path[:] = {child_path!r}; from {__name__} import detached_reader; detached_reader()"
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
                            text=True, capture_output=True, timeout=45, check=False)
    assert worker.returncode == 0, worker.stderr


def test_cross_minute_refuses_a_sealed_boundary_and_stale_quote():
    feedback = FEEDBACK_POLICIES[0]
    with pytest.raises(ValueError, match="BAR1M_RISK_DELAY.*next minute"):
        prepare_bar1m_close(*cross_minute_case(arrival_at=C3), feedback_policy=feedback)
    with pytest.raises(ContractError, match="BAR1M_RISK_QUOTE_CLOCK"):
        prepare_bar1m_close(*cross_minute_case(quote_age=1), feedback_policy=feedback)


def test_cross_minute_requires_native_capability_before_early_stream(monkeypatch):
    feedback = FEEDBACK_POLICIES[0]
    prepared = prepare_bar1m_close(*cross_minute_case(), feedback_policy=feedback)
    handshake = prepared.request.handshake
    descriptor = replace(handshake, required_capabilities=tuple(
        cap for cap in handshake.required_capabilities if cap != BAR1M_CROSS_MINUTE_CAPABILITY
    ))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(q121_boundary_descriptor=lambda: asdict(descriptor)))
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY.*bar1m_cross_minute_maintenance_v1"):
        Bar1MCloseStreamV1(prepared, horizon=C2)
