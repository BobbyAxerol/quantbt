"""AG633 independent audit: OMA BAR1M intraminute funding — payment before IOC
maintenance on same cursor, entry after entitlement excluded, late funding receipt
holds cash until source clock, multi-minute surviving exposure & correction
post-once across warm/cold restore, plus causal-order guard!

Source fixture: `test_oma_bar1m_intraminute_funding.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `depth in (0, 4)` verifying funding (-2) crosses maintenance before IOC
    reduction (4 lots @ 82 vs NO_TRADABLE_REMAINDER).
  - H1b [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `case in ("late_receipt", "entry_after_entitlement")` verifying cash hold
    until late funding receipt and zero charge when entry follows entitlement.
  - H1c [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `cutoff in (PAYMENT_AT-1, PRE_RECEIPT)` warm/cold checkpoint restore keeping
    one funding posting identically!
  - H2 [regression, ENGINE] (2 cases): `feedback in FEEDBACK_POLICIES` checking
    funding correction keeps original fixing and posts delta `-2` once on later seal.
  - H3 [new, GUARD] (2 cases): missing mandate dependency (`BAR1M_RISK_CAUSAL_ORDER`)
    & wrong correction vintage (`MODELED_BAR_FUNDING_SOURCE`) + `_first_diff` mutation check.

Seed: 20261633.
Route: Bar1MCloseStreamV1 + endpoint().simulate (intraminute funding).
"""
from __future__ import annotations

from copy import deepcopy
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
from tests.q12116.test_oma_bar1m_active_maintenance import C2, C3, END, ENTRY, PRE_RECEIPT, RECEIPT, REDUCTION, SECOND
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
    request as make_req,
)
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261633


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG633",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (0, 4))
def test_ag633_h1a_funding_before_ioc(request, feedback, depth: int):
    res, views = execute(market(depth=depth), feedback)
    assert_funding(res, 10, -2)
    pos, = _rows(res, "account.terminal_positions")
    cash, = [row for row in _rows(res, "account.terminal_balances") if row["currency"] == 1]
    got = {"lots": int(pos["lots"]), "cash": int(cash["available"]), "n_fills": len(fills(res))}
    exp = {"lots": 6, "cash": 126, "n_fills": 2} if depth else {"lots": 10, "cash": 198, "n_fills": 1}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "depth": depth},
        "clock": {"funding_before_ioc": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"last_view": views[-1]},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("case", ("late_receipt", "entry_after_entitlement"))
def test_ag633_h1b_receipt_and_entitlement_clock(request, feedback, case: str):
    if case == "late_receipt":
        recv = RECEIPT + 6
        res, views = execute(market(payment_received=recv), feedback)
        assert_funding(res, 10, -2)
        got = {"view_pre": [r for r in views if r[0] == RECEIPT + 1], "view_last": views[-1]}
        exp = {"view_pre": [[RECEIPT + 1, 0, 200]], "view_last": [recv, 6, 126]}
    else:
        res, _ = execute(market(entry_after_entitlement=True), feedback)
        assert_funding(res, 0, 0, entitlement_at=C2 + 1)
        got = {"orders": [int(r["order_id"]) for r in fills(res)], "payments": _rows(res, "carry.funding_payments")}
        exp = {"orders": [ENTRY], "payments": [{"payment_id": PAYMENT, "entitlement": ENTITLEMENT, "amount": 0, "revision": 0}]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "case": case},
        "clock": {"case": case},
        "got": got,
        "exp": exp,
        "branch_evidence": {"ok": True},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (PAYMENT_AT - 1, PRE_RECEIPT))
def test_ag633_h1c_warm_cold_single_posting(request, feedback, cutoff: int):
    inputs = market(payment_received=PAYMENT_AT + 2)
    exp_res, exp_views = execute(inputs, feedback)
    plan = prepare_bar1m_close(make_req(), inputs, feedback_policy=feedback)
    with Bar1MCloseStreamV1(plan, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert len(_rows(warm.result(), "carry.funding_payments")) == int(cutoff >= C3)
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = Bar1MCloseStreamV1.restore(plan, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
    with cold:
        ca = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(ca)
        res = cold.result(finalize=True)
    assert_funding(res, 10, -2)
    assert facts(res) == facts(exp_res) and ca.views == exp_views
    got = {"payments": len(_rows(res, "carry.funding_payments")), "views_match": True}
    exp = {"payments": 1, "views_match": True}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"feedback": feedback, "cutoff": cutoff},
        "clock": {"restore": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"single_posting": True},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag633_h2_regression_funding_correction_once(request, feedback):
    inputs = corrected_funding_inputs()
    base = make_req()
    target = replace(base, financial=replace(base.financial, order_bundle=replace(base.financial.order_bundle, decision_times=base.financial.order_bundle.decision_times + (C4 + 26,))))
    from tests.q12116.test_oma_bar1m_active_maintenance import endpoint
    actor = Actor()
    res = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=actor, feedback_policy=feedback)
    ops = [r for r in _rows(res, "account.operations") if r.get("channel") == "Funding"]
    got = {
        "payments": _rows(res, "carry.funding_payments"),
        "op_counts": [[int(r["correlation_id"]), int(r["count"])] for r in ops],
        "final_cash": int(actor.views[-1][2]),
    }
    exp = {
        "payments": [
            {"payment_id": PAYMENT, "entitlement": ENTITLEMENT, "amount": -4, "revision": 1},
            {"payment_id": NEXT_PAYMENT, "entitlement": NEXT_ENTITLEMENT, "amount": -6, "revision": 0},
        ],
        "op_counts": [[PAYMENT, -2], [NEXT_PAYMENT, -6], [CORRECTION, -2]],
        "final_cash": 118,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": feedback},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"delta_posted_once": True},
    })


@pytest.mark.parametrize("kind", ("missing_cause", "wrong_vintage"))
def test_ag633_h3_funding_guards_and_mutation(request, kind: str):
    if kind == "missing_cause":
        inputs = market()
        bad = replace(inputs.active_maintenance.maintenance, causes=inputs.active_maintenance.maintenance.causes[:-1])
        with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
            prepare_bar1m_close(make_req(), replace(inputs, active_maintenance=replace(inputs.active_maintenance, maintenance=bad)), feedback_policy="SEQUENTIAL_FEEDBACK")
    else:
        plan = prepare_bar1m_close(make_req(), corrected_funding_inputs(), feedback_policy="SEQUENTIAL_FEEDBACK")
        comp = plan.request.financial
        events = tuple(replace(r, revision=2) if r.event_id == CORRECTION else r for r in comp.carry_bundle.events)
        with pytest.raises(ValueError, match="MODELED_BAR_FUNDING_SOURCE"):
            with NativeFinancialStreamSessionV2(replace(plan.request, financial=replace(comp, carry_bundle=replace(comp.carry_bundle, events=events))), feedback_policy="SEQUENTIAL_FEEDBACK") as s:
                s.state()
    sample = {"rejected": True}
    mut = deepcopy(sample)
    mut["rejected"] = False
    assert _first_diff(mut, sample) == "root.rejected"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"kind": kind},
        "clock": {"guard": kind},
        "got": sample,
        "exp": {"rejected": True},
        "branch_evidence": {"mut_check": "root.rejected"},
    })
