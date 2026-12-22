"""AG615 independent audit: Chase FIFO, two price/qty revisions, late response
races against effective cancel, report-mode parity, and response ownership guards!

Source fixture: `test_chase_revision_races.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (20 cases): `s in (1, -1)` x `accepted in (True, False)` x
    `delta in (-3, -2, -1, 0, 1)` with `ack=18, cut=13` verifying prefix
    snapshot, warm/cold/batch replay parity, exact fill tape, `command_id=1002`
    reply revision/clock, and cancel tie-breaking.
  - H1b [new, ENGINE] (4 cases): `accepted in (True, False)` x `ack in (14, 18)`
    (`s=1, delta=-1, cut=10`) comparing `"incremental"` vs `"cumulative"`
    report modes.
  - H2 [regression, ENGINE] (2 cases): `ack=14, delta=0, accepted in (True, False)`
    at `cut=18` confirming cancel wins tie at effective time (`filled=2`).
  - H3 [new, GUARD] (4 cases): `second_response_cannot_claim_first_or_peer`
    for all 4 invalid response fields verifying exact `ValueError` messages.

Seed: 20261615.
Route: NativeFinancialStreamSessionV2 + batch + restart.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_business import OrderBusinessResponsePlan as Plan
from tests.algorithms_q12110.test_q12110_public import reports, run
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_algorithm_feedback_budget import actions, counts, replay
from tests.q12116.test_chase_revision_races import check_snapshot, expected_tape, race
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261615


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
            "round": "AG615",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("accepted", [True, False])
@pytest.mark.parametrize("delta", [-3, -2, -1, 0, 1])
def test_ag615_h1a_two_amends_cancel_boundary(
    request, s: int, accepted: bool, delta: int
):
    ack, cut = 18, 13
    cancel = max(16, ack)
    print_at = cancel + 2 + delta
    raw = race(s, accepted, ack, print_at, "incremental", first_ack=9)
    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
    check_snapshot(prefix, s, accepted, ack, print_at, cut)
    tape = expected_tape(s, accepted, ack, print_at)
    warm, cold, batch = replay(raw, cut)
    expected = 5 if delta < 0 else 2
    revision = 4 if accepted else 3
    for out in (warm, cold, batch):
        check_snapshot(out, s, accepted, ack, print_at, 21)
        assert counts(out, "actual") == counts(out, "known") == (expected, 0, 0, 0, 5 - expected)
    history = reports(cold)
    cmd2_reply = [
        [int(r["report_kind"]), int(r["revision_id"]), int(r["available_at"]), int(r["received_at"])]
        for r in history
        if r["command_id"] == 1002 and r["report_kind"] != 3
    ]
    actual_fills = [list(r) for r in fills(cold)]
    actual_tape = [[int(row["available_at"]), int(row["order_id"])] for row in history if row["report_kind"] == 3]
    got = {
        "tape_times": actual_tape,
        "cmd2_reply": cmd2_reply,
        "actual_filled": list(counts(cold, "actual"))[0],
    }
    exp = {
        "tape_times": [[at, oid] for at, oid, _, _ in tape],
        "cmd2_reply": [[9 if accepted else 2, revision, 13, ack]],
        "actual_filled": expected,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["actual_filled"] += 1
    assert _first_diff(mut, exp) == "root.actual_filled"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"s": s, "accepted": accepted, "delta": delta},
        "clock": {"cancel": cancel, "print_at": print_at, "ack": ack},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.actual_filled"},
    })


@pytest.mark.parametrize("accepted", [True, False])
@pytest.mark.parametrize("ack", [14, 18])
def test_ag615_h1b_report_mode_parity(request, accepted: bool, ack: int):
    print_at = max(16, ack) + 1
    _, cold_inc, _ = replay(race(1, accepted, ack, print_at, "incremental"), 10)
    _, cold_cum, _ = replay(race(1, accepted, ack, print_at, "cumulative"), 10)
    g_inc = {"fills": [list(r) for r in fills(cold_inc)], "actions": [list(x) for x in actions(cold_inc)]}
    g_cum = {"fills": [list(r) for r in fills(cold_cum)], "actions": [list(x) for x in actions(cold_cum)]}
    assert _first_diff(g_inc, g_cum) is None
    mut = deepcopy(g_inc)
    mut["fills"][0][2] += 1
    assert _first_diff(mut, g_cum) == "root.fills[0][2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"accepted": accepted, "ack": ack},
        "clock": {"modes": ["incremental", "cumulative"]},
        "got": g_inc,
        "exp": g_cum,
        "fills": g_inc["fills"],
        "raw_row_count": len(g_inc["fills"]),
        "raw_total_lots": sum(r[2] for r in g_inc["fills"]),
        "branch_evidence": {"mut_check": "root.fills[0][2]"},
    })


@pytest.mark.parametrize("accepted", [True, False])
def test_ag615_h2_regression_cancel_wins_tie(request, accepted: bool):
    ack, cut = 14, 18
    print_at = 18
    warm, cold, batch = replay(race(1, accepted, ack, print_at, "incremental"), cut)
    for out in (warm, cold, batch):
        check_snapshot(out, 1, accepted, ack, print_at, 21)
    actual_fills = [list(r) for r in fills(cold)]
    actual_counts = list(counts(cold, "actual"))
    (reply,) = [r for r in reports(cold) if r["command_id"] == 1003]
    assert actual_counts == [2, 0, 0, 0, 3]
    assert int(reply["available_at"]) == 18
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"accepted": accepted},
        "clock": {"regression": "cancel_wins_tie"},
        "got": {"counts": actual_counts, "cancel_avail": int(reply["available_at"])},
        "exp": {"counts": [2, 0, 0, 0, 3], "cancel_avail": 18},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("revision_id", 3, "command identity/frontier"),
        ("command_id", 1001, "conflicting business response"),
        ("order_id", 20, "must belong to the command owner"),
        ("revision_id", 44, "exceeds the command owner"),
    ],
)
def test_ag615_h3_second_response_ownership_guard(
    request, field: str, value: int, reason: str
):
    raw = race(1, True, 14, 17)
    b = raw.order_bundle
    first, second = b.business_response_plan.responses
    with pytest.raises(ValueError, match=reason) as exc:
        plan = Plan(responses=(first, replace(second, **{field: value})))
        run(replace(raw, order_bundle=replace(b, business_response_plan=plan)))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"field": field, "value": value},
        "clock": {"guard": reason},
        "got": {"error": type(exc.value).__name__, "matched": reason},
        "exp": {"error": "ValueError", "matched": reason},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": reason},
    })
