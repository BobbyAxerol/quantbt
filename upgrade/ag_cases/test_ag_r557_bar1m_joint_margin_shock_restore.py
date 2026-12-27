"""AG557. bar1m joint margin shock restore."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.core.financial_hedge import BAR_JOINT_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_hedge_bar1m_pool_roster import (
    C3,
    END,
    FEEDBACK_POLICIES,
    LATER,
    MINUTE,
    PoolActor,
    _clock,
    _rows,
    endpoint,
    facts,
    fills,
    prepare_bar1m_close,
    reports,
)

from tests.q12116.test_bar1m_joint_margin import case

SEED = 20261557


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
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG557",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_joint(feedback, future: str, shock: int):
    r, m = case(shock, future=future)
    prepared = prepare_bar1m_close(r, m, feedback_policy=feedback)
    assert BAR_JOINT_CAPABILITY in prepared.request.handshake.required_capabilities
    actor = PoolActor()
    out = endpoint().simulate(financial_request=r, market_inputs=m, strategy=actor, feedback_policy=feedback)
    (pool,) = out.native.risk_summary()["actual"]["margin_pools"]
    close = [s for s in fills(out) if s["order_id"] == LATER]
    quote = sum(int(row["available"]) for row in _rows(out, "account.terminal_balances"))
    prefix = PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as runner:
        runner.drain(prefix)
        packet = runner.checkpoint(caller_schema="joint557", caller_state=json.dumps(prefix.views).encode())
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema="joint557"
    )
    with cold:
        observed = PoolActor(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(observed)
        recovered = cold.result(finalize=True)
    assert facts(recovered) == facts(out)
    assert recovered.native.risk_summary() == out.native.risk_summary()
    assert observed.views == actor.views
    return {
        "quote": quote,
        "close_count": len(close),
        "nav": round(float(pool["nav"]), 8),
        "shock_nav": round(float(pool["scenarios"][0]["nav"]), 8),
        "mm": round(float(pool["maintenance_margin"]), 8),
    }, close


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future", ["65", "100"])
@pytest.mark.parametrize("shock", [40, 50])
def test_ag557_h1a_joint_margin_fx_clock_shock_restore(
    request, feedback, future: str, shock: int
):
    got, close = _run_joint(feedback, future, shock)
    lots = 10
    quote = 85 - 4 + 24 - 2
    if future == "65":
        lots -= 2
        quote += 2 * (83 - 100) - 2
    def nav_fn(mark: int) -> float:
        return float(2 * (quote + (lots + 1) * (mark - 100) + 6 * (110 - mark)))
    exp_nav = nav_fn(int(future))
    exp_shock_nav = nav_fn(shock)
    exp = {
        "quote": quote,
        "close_count": 1 if future == "65" else 0,
        "nav": round(exp_nav, 8),
        "shock_nav": round(exp_shock_nav, 8),
        "mm": round(0.1 * (exp_nav - exp_shock_nav), 8),
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["mm"] += 1.0
    assert _first_diff(mut, exp) == "root.mm"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "future": future, "shock": shock},
        "clock": {"c3": C3, "cut": C3 + 10, "ioc_at": C3 + MINUTE},
        "got": got,
        "exp": exp,
        "fills": [[int(c["order_id"]), int(c["fill_delta_lots"]), int(c["fill_price_ticks"])] for c in close],
        "raw_row_count": len(close),
        "raw_total_lots": sum(int(c["fill_delta_lots"]) for c in close),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.mm"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("shock_hi", [1, 40])
def test_ag557_h1b_shock_admission_set_divergence(request, feedback, shock_hi: int):
    r_lo, m_lo = case(40)
    r_hi, m_hi = case(shock_hi)
    o_hi = endpoint().simulate(financial_request=r_hi, market_inputs=m_hi, strategy=PoolActor(), feedback_policy=feedback)
    ids = [(int(f["order_id"]), int(f["fill_delta_lots"])) for f in fills(o_hi) if _clock(f)[0] == C3]
    exp_ids = [(29, 1), (100, 10), (31, 6)] if shock_hi == 40 else [(29, 1), (31, 6)]
    assert _first_diff([list(x) for x in ids], [list(x) for x in exp_ids]) is None
    mut = [list(x) for x in ids]
    mut[0][1] += 1
    assert _first_diff(mut, [list(x) for x in exp_ids]) == "root[0][1]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": str(feedback), "shock": shock_hi},
        "clock": {"admission_at": C3},
        "got": {"ids": [list(x) for x in ids]},
        "exp": {"ids": [list(x) for x in exp_ids]},
        "fills": [],
        "raw_row_count": len(ids),
        "raw_total_lots": sum(x[1] for x in ids),
        "branch_evidence": {"mut_check": "root[0][1]"},
    })


@pytest.mark.parametrize("future", ["65", "100"])
def test_ag557_h2_regression_joint_stress(request, future: str):
    got, _ = _run_joint(FEEDBACK_POLICIES[0], future, 40)
    assert got["close_count"] == (1 if future == "65" else 0)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"future": future},
        "clock": {"regression": "test_stress_uses_cursor_fx_before_partial_ioc_and_after_restore"},
        "got": got,
        "exp": {"ok": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("guard_kind", ["relabel_pool", "mutate_fx"])
def test_ag557_h3_relabel_pool_and_fx_guards(request, guard_kind: str):
    r, m = case(40)
    if guard_kind == "relabel_pool":
        with pytest.raises(ValueError, match="pool") as exc:
            prepare_bar1m_close(r, replace(m, cross_margin_pool_id=700), feedback_policy=FEEDBACK_POLICIES[0])
    else:
        risk = r.financial.risk_request
        (s,) = risk.scenarios
        claim = replace(s, frame=replace(s.frame, fx=(s.frame.fx[0], replace(s.frame.fx[1], value=7.0))))
        with pytest.raises(ValueError, match="committed FX") as exc:
            FinancialExecutionRequestV1(financial=replace(r.financial, risk_request=replace(risk, scenarios=(claim,))))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": guard_kind},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": guard_kind},
    })
