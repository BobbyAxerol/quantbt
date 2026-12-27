"""AG347 independent audit: Protection after parent change — after partial
parent fill (`10` of `12`) and partial TP (`4`), varies uniform
`feedback_latency_ns in (0, 2, 6)` (which shifts ALL report receipts together:
`received_at = economic_at + feedback`, so parent late fill at `21+feedback`
always arrives BEFORE parent cancel ACK at `24+feedback` — it does NOT swap
cancel ACK before late fill). Tests the three causal feedback regimes relative
to venue STP (`t=22`) and venue cancel (`t=24`), across `oco in ("trigger",
"fill")`, `late in (1, 2)`, and cold restore `cut in (21, 26)`. Verifies exact
reduce-only child qty (`10 + late`), stop fills, `nav`, `reports(cold) ==
reports(direct)`, exact report receipt ordering, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): oco in ("trigger", "fill"), late in (1, 2),
    feedback in (0, 2, 6), cut in (21, 26).
  - H2 [regression, ENGINE] (4 cases): `test_partial_profit_and_parent_fill_in_stop_cancel_window`
    subset (oco in ("trigger", "fill"), locus="client", late=1, partial=4, feedback in (0, 2)).
  - H3 [new, GUARD] (2 cases): `test_actual_fill_recorded_profile_rejects_revision_before_any_posting`
    (mode in ("incremental", "cumulative"), order=101, lots=2).

Seed: 20261347.
Route: native Q121 ActualFillBracket + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, commands, fills, reports, run
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_protection_after_parent_change import bracket
from tests.q12116.test_recorded_algorithm_contract import bundle, report

SEED = 20261347


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("late", [1, 2])
@pytest.mark.parametrize("feedback", [0, 2, 6])
@pytest.mark.parametrize("cut", [21, 26])
def test_ag347_h1_swap_cancel_ack_and_late_fill_receipt(
    request, oco: str, late: int, feedback: int, cut: int
):
    raw = charged(bracket(oco, "client", feedback, late, 4, split=False), 1)
    f = FinancialAuditedReplayRequestV2.from_financial(
        replace(raw, carry_bundle=CarryBundle(())),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=256, maximum_cash_postings=1024,
            maximum_position_postings=64, maximum_state_cells=256, maximum_auxiliary_rows=4096,
        ),
    )

    def req(at: int):
        b = f.order_bundle
        return FinancialExecutionRequestV1(
            financial=replace(
                f, as_of=at,
                order_bundle=replace(
                    b, opportunities=tuple(op for op in b.opportunities if op.available_at <= at)
                ),
            )
        )

    assert f.order_bundle.profile.feedback_latency_ns == feedback
    assert f.order_bundle.profile.cancel_latency_ns == 4
    assert f.order_bundle.algorithm_bundle.tasks[0].policy.oco == oco
    assert next(o for o in f.order_bundle.opportunities if o.economic_at == 21).lots == late
    assert next(o for o in f.order_bundle.opportunities if o.economic_at == 12).lots == 4

    direct = run(f)
    cold = restart(req(cut), req(f.as_of))
    reps = reports(cold)
    assert reps == reports(direct)
    rows = fills(cold)
    entry_lots = sum(r["fill_delta_lots"] for r in rows if r["side"] == 1)
    tp_lots = sum(r["fill_delta_lots"] for r in rows if r["fill_price_ticks"] == 110)
    stop_lots = sum(r["fill_delta_lots"] for r in rows if r["fill_price_ticks"] == 90)
    assert all(r["received_at"] == r["economic_at"] + feedback for r in rows)
    assert all(r["reduce_only"] for r in commands(cold) if r["command_kind"] == 0 and r["side"] == -1)

    late_fill_rep, = [r for r in reps if r["order_id"] == 100 and r["economic_at"] == 21 and r["report_kind"] == 3]
    parent_t24_rep, = [r for r in reps if r["order_id"] == 100 and r["economic_at"] == 24 and r["report_kind"] == 7]
    assert late_fill_rep["received_at"] == 21 + feedback
    assert late_fill_rep["working_count"] == 2 - late
    assert parent_t24_rep["received_at"] == 24 + feedback
    assert parent_t24_rep["working_count"] == 0
    assert parent_t24_rep["terminal_unfilled_count"] == 2 - late
    assert late_fill_rep["received_at"] < parent_t24_rep["received_at"]
    ord103_stp_22 = any(r["order_id"] == 103 and r["reason"] == "STP_CANCEL_TAKER" and r["economic_at"] == 22 for r in reps)
    ord103_fill_22 = any(r["order_id"] == 103 and r["report_kind"] == 3 and r["economic_at"] == 22 for r in reps)
    ord103_fill_32 = any(r["order_id"] == 103 and r["report_kind"] == 3 and r["economic_at"] == 32 for r in reps)
    assert ord103_stp_22 == (late == 1 and feedback == 0)
    assert ord103_fill_22 == (late == 2 and feedback == 0)
    assert ord103_fill_32 == (feedback >= 2)
    if feedback == 6:
        assert late_fill_rep["received_at"] == 27 > parent_t24_rep["economic_at"] == 24

    exp_entry = 10 + late
    if late == 2:
        exp_nfills = 6
    else:
        exp_nfills = 4 + int(oco == "fill") + int(feedback >= 2)
    exp_nav = 20000 + 10 * (8 - exp_entry) - exp_nfills
    got = {
        "entry_lots": int(entry_lots),
        "tp_lots": int(tp_lots),
        "stop_lots": int(stop_lots),
        "fill_count": len(rows),
        "nav": int(cold.nav),
        "base_held": int(sum(balances(cold)[0, 1][:2])),
        "parent_late_fill": [
            int(late_fill_rep["order_id"]), int(late_fill_rep["report_kind"]), late_fill_rep["reason"],
            int(late_fill_rep["economic_at"]), int(late_fill_rep["received_at"]), int(late_fill_rep["working_count"]),
        ],
        "parent_t24_report": [
            int(parent_t24_rep["order_id"]), int(parent_t24_rep["report_kind"]), parent_t24_rep["reason"],
            int(parent_t24_rep["economic_at"]), int(parent_t24_rep["received_at"]), int(parent_t24_rep["terminal_unfilled_count"]),
        ],
        "late_fill_before_t24_rx": bool(late_fill_rep["received_at"] < parent_t24_rep["received_at"]),
        "ord103_stp_22": bool(ord103_stp_22),
        "ord103_fill_22": bool(ord103_fill_22),
        "ord103_fill_32": bool(ord103_fill_32),
    }
    exp = {
        "entry_lots": exp_entry,
        "tp_lots": 4,
        "stop_lots": exp_entry - 4,
        "fill_count": exp_nfills,
        "nav": exp_nav,
        "base_held": 0,
        "parent_late_fill": [100, 3, None, 21, 21 + feedback, 2 - late],
        "parent_t24_report": [100, 7, None, 24, 24 + feedback, 2 - late],
        "late_fill_before_t24_rx": True,
        "ord103_stp_22": bool(late == 1 and feedback == 0),
        "ord103_fill_22": bool(late == 2 and feedback == 0),
        "ord103_fill_32": bool(feedback >= 2),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG347",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"oco": oco, "late": late, "feedback": feedback, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("oco", ["trigger", "fill"])
@pytest.mark.parametrize("feedback", [0, 2])
def test_ag347_h2_reg_partial_profit_in_stop_cancel_window(request, oco: str, feedback: int):
    out = run(charged(bracket(oco, "client", feedback, 1, 4, split=False), 1))
    rows = fills(out)
    assert sum(r["fill_delta_lots"] for r in rows if r["side"] == 1) == 11
    assert out.nav == 20000 + 10 * (8 - 11) - len(rows)
    _record(
        {
            "round": "AG347",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"oco": oco, "feedback": feedback},
        }
    )


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag347_h3_recorded_profile_rejects_revision(request, mode: str):
    original = report(order_id=101)
    if mode == "cumulative":
        original = replace(original, mode=mode, fill_id=None, price_ticks=None, cumulative_sequence=1)
    op = original.operation
    new = replace(op, revision=1, available_at=30, payload=(0, 0, 2))
    corr = FinancialOperation(
        31, op.source_event_id, "correction", (op.operation_id,),
        op.economic_at, 30, revision=1, replacement=new,
    )
    revised = replace(
        original, report_id=18, report_revision=1, previous_report_id=17,
        quantity_lots=2, event_id=32, source_id=32, available_at=30, received_at=35, operation=corr,
    )
    with pytest.raises(ValueError, match="does not support report corrections"):
        bundle(profile=replace(bundle().profile, report_mode=mode), recorded_reports=(original, revised))
    _record(
        {
            "round": "AG347",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"mode": mode},
            "expected": "ValueError",
        }
    )
