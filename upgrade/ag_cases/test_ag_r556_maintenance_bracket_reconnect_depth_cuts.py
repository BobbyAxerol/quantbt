"""AG556. maintenance bracket reconnect depth cuts."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_oma_bar1m_active_maintenance as risk

SEED = 20261556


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
            "round": "AG556",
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


def _run_case(feedback, depth: int, capital: int, cut: int, high: str):
    req = risk.active_request()
    req = replace(
        req,
        financial=replace(
            request_fin := req.financial,
            opening_balances=((0, 1, (capital, *risk.ZERO[1:])),),
        ),
    )
    inputs = risk.maintenance_inputs(depth=depth, future_high=high)
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        pre_fills = len(risk.fills(warm.result()))
        saw_view = bool(actor.fill_views)
        checkpoint = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        res = warm.result(finalize=True)
        exp_facts = risk.facts(res)
    packet = risk.Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        assert risk.facts(cold.result(finalize=True)) == exp_facts
        assert restored.caller() == actor.caller()
    (cash,) = [r for r in risk._rows(res, "account.terminal_balances") if r["currency"] == 1]
    (cancel,) = [r for r in risk.reports(res) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    fls = [[int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])] for f in risk.fills(res)]
    fees = [int(f["count"]) for f in risk._rows(res, "account.fees")]
    lots = int(sum(p["lots"] for p in risk._rows(res, "account.terminal_positions")))
    return {
        "fills": fls,
        "fees": fees,
        "cash_avail": int(cash["available"]),
        "cash_res": int(cash["reserved"]),
        "lots": lots,
        "cancel_unfilled": int(cancel["terminal_unfilled_count"]),
        "pre_fills": pre_fills,
        "saw_view": saw_view,
    }, res


def _oracle(depth: int, capital: int, cut: int):
    cash_after = capital - 4 - 34 * depth
    before = Decimal("13") - 2 * Decimal(capital - 2 - 350)
    after = Decimal("1.3") * (10 - depth) - 2 * Decimal(cash_after - 35 * (10 - depth))
    rejection = None
    if after > before:
        rejection = "order risk worsens maintenance deficit"
    elif cash_after < 0:
        rejection = "INSUFFICIENT_NATIVE_CURRENCY"
    closed = 0 if rejection else depth
    fls = [[risk.ENTRY, 10, 100]] + ([[risk.REDUCTION, closed, 66]] if closed else [])
    return {
        "fills": fls,
        "fees": [2, 2] if closed else [2],
        "cash_avail": cash_after if closed else capital - 2,
        "cash_res": 0,
        "lots": 10 - closed,
        "cancel_unfilled": 4,
        "pre_fills": (1 + bool(closed)) if cut >= risk.C3 else 0,
        "saw_view": cut >= risk.RECEIPT,
    }, rejection


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [1, 2, 8, 9])
@pytest.mark.parametrize("cut", [risk.C3, risk.RECEIPT - 1])
def test_ag556_h1a_maintenance_cancel_partial_ioc_reconnect(
    request, feedback, depth: int, cut: int
):
    got, res = _run_case(feedback, depth, 300, cut, "124")
    exp, rejection = _oracle(depth, 300, cut)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    entry = risk.fills(res)[0]
    (cancel,) = [r for r in risk.reports(res) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    if rejection:
        (liq,) = [r for r in risk.reports(res) if r["order_id"] == risk.REDUCTION and r["reason"] == rejection]
    else:
        liq = risk.fills(res)[1]
    assert entry["report_id"] < cancel["report_id"] < liq["report_id"]
    assert got["lots"] >= 0
    mut = deepcopy(got)
    mut["cash_avail"] += 1
    assert _first_diff(mut, exp) == "root.cash_avail"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "depth": depth, "cut": cut},
        "clock": {"c3": risk.C3, "receipt": risk.RECEIPT, "cut": cut},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r[1] for r in got["fills"]),
        "branch_evidence": {"rejection": rejection, "warm_eq_cold": True, "mut_check": "root.cash_avail"},
    })


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [1, 8])
def test_ag556_h1b_future_high_divergence_invariance(request, feedback, depth: int):
    i_lo = risk.maintenance_inputs(depth=depth, future_high="124")
    i_hi = risk.maintenance_inputs(depth=depth, future_high="130")
    assert i_lo != i_hi
    got_lo, _ = _run_case(feedback, depth, 300, risk.C3, "124")
    got_hi, _ = _run_case(feedback, depth, 300, risk.C3, "130")
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["lots"] += 1
    assert _first_diff(mut, got_hi) == "root.lots"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": str(feedback), "depth": depth},
        "clock": {"future_high": ["124", "130"]},
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "raw_row_count": len(got_lo["fills"]),
        "raw_total_lots": sum(r[1] for r in got_lo["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.lots"},
    })


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
def test_ag556_h2_regression_full_ioc_350(request, feedback):
    got, _ = _run_case(feedback, 10, 350, risk.C3, "124")
    exp, _ = _oracle(10, 350, risk.C3)
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": str(feedback)},
        "clock": {"regression": "depth10_capital350"},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(r[1] for r in got["fills"]),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("bad_sha", [True, False])
def test_ag556_h3_corrupt_fingerprint_guard(request, bad_sha: bool):
    req = risk.active_request()
    prepared = risk.prepare_bar1m_close(req, risk.maintenance_inputs(depth=2, future_high="124"), feedback_policy=risk.FEEDBACK_POLICIES[0])
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=risk.C3) as warm:
        warm.drain(actor)
        ckpt = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
    packet = risk.Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    rejected = False
    err_type = None
    if bad_sha:
        with pytest.raises((ValueError, RuntimeError)) as exc:
            risk.Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256="0" * 64, caller_schema=risk.CALLER)
        rejected = True
        err_type = type(exc.value).__name__
    else:
        cold, _ = risk.Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER)
        cold.close()
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"bad_sha": bad_sha},
        "clock": {"guard": "checkpoint_fingerprint"},
        "got": {"rejected": rejected, "error_type": err_type},
        "exp": {"rejected": True, "error_type": "ValueError_or_RuntimeError"} if bad_sha else {"rejected": False, "error_type": None},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": bad_sha},
    })
