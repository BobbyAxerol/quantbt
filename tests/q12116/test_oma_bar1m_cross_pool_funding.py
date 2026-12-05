"""A single primary-market fixing and payment before delayed pooled maintenance."""
import base64
from dataclasses import asdict, replace
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

import quantbt
from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MFundingInputsV1
from quantbt.core.carry import CarryEvent
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import BAR1M_CROSS_POOL_FUNDING_CAPABILITY
from quantbt.planning.bar1m import ACTIVE_MAINTENANCE_CONTRACT, prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports

from .test_oma_bar1m_cross_pool_delayed_maintenance import (
    ARRIVAL_AT, ARRIVAL_ORDER, C2, C4, C5, END, SECOND,
    _clock_events, _terminal_fingerprint, delayed_pool_case,
)
from .test_oma_bar1m_coherent_cross_market import CrossActor, _execute, _pool_oracle
from .test_oma_joint_funding_risk import _clock, _rows


FIXING_AT = C4 + 23 * SECOND
PAYMENT_AT = C4 + 24 * SECOND
RECEIPT_AT = C5 + 25
ENTITLEMENT = 920
PAYMENT = 921
CALLER = "test.bar1m.cross_pool_funding.v1"


def funded_case(*, rate="0.01", fixing_lots=10, account=0, instrument=0, payment_at=PAYMENT_AT,
                hedge_expires_before_close=False):
    options = dict(right=("110", "110", "110"), hedge_expires_before_close=True) if hedge_expires_before_close else {}
    request, market = delayed_pool_case(**options)
    entitlement = CarryEvent(ENTITLEMENT, "funding_entitlement", (account, instrument, fixing_lots),
        FIXING_AT, FIXING_AT, 18_000, 0, reference="90", received_at=FIXING_AT + 1)
    payment = CarryEvent(PAYMENT, "funding_payment", (ENTITLEMENT,), payment_at - 1, payment_at,
        18_000, 1, rate=rate, received_at=RECEIPT_AT, causes=(ENTITLEMENT,))
    active = market.active_maintenance
    arrival, = active.additional_checks
    return request, replace(market, active_maintenance=replace(
        active, funding=Bar1MFundingInputsV1(entitlement=entitlement, payment=payment),
        additional_checks=(replace(arrival, causes=(*arrival.causes, PAYMENT)),),
    ))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate,amount,cash,lots,nav,mm", (
    ("0.01", -9, 165, 6, 15, 16.4),
    ("-0.02", 18, 214, 10, 24, 20),
), ids=("debit-and-partial", "credit-and-recovery"))
def test_pooled_funding_changes_arrival_ledger_only_once(feedback, rate, amount, cash, lots, nav, mm):
    request, market = funded_case(rate=rate, fixing_lots=97)
    result, actor = _execute(request, market, feedback)
    realized = -20 if lots == 6 else 0
    _pool_oracle(result, cash=cash, lots=lots, realized=realized, nav=nav, mm=mm, headroom=nav - mm)
    entitlement, = _rows(result, "carry.entitlements")
    assert (entitlement["lots"], entitlement["requested_lots"], entitlement["paid"]) == (10, 97, True)
    assert _rows(result, "carry.funding_payments") == [
        dict(payment_id=PAYMENT, entitlement=ENTITLEMENT, amount=amount, revision=0),
    ]
    posting, = (row for row in _rows(result, "account.operations") if row.get("channel") == "Funding")
    assert (posting["economic_at"], posting["available_at"]) == (C5, C5)
    assert [row["count"] for row in _rows(result, "account.fees")] == ([2, 2, 2] if lots == 6 else [2, 2])
    clocks = _clock_events(result)
    assert _clock(clocks[ENTITLEMENT]) == (FIXING_AT, FIXING_AT, FIXING_AT + 1)
    assert _clock(clocks[PAYMENT]) == (PAYMENT_AT - 1, PAYMENT_AT, RECEIPT_AT)
    reductions = [row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER]
    if lots == 6:
        fill, = reductions
        assert _clock(fill) == (C5, C5, RECEIPT_AT)
        assert (fill["fill_delta_lots"], fill["fill_price_ticks"]) == (4, 95)
    else:
        assert not reductions
        assert all(row["reason"] != "MODELED_BAR_MAINTENANCE_CANCEL" for row in reports(result))
    assert [view for view in actor.views if view[0] == C5 + 19] == [[C5 + 19, 10, -10, 196, 10]]
    assert actor.views[-1][1:] == [lots, -10, cash, 10]
    assert result.metadata[ACTIVE_MAINTENANCE_CONTRACT]["funding_booking_clock"] == "SEALED_CLOSE"


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_pooled_funding_uses_cursor_for_recovery_and_checks_commit_for_a_breach(feedback):
    recovered, _ = _execute(*funded_case(rate="-0.02", hedge_expires_before_close=True), feedback)
    _pool_oracle(recovered, cash=214, lots=10, realized=0, nav=24, mm=20, headroom=4)
    assert not any(row["order_id"] == ARRIVAL_ORDER for row in reports(recovered))

    with pytest.raises(ValueError, match="MODELED_BAR_PATH_EXECUTION_TERMINAL") as fault:
        _execute(*funded_case(hedge_expires_before_close=True), feedback)
    partial = NativeFinancialReplayResult(native=fault.value.quantbt_financial_partial, metadata={})
    assert partial.native.order_execution.original_fill_count == 2
    assert all(row["order_id"] != ARRIVAL_ORDER and row["reason"] != "MODELED_BAR_MAINTENANCE_CANCEL"
               for row in reports(partial))
    assert [row["available"] for row in _rows(partial, "account.terminal_balances")] == [187, 10]


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (FIXING_AT, C5 + 20), ids=("before-payment", "before-publication"))
def test_pooled_funding_detached_restore_preserves_committed_cash_and_client_clock(feedback, cutoff):
    request, market = funded_case()
    expected, expected_actor = _execute(request, market, feedback)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert BAR1M_CROSS_POOL_FUNDING_CAPABILITY in prepared.request.handshake.required_capabilities
    actor = CrossActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as owner:
        owner.drain(actor)
        assert all(view[0] < RECEIPT_AT for view in actor.views)
        checkpoint = owner.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
        admitted = owner.append(END, expected_generation=0)
        assert owner.append(END, expected_generation=0) == admitted
        owner.drain(actor)
        assert _terminal_fingerprint(owner.result(finalize=True)) == _terminal_fingerprint(expected)
        assert actor.views == expected_actor.views

    from _quantbt_native import _quantbt_native as native

    record = dict(manifest=checkpoint.manifest(), seal=checkpoint.fingerprint, feedback=feedback,
                  packet=base64.b64encode(checkpoint.packet).decode("ascii"), views=expected_actor.views,
                  terminal=_terminal_fingerprint(expected), payment=_rows(expected, "carry.funding_payments"),
                  core=str(Path(quantbt.__file__).resolve()), native=str(Path(native.__file__).resolve()))
    origins = [str(Path(record[field]).parents[1]) for field in ("core", "native")]
    child_path = list(dict.fromkeys([*origins, *sys.path]))
    entry = f"import sys; sys.path[:] = {child_path!r}; from {__name__} import detached_reader; detached_reader()"
    worker = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", entry], input=json.dumps(record),
                            text=True, capture_output=True, timeout=45, check=False)
    assert worker.returncode == 0, worker.stderr


def detached_reader():
    from _quantbt_native import _quantbt_native as native

    record = json.load(sys.stdin)
    assert str(Path(quantbt.__file__).resolve()) == record["core"]
    assert str(Path(native.__file__).resolve()) == record["native"]
    prepared = prepare_bar1m_close(*funded_case(), feedback_policy=record["feedback"])
    checkpoint = Bar1MCloseCheckpointV1.from_manifest(
        record["manifest"], base64.b64decode(record["packet"]))
    restored, caller = Bar1MCloseStreamV1.restore(
        prepared, checkpoint, expected_sha256=record["seal"], caller_schema=CALLER)
    with restored:
        actor = CrossActor(json.loads(caller))
        restored.append(END, expected_generation=checkpoint.progress.generation)
        restored.drain(actor)
        result = restored.result(finalize=True)
        assert _terminal_fingerprint(result) == record["terminal"]
        assert _rows(result, "carry.funding_payments") == record["payment"]
        assert actor.views == record["views"]


@pytest.mark.parametrize("options,reason", (
    ({"instrument": 1}, "BAR1M_FUNDING_CLOCK"),
    ({"account": 1}, "BAR1M_FUNDING_CLOCK"),
    ({"payment_at": ARRIVAL_AT}, "BAR1M_POOL_FUNDING_CLOCK"),
    ({"payment_at": ARRIVAL_AT + 1}, "BAR1M_RISK_CAUSAL_ORDER"),
))
def test_pooled_funding_refuses_unsupported_authority_and_clock(options, reason):
    with pytest.raises(ValueError, match=reason):
        prepare_bar1m_close(*funded_case(**options), feedback_policy=FEEDBACK_POLICIES[0])


def test_pooled_funding_negotiates_new_capability_before_first_close(monkeypatch):
    prepared = prepare_bar1m_close(*funded_case(), feedback_policy=FEEDBACK_POLICIES[0])
    handshake = prepared.request.handshake
    old_descriptor = replace(handshake, required_capabilities=tuple(
        capability for capability in handshake.required_capabilities
        if capability != BAR1M_CROSS_POOL_FUNDING_CAPABILITY))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(
        q121_boundary_descriptor=lambda: asdict(old_descriptor)))
    with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{BAR1M_CROSS_POOL_FUNDING_CAPABILITY}"):
        Bar1MCloseStreamV1(prepared, horizon=C2)
