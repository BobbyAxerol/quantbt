"""AG288 independent audit: BAR1M intraminute funding after TP partial touch,
shifting fixing (`entitlement` clock) BEFORE vs AFTER the TP partial fill
(entitled lots 10 vs 8) while keeping payment schedule FIXED and shifting ONLY
`payment_received` (ordered vs late receipt holding cash until source clock).
Verified across BOTH feedback policies and cold checkpoint/restore.

Hypotheses:
  - H1 [ENGINE] (new, 8 cases): feedback in FEEDBACK_POLICIES,
    fixing_pos in ('before_tp', 'after_tp'), late_receipt in (False, True).
    * ENTRY 10@100 (t=C2), TP partial 2@108 (volume=12, share=2/5 -> 4 lots target,
      2 filled leaving 2 working TP and 8 lots open, cash=216).
    * Mark 74 gives 8 quote equity before funding. Both funding amounts
      (-10 or -8) breach maintenance and lead to a four-lot IOC.
    * Fixing 'before_tp' (C2+1s) vs 'after_tp' (C2+23s): entitled lots strictly
      reflects actual position at fixing!
    * `payment_received` shifted (PAYMENT_AT+2 vs RECEIPT+6): cash & fill views
      held until source clock; cold restore matches identically.
    * Negative single-field mutations ('entitled_lots', 'cash') pinpoint cleanly.
  - H2 [ENGINE] (regression, 8 cases): `test_seeded_bar1m_funding_arrival`
    seeds 0..3 across BOTH feedback policies.
  - H3 [GUARD] (new, 1 case): Dropping PAYMENT from mandate causes raises
    ContractError('BAR1M_RISK_CAUSAL_ORDER').

Seed: 20261288.
Route: BAR1M intraminute funding + active maintenance (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path
from random import Random

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.order_algorithms import ExecutionAlgorithmBundle, FillProfitTarget
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_bar1m_pooled_composition import cold_result
from tests.q12116.test_oma_bar1m_active_maintenance import (
    C2, C3, END, ENTRY, MANDATE_AT, RECEIPT, REDUCTION, SECOND, derivative_bundle,
)
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_delayed_maintenance import ARRIVAL_AT, DETECTION_AT, delayed_inputs
from tests.q12116.test_oma_bar1m_intraminute_funding import (
    Actor, ENTITLEMENT, PAYMENT, PAYMENT_AT, SCHEMA, endpoint, market, request as funding_request,
)
from tests.q12116.test_oma_joint_funding_risk import _clock, _rows
from tests.q12116.test_owned_bar_funding import owned
from tests.q12116.test_seeded_bar1m_funding_arrival import with_fee
from tests.q12116.test_shared_owned_orders import fills as owned_fills, wallets

SEED = 20261288


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _req_tp():
    raw = funding_request()
    f = raw.financial
    b = f.order_bundle
    (camp,) = b.algorithm_bundle.tasks
    tp = FillProfitTarget(
        trigger=LevelSpecV1("distance_ticks", 5),
        limit=LevelSpecV1("distance_ticks", 8),
        quantity=QuantitySpecV1("share", 2, 5),
        rounding=RoundingMode.EXACT,
    )
    camp2 = replace(camp, policy=replace(camp.policy, take_profits=(tp,)))
    return replace(
        raw,
        financial=replace(
            f,
            order_bundle=replace(b, algorithm_bundle=ExecutionAlgorithmBundle(tasks=(camp2,))),
        ),
    )


def _first_diff(got: dict, exp: dict):
    for k in ("entitled_lots", "funding_amount", "fills", "cash", "lots", "fill_received_at"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("fixing_pos", ["before_tp", "after_tp"])
@pytest.mark.parametrize("late_receipt", [False, True])
def test_ag288_h1_tp_partial_fixing_shift_and_payment_receipt_clock(
    request, feedback: str, fixing_pos: str, late_receipt: bool
):
    received = RECEIPT + 6 if late_receipt else PAYMENT_AT + 2
    ent_at = C2 + 10 * SECOND if fixing_pos == "before_tp" else C2 + 23 * SECOND
    inputs = market(depth=4, mark="74", rate="0.01", payment_received=received)
    # Set bar 0 volume=12 so ENTRY (10@100) + TP partial (2@108) both execute in bar 0!
    bars = [r.to_dict() for r in inputs.execution_minutes.rows]
    bars[0]["payload"]["volume"] = "12"
    active = inputs.active_maintenance
    ent = replace(active.funding.entitlement, economic_at=ent_at, available_at=ent_at, received_at=ent_at + 1)
    # Adjust mark='74', rate='0.01': after ENTRY 10@100 + TP 2@108 (cash=216, pos=8),
    # NAV(74) = 2*(216 + 8*(74-100)) = 2*(216 - 208) = 16, MM = 0.01*2*8*74 = 11.84 -> healthy (+4.16).
    # Funding debit at rate=0.01 (ref=100): 10 lots -> -10 (FX=2 -> -20 -> NAV=-4 < 11.84 BREACH!),
    # 8 lots -> -8 (FX=2 -> -16 -> NAV=0 < 11.84 BREACH!)!
    inputs = replace(
        inputs,
        execution_minutes=derivative_bundle("ag288-tp-vol12", (bars,)),
        active_maintenance=replace(active, funding=replace(active.funding, entitlement=ent)),
    )
    req = _req_tp()
    plan = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = Actor()
    out = endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback)

    (e_row,) = _rows(out, "carry.entitlements")
    (p_row,) = _rows(out, "carry.funding_payments")
    (cash_row,) = [r for r in _rows(out, "account.terminal_balances") if r["currency"] == 1]
    fl = fills(out)
    exp_ent_lots = 10 if fixing_pos == "before_tp" else 8
    exp_amt = -exp_ent_lots
    exp_recv = received if late_receipt else RECEIPT
    # Forced IOC 4 @ 82 realizes 4*(82-100) = -72; cash = 200 + 16 + exp_amt - 72
    exp_cash = 200 + 16 + exp_amt - 72
    got = {
        "entitled_lots": int(e_row["lots"]),
        "funding_amount": int(p_row["amount"]),
        "fills": [(int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])) for f in fl],
        "cash": (int(cash_row["available"]), int(cash_row["reserved"])),
        "lots": sum(int(p["lots"]) for p in _rows(out, "account.terminal_positions")),
        "fill_received_at": [int(f["received_at"]) for f in fl],
    }
    exp = {
        "entitled_lots": exp_ent_lots,
        "funding_amount": exp_amt,
        "fills": [(ENTRY, 10, 100), (101, 2, 108), (REDUCTION, 4, 82)],
        "cash": (exp_cash, 0),
        "lots": 4,
        "fill_received_at": [exp_recv, exp_recv, exp_recv],
    }
    assert _first_diff(got, exp) is None, (feedback, fixing_pos, late_receipt, got, exp)
    (cancel,) = [r for r in reports(out) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert (cancel["order_id"], cancel["filled_count"], cancel["terminal_unfilled_count"]) == (101, 2, 2)
    if late_receipt:
        assert [row for row in actor.views if row[0] == RECEIPT + 1] == [[RECEIPT + 1, 0, 200]]
    assert actor.views[-1] == [max(received, RECEIPT + 1), 4, exp_cash]

    # Cold restore at PAYMENT_AT - 1
    with Bar1MCloseStreamV1(plan, horizon=PAYMENT_AT - 1) as warm:
        w_actor = Actor()
        warm.drain(w_actor)
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=w_actor.state())
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = Bar1MCloseStreamV1.restore(plan, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
    with cold:
        r_actor = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(r_actor)
        assert facts(cold.result(finalize=True)) == facts(out)

    mut_pins = None
    if feedback == FEEDBACK_POLICIES[0] and fixing_pos == "before_tp" and not late_receipt:
        m_e = deepcopy(got)
        m_e["entitled_lots"] = 8
        assert _first_diff(m_e, exp) == "entitled_lots"
        m_c = deepcopy(got)
        m_c["cash"] = (m_c["cash"][0] - 1, 0)
        assert _first_diff(m_c, exp) == "cash"
        mut_pins = {"entitled_lots": "entitled_lots", "cash_minus_1": "cash"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG288",
        "kind": "new",
        "tag": "ENGINE",
        "feedback": feedback,
        "fixing_pos": fixing_pos,
        "late_receipt": late_receipt,
        "entitled_lots": got["entitled_lots"],
        "funding_amount": got["funding_amount"],
        "cash": list(got["cash"]),
        "fill_received_at": got["fill_received_at"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_ag288_h2_seeded_delayed_funding_regression(request, feedback: str, seed: int):
    rng = Random(20261212 + seed)
    depth = rng.randint(1, 9)
    fee = rng.randint(1, 4)
    mark = Decimal(800 + rng.randrange(9) if seed % 2 == 0 else 809 + rng.randrange(9)) / 10
    impact = rng.randint(10, 15) * (-1 if seed % 4 < 2 else 1)
    equity = 200 + (mark - 100) * 10
    maintenance = mark / 10
    closed = depth if equity < maintenance and equity + impact < maintenance else 0
    published = C3 + rng.randint(25, 80)
    data = delayed_inputs(market(depth=depth, mark=str(mark), rate=str(-Decimal(impact) / 1000), payment_received=published))
    req = with_fee(fee)
    p = prepare_bar1m_close(req, data, feedback_policy=feedback)
    shared = owned(p)
    out = endpoint().simulate(financial_request=req, market_inputs=data, strategy=Actor(), feedback_policy=feedback)
    split = shared.reconcile(out, expected_plan_identity=shared.identity)
    assert wallets(split)[0, 1] == (200 + impact - 18 * closed - (fee if closed else 0), 0)
    cut = (DETECTION_AT + 1, PAYMENT_AT + 1, ARRIVAL_AT + 1, published - 1)[seed // 4]
    cold = cold_result(p, Actor, cut, END)
    assert split.funding == shared.reconcile(cold, expected_plan_identity=shared.identity).funding
    _record({"test_id": request.node.nodeid, "round": "AG288", "kind": "regression", "tag": "ENGINE", "feedback": feedback, "seed": seed, "closed": closed})


def test_ag288_h3_missing_payment_cause_guard(request):
    inputs = market()
    active = inputs.active_maintenance
    bad = replace(active.maintenance, causes=active.maintenance.causes[:-1])
    with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
        prepare_bar1m_close(funding_request(), replace(inputs, active_maintenance=replace(active, maintenance=bad)), feedback_policy="SEQUENTIAL_FEEDBACK")
    _record({"test_id": request.node.nodeid, "round": "AG288", "kind": "new", "tag": "GUARD", "guard": "missing_payment_cause"})
