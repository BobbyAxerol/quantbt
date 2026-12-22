"""AG612 independent audit: Algorithm feedback budget, TWAP release only on
confirmation, late ACK handling across deadline, and working-balance invariants!

Source fixture: `test_algorithm_feedback_budget.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): `ack in (7, 9, 12, 14)` x
    `outcome in ("place_accepted", "cancel_accepted")` x
    `locus in ("client", "native")` on `slicing` via warm/cold/batch `replay`.
    Independent oracle verifies child place times, total filled+working+pending
    +unreleased+terminal_unfilled == 5, fills, and cash balances.
  - H1b [new, ENGINE] (8 cases): `ack in (9, 12)` x `accept in (True, False)` x
    `locus in ("client", "native")` on `chasing` via `replay`. Independent
    oracle verifies actions, terminal cancel report clock/revision, fills, cash.
  - H2 [regression, ENGINE] (2 cases): `slicing(ack, locus="client")` for
    `ack in (9, 16)` checking `KNOWN_CANCEL_REJECTED` vs `DEADLINE_INCOMPLETE`
    and reserved hold 101.
  - H3 [new, GUARD] (2 cases): `twap_before_cancel_rejection_receipt` for
    `ack in (9, 14)` with `finalize=False` at `cut=8` checking divergence of
    `known=(2, 0, 1, 2, 0)` vs `actual=(2, 1, 0, 2, 0)`.

Seed: 20261612.
Route: NativeFinancialStreamSessionV2 + batch + restart.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_algorithm_depth_age import cash
from tests.q12116.test_algorithm_feedback_budget import (
    actions,
    chasing,
    counts,
    ledger,
    replay,
    slicing,
)
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261612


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
            "round": "AG612",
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


@pytest.mark.parametrize("ack", [7, 9, 12, 14])
@pytest.mark.parametrize("outcome", ["place_accepted", "cancel_accepted"])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_ag612_h1a_twap_release_on_confirmation(
    request, ack: int, outcome: str, locus: str
):
    release = 6 if outcome == "place_accepted" else ack if locus == "client" else 7
    exp_places = [2] + ([release] if release < 15 else []) + [t for t in (10, 14) if t > release]
    warm, cold, batch = replay(slicing(ack, outcome, locus), 8)
    for out in (warm, cold, batch):
        ledger(out, [(100, 100, 1)], 0)
    actual_places = [t for kind, t in actions(cold) if kind == 0]
    actual_fills = [list(r) for r in fills(cold)]
    actual_known = list(counts(cold, "known"))
    actual_actual = list(counts(cold, "actual"))
    got = {"places": actual_places, "known": actual_known, "actual": actual_actual}
    exp = {"places": exp_places, "known": [1, 0, 0, 0, 4], "actual": [1, 0, 0, 0, 4]}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["places"][0] += 1
    assert _first_diff(mut, exp) == "root.places[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"ack": ack, "outcome": outcome, "locus": locus},
        "clock": {"release": release, "deadline": 15},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.places[0]"},
    })


@pytest.mark.parametrize("ack", [9, 12])
@pytest.mark.parametrize("accept", [True, False])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_ag612_h1b_chase_ack_deadline_budget(
    request, ack: int, accept: bool, locus: str
):
    seen = ack if locus == "client" else 7
    cancel = max(12, seen)
    retry = not accept and seen < 12
    exp_actions = [[0, 2], [2, 6]]
    if retry:
        exp_actions.append([2, max(10, seen)])
    exp_actions.append([1, cancel])
    exp_term = [[cancel + (2 if locus == "client" else 0), 3 if accept else 4 if retry else 1]]
    warm, cold, batch = replay(chasing(ack, accept, locus), 8)
    for out in (warm, cold, batch):
        ledger(out, [(100, 100 if accept else 99, 1)], 0)
    actual_actions = [list(x) for x in actions(cold)]
    actual_term = [
        [int(r["economic_at"]), int(r["revision_id"])]
        for r in reports(cold)
        if r["report_kind"] == 7
    ]
    actual_fills = [list(r) for r in fills(cold)]
    got = {"actions": actual_actions, "term": actual_term, "counts": list(counts(cold, "actual"))}
    exp = {"actions": exp_actions, "term": exp_term, "counts": [1, 0, 0, 0, 4]}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["term"][0][0] += 1
    assert _first_diff(mut, exp) == "root.term[0][0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"ack": ack, "accept": accept, "locus": locus},
        "clock": {"cancel": cancel, "seen": seen},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.term[0][0]"},
    })


@pytest.mark.parametrize("ack", [9, 16])
def test_ag612_h2_regression_twap_cancel_rejected(request, ack: int):
    warm, cold, batch = replay(slicing(ack, locus="client", mode="incremental"), 8)
    for out in (warm, cold, batch):
        ledger(out, [(100, 100, 1)] * 2, 101)
    actual_fills = [list(r) for r in fills(cold)]
    reasons = list(cold.native.order_execution.algorithms.reasons)
    exp_reason = "DEADLINE_INCOMPLETE" if ack > 15 else "KNOWN_CANCEL_REJECTED"
    actual_cash = [list(x) for x in cash(cold)]
    assert reasons == [exp_reason]
    assert list(counts(cold, "actual")) == [2, 1, 0, 0, 2]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"ack": ack},
        "clock": {"regression": "twap_cancel_rejected"},
        "got": {"reasons": reasons, "cash": actual_cash},
        "exp": {"reasons": [exp_reason], "cash": [[20000 - 202 - 101, 101], [2, 0]]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("ack", [9, 14])
def test_ag612_h3_before_cancel_rejection_receipt_guard(request, ack: int):
    with NativeFinancialStreamSessionV2(_audited(slicing(ack), 8)) as session:
        _advance(session)
        out = session.result(finalize=False)
    ledger(out, [(100, 100, 1)] * 2, 101)
    actual_fills = [list(r) for r in fills(out)]
    got = {"known": list(counts(out, "known")), "actual": list(counts(out, "actual"))}
    exp = {"known": [2, 0, 1, 2, 0], "actual": [2, 1, 0, 2, 0]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"ack": ack},
        "clock": {"guard": "pre_receipt_known_vs_actual", "cut": 8},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": "pre_receipt_divergence"},
    })
