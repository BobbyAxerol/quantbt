"""AG481. BAR1M funding and IOC, reporting FX 2, final and intermediate client views."""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_oma_bar1m_active_maintenance import (
    C3,
    END,
    ENTRY,
    PRE_RECEIPT,
    RECEIPT,
    REDUCTION,
)
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_intraminute_funding import (
    CORRECTION,
    ENTITLEMENT,
    NEXT_ENTITLEMENT,
    NEXT_PAYMENT,
    PAYMENT,
    PAYMENT_AT,
    SCHEMA,
    Actor,
    assert_funding,
    corrected_funding_inputs,
    execute,
    market,
    request as funding_request,
)
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_oma_risk_actions import actual_health

SEED = 20261481


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [0, 1, 2, 3, 4])
def test_ag481_h1a_one_lot_ioc_depth_step_in_funded_mm_minute(
    request, feedback: str, depth: int
):
    inputs = market(depth=depth)
    result, views = execute(inputs, feedback)
    assert_funding(result, 10, -2)
    pos_row, = _rows(result, "account.terminal_positions")
    cash_row, = [r for r in _rows(result, "account.terminal_balances") if r["currency"] == 1]
    health = tuple(float(x) for x in actual_health(result))

    # FX reporting multiplier is 2.0 (reporting=0, quote=1):
    # exp_nav = 2 * (exp_cash - 19 * exp_lots), exp_mm = 1.62 * exp_lots.
    exp_lots = 10 - depth
    exp_cash = 198 - 18 * depth
    exp_nav = 2 * (exp_cash - 19 * exp_lots)
    exp_mm = round(exp_lots * 1.62, 6)
    exp_def = max(0.0, exp_mm - exp_nav)
    assert (int(pos_row["lots"]), int(cash_row["available"])) == (exp_lots, exp_cash)
    assert health == pytest.approx((exp_nav, exp_mm, exp_def))
    assert [r for r in views if r[0] == PRE_RECEIPT] == [[PRE_RECEIPT, 0, 200]]
    assert views[-1] == [RECEIPT + 1, exp_lots, exp_cash]

    _record({
        "round": "AG481", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback": feedback, "depth": depth},
        "got": {"lots": int(pos_row["lots"]), "cash": int(cash_row["available"]),
                "health": list(health), "client_last_view": views[-1]},
        "exp": {"lots": exp_lots, "cash": exp_cash, "nav": exp_nav, "mm": exp_mm, "deficit": exp_def},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("payment_received", [RECEIPT - 1, RECEIPT, RECEIPT + 1, RECEIPT + 6])
def test_ag481_h1b_shift_payment_receipt_across_bar_seal(
    request, feedback: str, payment_received: int
):
    inputs = market(depth=4, payment_received=payment_received)
    expected, expected_views = execute(inputs, feedback)
    plan = prepare_bar1m_close(funding_request(), inputs, feedback_policy=feedback)
    cutoff = RECEIPT + 1
    with Bar1MCloseStreamV1(plan, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        cp = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
    pkt = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = Bar1MCloseStreamV1.restore(plan, pkt, expected_sha256=pkt.fingerprint, caller_schema=SCHEMA)
    with cold:
        c_actor = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(c_actor)
        res = cold.result(finalize=True)
        assert facts(res) == facts(expected)
        assert c_actor.views == expected_views

    exp_fill_recv = max(RECEIPT, payment_received)
    got_fill_recvs = [int(r["received_at"]) for r in fills(expected)]
    assert got_fill_recvs == [exp_fill_recv, exp_fill_recv]
    view_at_cut = [r for r in expected_views if r[0] == cutoff]
    if payment_received > cutoff:
        assert view_at_cut[-1] == [cutoff, 0, 200]
    else:
        assert view_at_cut[-1] == [cutoff, 6, 126]
    _record({
        "round": "AG481", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback": feedback, "payment_received": payment_received},
        "got": {"fill_received_at": got_fill_recvs, "view_at_receipt_p1": view_at_cut, "last_view": expected_views[-1]},
        "exp": {"fill_received_at": [exp_fill_recv, exp_fill_recv]},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag481_h2_reg_funding_correction_later_seal(request, feedback: str):
    inputs = corrected_funding_inputs()
    result, views = execute(inputs, feedback)
    got_payments = _rows(result, "carry.funding_payments")
    exp_payments = [
        {"payment_id": PAYMENT, "entitlement": ENTITLEMENT, "amount": -4, "revision": 1},
        {"payment_id": NEXT_PAYMENT, "entitlement": NEXT_ENTITLEMENT, "amount": -6, "revision": 0},
    ]
    assert got_payments == exp_payments
    _record({
        "round": "AG481", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback": feedback},
        "got": {"payments": got_payments}, "exp": {"payments": exp_payments},
    })


def test_ag481_h3a_missing_funding_cause_guard(request):
    inputs = market()
    active = inputs.active_maintenance
    bad = replace(active.maintenance, causes=active.maintenance.causes[:-1])
    with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER") as exc:
        prepare_bar1m_close(funding_request(), replace(inputs, active_maintenance=replace(active, maintenance=bad)),
                            feedback_policy="SEQUENTIAL_FEEDBACK")
    _record({
        "round": "AG481", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "got_error": f"{type(exc.value).__name__}:{exc.value.code}",
    })


def test_ag481_h3b_same_minute_correction_guard(request):
    with pytest.raises(ContractError, match="BAR1M_FUNDING_CLOCK") as exc:
        prepare_bar1m_close(funding_request(), corrected_funding_inputs(correct_at=PAYMENT_AT + 1),
                            feedback_policy="SEQUENTIAL_FEEDBACK")
    _record({
        "round": "AG481", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "got_error": f"{type(exc.value).__name__}:{exc.value.code}",
    })


def test_ag481_h3c_dropped_native_payment_guard(request):
    plan = prepare_bar1m_close(funding_request(), market(), feedback_policy="SEQUENTIAL_FEEDBACK")
    c = plan.request.financial
    b = c.carry_bundle
    events = tuple(replace(r, causes=tuple(x for x in r.causes if x != PAYMENT)) for r in b.events if r.event_id != PAYMENT)
    lowered = replace(plan.request, financial=replace(c, carry_bundle=replace(b, events=events)))
    with pytest.raises(ValueError, match="MODELED_BAR_FUNDING_SOURCE") as exc:
        with NativeFinancialStreamSessionV2(lowered, feedback_policy="SEQUENTIAL_FEEDBACK") as stream:
            stream.state()
    _record({
        "round": "AG481", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "got_error": f"{type(exc.value).__name__}: {exc.value}",
    })
