"""AG639 independent audit: Reconnect receipt depth — two reconnects before
first receipt, old receipt colliding with decision cannot refresh or publish
reset early, symbol-local receipt frontiers, warm/cold resume around both
receipts, and fee-inclusive last-lot arbitration!

Source fixture: `test_reconnect_receipt_depth.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): `kind in ("snapshot", "reset", "delta", "gap")`
    x `locus in ("client", "native")` x `receipt in (6, 10)` verifying reset
    epoch 3 governs decision at t=10 (`refs=[(10, 100, 5, 5)]`, `fills=[(100, 100, 1)]`,
    `nav=20099`).
  - H1b [new, ENGINE] (4 cases): `kind in ("gap", "reset")` x `cut in (6, 10)`
    verifying warm/cold resume around both receipts and delayed fill report.
  - H1c [new, ENGINE] (4 cases): `delay in (0, 1)` x `first in (0, 1)` checking
    only recovered symbol spends last fee-inclusive lot (`balances=101`).
  - H2 [regression, ENGINE] (2 cases): `age=4, reset_at=6` and `age=5, reset_at=11`
    confirming old receipt cannot refresh or publish reset early.
  - H3 [new, GUARD] (2 cases): New gap stays invalid until next explicit reset
    (`kind in ("gap", "trade")`) + `_first_diff` negative mutation check.

Seed: 20261639.
Route: algo_tape + replay + two_books (reconnect receipt depth).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, request as depth_request, run
from tests.q12116.test_algorithm_depth_age import references
from tests.q12116.test_reconnect_receipt_depth import (
    Watch,
    algo_tape,
    buy,
    pair,
    recovery,
    two_books,
)
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261639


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
            "round": "AG639",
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


@pytest.mark.parametrize("kind", ("snapshot", "reset", "delta", "gap"))
@pytest.mark.parametrize("locus", ("client", "native"))
@pytest.mark.parametrize("receipt", (6, 10))
def test_ag639_h1a_reconnect_reset_governs_decision(request, kind: str, locus: str, receipt: int):
    out = run(algo_tape(kind, side=1, locus=locus, receipt=receipt))
    got = {"refs": [list(x) for x in references(out)], "fills": [list(x) for x in fills(out)], "nav": int(out.nav)}
    exp = {"refs": [[10, 100, 5, 5]], "fills": [[100, 100, 1]], "nav": 20099}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"kind": kind, "locus": locus, "receipt": receipt},
        "clock": {"decision_at": 10},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"reset_epoch": 3},
    })


@pytest.mark.parametrize("kind", ("gap", "reset"))
@pytest.mark.parametrize("cut", (6, 10))
def test_ag639_h1b_resume_around_receipts(request, kind: str, cut: int):
    out = replay(algo_tape(kind), cut)
    got = {"refs": [list(x) for x in references(out)], "fills": [list(x) for x in fills(out)], "fees": [int(x) for x in out.native.order_execution.report_fee_counts], "nav": int(out.nav)}
    exp = {"refs": [[10, 100, 5, 5]], "fills": [[100, 100, 1]], "fees": [1], "nav": 20099}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"kind": kind, "cut": cut},
        "clock": {"restore_cut": cut},
        "got": got,
        "exp": exp,
        "branch_evidence": {"resume_ok": True},
    })


@pytest.mark.parametrize("delay", (0, 1))
@pytest.mark.parametrize("first", (0, 1))
def test_ag639_h1c_symbol_local_last_lot_arbitration(request, delay: int, first: int):
    live = 0
    cmds = [buy(10, 10, first), buy(11, 10 + delay, 1 - first)]
    raw = two_books(pair("gap", live), cmds, balances=101, feedback_latency=2)
    out = replay(raw, 6)
    spent = first == live or delay == 1
    got = {"fills": [list(x) for x in fills(out)], "nav": int(out.nav)}
    exp = {"fills": [[10 + int(first != live), 100, 1]] if spent else [], "nav": 101 - int(spent)}
    assert _first_diff(got, exp) is None
    reasons = [r["reason"] for r in reports(out)]
    assert reasons.count("NO_ELIGIBLE_IMMEDIATE_LIQUIDITY") == int(first != live)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"delay": delay, "first": first},
        "clock": {"symbol_local": True},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"spent": spent},
    })


@pytest.mark.parametrize("age,reset_at", ((4, 6), (5, 11)))
def test_ag639_h2_regression_old_receipt_cannot_refresh(request, age: int, reset_at: int):
    out = run(algo_tape("gap", age=age, reset_at=reset_at))
    got = {"refs": [list(x) for x in references(out)], "fills": [list(x) for x in fills(out)], "nav": int(out.nav)}
    exp = {"refs": [], "fills": [], "nav": 20100}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"age": age, "reset_at": reset_at},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"stale_blocked": True},
    })


@pytest.mark.parametrize("kind", ("gap", "trade"))
def test_ag639_h3_new_gap_invalid_until_reset_guard(request, kind: str):
    events = (
        *recovery(kind),
        book_event(4, 7, kind="gap", previous=3, epoch=3),
        book_event(5, 8, previous=4, epoch=3, levels=((-1, 100, 7),)),
        book_event(6, 11, reset=True, epoch=4, levels=((-1, 99, 1),)),
    )
    watch = Watch()
    run(depth_request(events, [], decisions=(6, 8, 9, 10, 12)), watch)
    sample = {"valid_seq": [watch.snapshots[at][0][-1] for at in (6, 8, 9, 10, 12)]}
    assert sample == {"valid_seq": [True, False, False, False, True]}
    mut = deepcopy(sample)
    mut["valid_seq"][2] = True
    assert _first_diff(mut, sample) == "root.valid_seq[2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"kind": kind},
        "clock": {"guard": "gap_until_reset"},
        "got": sample,
        "exp": {"valid_seq": [True, False, False, False, True]},
        "branch_evidence": {"mut_check": "root.valid_seq[2]"},
    })
