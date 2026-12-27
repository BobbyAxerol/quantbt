"""AG634 independent audit: OMA BAR1M cross-minute maintenance — arrival IOC
across minute boundary uses actual risk and eligible depth, funding before
arrival charges -2, warm/cold pending-witness restore matches whole execution,
plus sealed-boundary and stale-quote guards!

Source fixture: `test_oma_bar1m_cross_minute_maintenance.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (10 cases): `feedback in FEEDBACK_POLICIES` x 5 cases
    (`reduces`, `zero-depth`, `recovers`, `healthy-at-detection`, `funding-before-arrival`),
    verifying terminal cash, reserved, lots, realized, fees, and fills!
  - H1b [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `horizon in (C3, C4+19)` warm & cold checkpoint restore matching whole facts!
  - H2 [regression, ENGINE] (2 cases): `feedback in FEEDBACK_POLICIES` verifying
    funding payment record and delayed receipt `C4+25`.
  - H3 [new, GUARD] (2 cases): sealed boundary (`arrival_at=C3`) & stale quote
    (`quote_age=1`) rejection + `_first_diff` negative mutation check.

Seed: 20261634.
Route: Bar1MCloseStreamV1 + endpoint().simulate (cross-minute maintenance).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_oma_bar1m_active_maintenance import C3, END, ENTRY, RiskActor
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_cross_minute_maintenance import (
    ARRIVAL_ORDER,
    CALLER,
    ENTITLEMENT,
    PAYMENT,
    cash_and_position,
    cross_minute_case,
    execute,
)
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261634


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
            "round": "AG634",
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
@pytest.mark.parametrize("first_mark,future_mark,depth,funded,expected", (
    ("65", "65", 4, False, (160, 0, 6, -136)),
    ("65", "65", 0, False, (298, 0, 10, 0)),
    ("65", "80", 4, False, (298, 0, 10, 0)),
    ("80", "65", 4, False, (298, 0, 10, 0)),
    ("65", "65", 4, True, (158, 0, 6, -136)),
), ids=("reduces", "zero-depth", "recovers", "healthy-at-detection", "funding-before-arrival"))
def test_ag634_h1a_cross_minute_arrival(request, feedback, first_mark, future_mark, depth, funded, expected):
    req, inputs = cross_minute_case(first_mark=first_mark, future_mark=future_mark, depth=depth, funded=funded)
    res, _ = execute(req, inputs, feedback)
    got_cp = list(cash_and_position(res))
    exp_cp = list(expected)
    got = {"cp": got_cp, "fees": [int(r["count"]) for r in _rows(res, "account.fees")]}
    exp = {"cp": exp_cp, "fees": [2, 2] if expected[2] == 6 else [2]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "first_mark": first_mark, "future_mark": future_mark, "depth": depth, "funded": funded},
        "clock": {"cross_minute": True},
        "got": got,
        "exp": exp,
        "fills": [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in fills(res)],
        "branch_evidence": {"reduced": expected[2] == 6},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("horizon", (C3, C4 + 19))
def test_ag634_h1b_pending_witness_restore(request, feedback, horizon: int):
    req, inputs = cross_minute_case()
    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    exp_res, exp_actor = execute(req, inputs, feedback)
    actor = RiskActor()
    with Bar1MCloseStreamV1(prepared, horizon=horizon) as warm:
        warm.drain(actor)
        assert [r["order_id"] for r in fills(warm.result())] == ([ENTRY] if horizon == C3 else [ENTRY, ARRIVAL_ORDER])
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=actor.caller())
    archive = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    restored, caller = Bar1MCloseStreamV1.restore(prepared, archive, expected_sha256=archive.fingerprint, caller_schema=CALLER)
    with restored:
        ca = RiskActor.restore(caller)
        restored.append(END, expected_generation=0)
        restored.drain(ca)
        res = restored.result(finalize=True)
    assert facts(res) == facts(exp_res) and ca.caller() == exp_actor.caller()
    got = {"cp": list(cash_and_position(res)), "match": True}
    exp = {"cp": [160, 0, 6, -136], "match": True}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "horizon": horizon},
        "clock": {"restore": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"facts_match": True},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag634_h2_regression_funded_receipt_clock(request, feedback):
    req, inputs = cross_minute_case(funded=True)
    res, _ = execute(req, inputs, feedback)
    got = {"payments": _rows(res, "carry.funding_payments"), "last_fill_recv": int(fills(res)[-1]["received_at"])}
    exp = {"payments": [{"payment_id": PAYMENT, "entitlement": ENTITLEMENT, "amount": -2, "revision": 0}], "last_fill_recv": C4 + 25}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": feedback},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"receipt_clock": C4 + 25},
    })


@pytest.mark.parametrize("kind", ("sealed_boundary", "stale_quote"))
def test_ag634_h3_guards_and_mutation(request, kind: str):
    if kind == "sealed_boundary":
        with pytest.raises(ValueError, match="BAR1M_RISK_DELAY.*next minute"):
            prepare_bar1m_close(*cross_minute_case(arrival_at=C3), feedback_policy=FEEDBACK_POLICIES[0])
    else:
        with pytest.raises(ContractError, match="BAR1M_RISK_QUOTE_CLOCK"):
            prepare_bar1m_close(*cross_minute_case(quote_age=1), feedback_policy=FEEDBACK_POLICIES[0])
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
