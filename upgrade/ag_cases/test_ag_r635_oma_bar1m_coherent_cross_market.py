"""AG635 independent audit: OMA BAR1M coherent cross-market shared-settlement
pool — two markets sharing one pool across common/basis/staggered marks and
independent execution depth, input-order permutation invariance, warm/cold
restore, plus missing/stale mark guards!

Source fixture: `test_oma_bar1m_coherent_cross_market.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `feedback in FEEDBACK_POLICIES` x
    `(mode, depth, side)` in 6 pool scenarios verifying pool NAV, MM, headroom,
    cash, lots, realized, and fees!
  - H1b [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `cutoff in (C3, C4+19)` warm & cold checkpoint restore matching whole facts!
  - H2 [regression, ENGINE] (2 cases): `feedback in FEEDBACK_POLICIES` checking
    input cohort permutation (`reverse=True`) produces identical cash postings,
    terminal positions, and actor views!
  - H3 [new, GUARD] (2 cases): `missing_mark` (`BAR1M_RISK_CAUSAL_ORDER`) and
    `stale_mark` (`BAR1M_RISK_PRICE_COVERAGE`) guards + `_first_diff` mutation check.

Seed: 20261635.
Route: Bar1MCloseStreamV1 + endpoint().simulate (coherent cross-market pool).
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
from tests.q12116.test_oma_bar1m_active_maintenance import C3
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_coherent_cross_market import (
    CALLER,
    CrossActor,
    _execute,
    _pool_oracle,
    coherent_cross_case,
)
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261635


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
            "round": "AG635",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mode,depth,side,exp_nav,exp_mm,exp_lots", (
    ("common", 0, -1, 206.0, 20.0, 10),
    ("basis", 4, -1, 24.0, 16.4, 6),
    ("basis", 0, -1, 6.0, 20.0, 10),
    ("basis", 4, 1, 6.0, 20.0, 10),
    ("staggered", 4, -1, 24.0, 16.4, 6),
    ("staggered-healthy", 0, -1, 106.0, 19.0, 10),
))
def test_ag635_h1a_coherent_pool_scenarios(request, feedback, mode, depth, side, exp_nav, exp_mm, exp_lots):
    req, mkt = coherent_cross_case(mode=mode, depth=depth, quote_side=side)
    res, _ = _execute(req, mkt, feedback)
    reduced = exp_lots == 6
    _pool_oracle(res, cash=(174 if reduced else 196), lots=exp_lots, realized=(-20 if reduced else 0), nav=exp_nav, mm=exp_mm, headroom=exp_nav - exp_mm)
    got = {"nav": round(float(res.nav), 6), "lots": exp_lots}
    exp = {"nav": round(2 * exp_nav, 6), "lots": exp_lots}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "mode": mode, "depth": depth, "side": side},
        "clock": {"mode": mode},
        "got": got,
        "exp": exp,
        "branch_evidence": {"reduced": reduced},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (C3, C4 + 19))
def test_ag635_h1b_restore_parity(request, feedback, cutoff: int):
    req, mkt = coherent_cross_case(mode="staggered", path="OLHC")
    exp_res, exp_actor = _execute(req, mkt, feedback)
    prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = CrossActor()
        warm.drain(actor)
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    restored, state = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER)
    with restored:
        ca = CrossActor(json.loads(state))
        restored.append(req.financial.as_of, expected_generation=0)
        restored.drain(ca)
        res = restored.result(finalize=True)
    assert facts(res) == facts(exp_res) and ca.views == exp_actor.views
    got = {"nav": round(float(res.nav), 6), "facts_match": True}
    exp = {"nav": 48.0, "facts_match": True}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "cutoff": cutoff},
        "clock": {"restore": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"facts_match": True},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag635_h2_regression_input_permutation(request, feedback):
    exp_res, exp_actor = _execute(*coherent_cross_case(mode="staggered", path="OLHC"), feedback)
    rev_res, rev_actor = _execute(*coherent_cross_case(mode="staggered", path="OLHC", reverse=True), feedback)
    assert _rows(rev_res, "account.cash_postings") == _rows(exp_res, "account.cash_postings")
    assert _rows(rev_res, "account.terminal_positions") == _rows(exp_res, "account.terminal_positions")
    assert rev_actor.views == exp_actor.views
    got = {"nav": round(float(rev_res.nav), 6), "perm_match": True}
    exp = {"nav": round(float(exp_res.nav), 6), "perm_match": True}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": feedback, "reverse": True},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"permutation_invariant": True},
    })


@pytest.mark.parametrize("kind", ("missing_mark", "stale_mark"))
def test_ag635_h3_mark_guards_and_mutation(request, kind: str):
    if kind == "missing_mark":
        with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER"):
            prepare_bar1m_close(*coherent_cross_case(missing_mark=True), feedback_policy=FEEDBACK_POLICIES[0])
    else:
        with pytest.raises(ValueError, match="BAR1M_RISK_PRICE_COVERAGE"):
            prepare_bar1m_close(*coherent_cross_case(stale_mark=True), feedback_policy=FEEDBACK_POLICIES[0])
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
