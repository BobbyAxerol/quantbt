"""AG364 independent audit: BAR1M coherent cross-market — two linear markets
sharing one settlement cohort. Holds hedge mark source timestamp FIXED at
`offset=24` (`144 * SECOND`) and shifts ONLY the hedge mark's native lifetime
policy (`marks[1].maximum_age_ns`) across the exact tightest runtime boundary
(`120 * SECOND` vs `121 * SECOND`, since seed `marks[1]` starts at
`economic_at=0` and must stay valid to `C2 = 120s`!).
Note: `QualifiedMiniBundle` enforces contiguous minute-spaced point layers
with no gaps (`src/quantbt/contracts/data.py:402-404`, `bundle.py:352-355`),
so shortening row 0's `effective_to_ns` below `at + MINUTE` raises
`COVERAGE_GAP`/`ACTUAL_COVERAGE_MISMATCH` before BAR1M planning. Also notes
honestly that `58s <= max_age < 120s` passes `prepare_bar1m_close` (which
checks `EARLY - HEDGE_MARK = 58s`) and fails closed at runtime with
`MODELED_BAR_PATH_EXECUTION_TERMINAL` (checked in `H3`).

Hypotheses:
  - H1 [new, ENGINE] (16 cases): feedback in FEEDBACK_POLICIES,
    hedge_max_age in (120 * SECOND, 121 * SECOND) with offset=24 FIXED,
    reverse in (False, True), cutoff in (C3, C4 + 19).
  - H2 [regression, ENGINE] (4 cases): `test_coherent_pool_uses_both_marks_and_independent_execution_depth`
    subset (feedback in FEEDBACK_POLICIES, mode in ("common", "staggered"), depth in (0, 4)).
  - H3 [new, GUARD] (6 cases): 2 policy mark-age expiry guards at fixed offset=24
    (`58*SECOND-1` -> ValueError BAR1M_RISK_PRICE_COVERAGE at prepare;
    `120*SECOND-1` -> ValueError MODELED_BAR_PATH_EXECUTION_TERMINAL at runtime)
    plus 4 misaligned offsets (`20, 30, 31` -> BAR1M_RISK_CAUSAL_ORDER,
    `22` -> BAR1M_RISK_PRICE_COVERAGE).

Seed: 20261364.
Route: oma_bar1m_coherent_cross_market + Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_oma_bar1m_active_maintenance import C2, C3, ENTRY, REDUCTION, SECOND
from tests.q12116.test_oma_bar1m_close_stream import facts
from tests.q12116.test_oma_bar1m_coherent_cross_market import (
    CALLER,
    HEDGE_ID,
    HEDGE_ORDER,
    CrossActor,
    _execute,
    _points,
    _pool_oracle,
    coherent_cross_case,
)
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261364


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


def _with_hedge_policy_age(req, max_age_ns: int):
    fin = req.financial
    marks = (fin.marks[0], replace(fin.marks[1], maximum_age_ns=max_age_ns))
    ob = fin.order_bundle
    ir = ob.initial_risk
    rr = fin.risk_request
    return replace(
        req,
        financial=replace(
            fin,
            marks=marks,
            order_bundle=replace(ob, initial_risk=replace(ir, frame=replace(ir.frame, marks=marks))),
            risk_request=replace(rr, frame=replace(rr.frame, marks=marks)),
        ),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("hedge_max_age", [120 * SECOND, 121 * SECOND])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cutoff", [C3, C4 + 19])
def test_ag364_h1_hedge_mark_expiry_permutation_and_restore(
    request, feedback: str, hedge_max_age: int, reverse: bool, cutoff: int
):
    req, mk = coherent_cross_case(mode="staggered", depth=4, quote_side=-1, reverse=reverse)
    pr = _points(HEDGE_ID, ("100", "110"), offset=24)
    # Source timestamp is FROZEN at C2 + 24*SECOND; only mark lifetime policy changes.
    assert pr.source.rows[0].event_ns - pr.clock_origin_ns == C2 + 24 * SECOND
    assert pr.source.rows[0].available_ns - pr.clock_origin_ns == C2 + 24 * SECOND + 1
    req = _with_hedge_policy_age(req, hedge_max_age)
    assert req.financial.marks[1].maximum_age_ns == hedge_max_age
    mk = replace(mk, cross_market=replace(mk.cross_market, mark_points=pr))
    prepared = prepare_bar1m_close(req, mk, feedback_policy=feedback)
    expected, expected_actor = _execute(req, mk, feedback)

    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = CrossActor()
        warm.drain(actor)
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, state = Bar1MCloseStreamV1.restore(prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema=CALLER)
    with cold:
        c_actor = CrossActor(json.loads(state))
        cold.append(req.financial.as_of, expected_generation=0)
        cold.drain(c_actor)
        res = cold.result(finalize=True)
        assert facts(res) == facts(expected)
        assert c_actor.views == expected_actor.views

    pool, = res.native.risk_summary()["actual"]["margin_pools"]
    bal_map = {int(r["account"]): int(r["available"]) for r in _rows(res, "account.terminal_balances") if r["currency"] == 1}
    fill_ids = sorted([[int(f["order_id"]), int(f["fill_price_ticks"]), int(f["fill_delta_lots"])] for f in fills(res)])
    got = {
        "fills": fill_ids,
        "cash_a0": bal_map[0],
        "cash_a1": bal_map[1],
        "nav": round(float(res.nav), 8),
        "im": round(float(pool["initial_margin"]), 8),
        "mm": round(float(pool["maintenance_margin"]), 8),
        "headroom": round(float(pool["eligible_collateral"] - pool["maintenance_margin"]), 8),
    }
    exp = {
        "fills": [[HEDGE_ORDER, 100, 10], [ENTRY, 100, 10], [REDUCTION, 95, 4]],
        "cash_a0": 174,
        "cash_a1": 10,
        "nav": 48.0,
        "im": 164.0,
        "mm": 32.8,
        "headroom": 15.2,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][2][0] = HEDGE_ORDER
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG364",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback,
                "offset": 24,
                "hedge_max_age_s": hedge_max_age // SECOND,
                "reverse": reverse,
                "cutoff": cutoff,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mode,depth", [("common", 0), ("staggered", 4)])
def test_ag364_h2_reg_coherent_pool_baseline(request, feedback: str, mode: str, depth: int):
    req, mk = coherent_cross_case(mode=mode, depth=depth, quote_side=-1)
    res, _ = _execute(req, mk, feedback)
    if mode == "common":
        _pool_oracle(res, cash=196, lots=10, realized=0, nav=206, mm=20, headroom=186)
    else:
        _pool_oracle(res, cash=174, lots=6, realized=-20, nav=24, mm=16.4, headroom=7.6)
    _record(
        {
            "round": "AG364",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "mode": mode, "depth": depth},
        }
    )


@pytest.mark.parametrize("offset,code", [(20, "BAR1M_RISK_CAUSAL_ORDER"), (22, "BAR1M_RISK_PRICE_COVERAGE"), (30, "BAR1M_RISK_CAUSAL_ORDER"), (31, "BAR1M_RISK_CAUSAL_ORDER")])
def test_ag364_h3_misaligned_hedge_mark_rejected(request, offset: int, code: str):
    req, mk = coherent_cross_case(mode="staggered", depth=4, quote_side=-1)
    mk = replace(mk, cross_market=replace(mk.cross_market, mark_points=_points(HEDGE_ID, ("100", "110"), offset=offset)))
    with pytest.raises(ContractError) as exc_info:
        prepare_bar1m_close(req, mk, feedback_policy=FEEDBACK_POLICIES[0])
    assert exc_info.value.code == code
    _record(
        {
            "round": "AG364",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"offset": offset},
            "expected": code,
        }
    )


@pytest.mark.parametrize("max_age_ns,stage,pattern", [
    (58 * SECOND - 1, "prepare", "BAR1M_RISK_PRICE_COVERAGE"),
    (120 * SECOND - 1, "runtime", "MODELED_BAR_PATH_EXECUTION_TERMINAL"),
])
def test_ag364_h3_below_boundary_mark_expiry_rejected(request, max_age_ns: int, stage: str, pattern: str):
    req, mk = coherent_cross_case(mode="staggered", depth=4, quote_side=-1)
    req = _with_hedge_policy_age(req, max_age_ns)
    if stage == "prepare":
        with pytest.raises(ValueError, match=pattern):
            prepare_bar1m_close(req, mk, feedback_policy=FEEDBACK_POLICIES[0])
    else:
        prepare_bar1m_close(req, mk, feedback_policy=FEEDBACK_POLICIES[0])
        with pytest.raises(ValueError, match=pattern):
            _execute(req, mk, FEEDBACK_POLICIES[0])
    _record(
        {
            "round": "AG364",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"layer": "policy_age", "stage": stage, "max_age_ns": max_age_ns},
            "expected": pattern,
        }
    )
