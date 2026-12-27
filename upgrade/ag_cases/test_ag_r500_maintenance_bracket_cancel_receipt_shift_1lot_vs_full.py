"""AG500. Partial and complete maintenance, sibling cancellation and delayed feedback."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_oma_bar1m_active_maintenance as risk

SEED = 20261500


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _req_with_fb(capital: int, fb_latency: int):
    req = risk.active_request()
    fin = req.financial
    orders = fin.order_bundle
    prof = replace(orders.profile, feedback_latency_ns=fb_latency)
    dt = (risk.ORDINARY_AT, risk.CANCEL_AT, risk.C3 + fb_latency - 1)
    return replace(
        req,
        financial=replace(
            fin,
            opening_balances=((0, 1, (capital, *risk.ZERO[1:])),),
            order_bundle=replace(orders, profile=prof, decision_times=dt),
        ),
    )


def _run_case(req, inputs, feedback: str, cut: int, receipt_at: int, depth: int, capital: int):
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        assert len(risk.fills(warm.result())) == (2 if cut >= risk.C3 and not (capital == 300 and depth in (1, 9)) else (1 if cut >= risk.C3 else 0))
        assert bool(actor.fill_views) == (cut >= receipt_at)
        cp = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        expected = risk.facts(result)
    pkt = risk.Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        assert risk.facts(cold.result(finalize=True)) == expected
        assert restored.caller() == actor.caller()
    return result


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (9, 10))
@pytest.mark.parametrize("fb_latency", (10, 30))
@pytest.mark.parametrize("cut_kind", ("at_match", "pre_receipt"))
def test_ag500_h1a_cancel_receipt_shift_keep1_vs_full(
    request, feedback: str, depth: int, fb_latency: int, cut_kind: str
):
    capital = 350
    receipt_at = risk.C3 + max(fb_latency, 20)
    cut = risk.C3 if cut_kind == "at_match" else receipt_at - 1
    req = _req_with_fb(capital, fb_latency)
    inputs = risk.maintenance_inputs(depth=depth, future_high="130")
    result = _run_case(req, inputs, feedback, cut, receipt_at, depth, capital)
    got_fills = [
        [int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])]
        for f in risk.fills(result)
    ]
    exp_fills = [[risk.ENTRY, 10, 100], [risk.REDUCTION, depth, 66]]
    assert got_fills == exp_fills
    cancel, = [r for r in risk.reports(result) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert int(cancel["terminal_unfilled_count"]) == 4
    entry, liq = risk.fills(result)
    assert entry["report_id"] < cancel["report_id"] < liq["report_id"]
    assert all(risk._clock(x) == (risk.C3, risk.C3, receipt_at) for x in (entry, cancel, liq))
    cash, = [r for r in risk._rows(result, "account.terminal_balances") if r["currency"] == 1]
    exp_cash = capital - 4 - 34 * depth
    assert (int(cash["available"]), int(cash["reserved"])) == (exp_cash, 0)
    rem = int(sum(p["lots"] for p in risk._rows(result, "account.terminal_positions")))
    assert rem == 10 - depth
    got_fees = [int(f["count"]) for f in risk._rows(result, "account.fees")]
    assert got_fees == [2, 2]
    _record(
        {
            "round": "AG500",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "depth": depth, "capital": capital, "fb_latency": fb_latency, "cut_kind": cut_kind},
            "clock": {"match": risk.C3, "receipt": receipt_at, "cut": cut},
            "currency": "quote_unit",
            "got": {"fills": got_fills, "cash": int(cash["available"]), "remaining_lots": rem, "fees": got_fees, "cancel_unfilled": int(cancel["terminal_unfilled_count"])},
            "exp": {"fills": exp_fills, "cash": exp_cash, "remaining_lots": 10 - depth, "fees": [2, 2], "cancel_unfilled": 4},
        }
    )


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (9, 10))
def test_ag500_h1b_future_high_invariance_and_mutation(request, feedback: str, depth: int):
    req = _req_with_fb(350, 20)
    res_124 = _run_case(req, risk.maintenance_inputs(depth=depth, future_high="124"), feedback, risk.C3, risk.RECEIPT, depth, 350)
    res_130 = _run_case(req, risk.maintenance_inputs(depth=depth, future_high="130"), feedback, risk.C3, risk.RECEIPT, depth, 350)
    econ_124 = {k: v for k, v in risk.facts(res_124).items() if k not in ("plan", "projection")}
    econ_130 = {k: v for k, v in risk.facts(res_130).items() if k not in ("plan", "projection")}
    assert econ_124 == econ_130
    got_fills = [[int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])] for f in risk.fills(res_124)]
    mutated = deepcopy(got_fills)
    mutated[1][1] -= 1
    diff = _first_diff(mutated, got_fills)
    assert diff
    _record(
        {
            "round": "AG500",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "depth": depth, "future_high": ["124", "130"]},
            "clock": {"match": risk.C3, "receipt": risk.RECEIPT},
            "currency": "quote_unit",
            "got": {"fills": got_fills, "mutation_diff": diff},
            "exp": {"equal_across_future_high": True},
        }
    )


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
def test_ag500_h2_regression_baseline_full_close(request, feedback: str):
    req = _req_with_fb(350, 20)
    result = _run_case(req, risk.maintenance_inputs(depth=10, future_high="130"), feedback, risk.C3, risk.RECEIPT, 10, 350)
    got_fills = [[int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])] for f in risk.fills(result)]
    exp_fills = [[risk.ENTRY, 10, 100], [risk.REDUCTION, 10, 66]]
    assert got_fills == exp_fills
    _record(
        {
            "round": "AG500",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "depth": 10, "capital": 350},
            "clock": {"match": risk.C3, "receipt": risk.RECEIPT},
            "currency": "quote_unit",
            "got": {"fills": got_fills},
            "exp": {"fills": exp_fills},
        }
    )


@pytest.mark.parametrize(
    "depth,reason",
    [
        (1, "order risk worsens maintenance deficit"),
        (9, "INSUFFICIENT_NATIVE_CURRENCY"),
    ],
)
def test_ag500_h3_guard_explicit_rejection_reasons(request, depth: int, reason: str):
    req = _req_with_fb(300, 20)
    result = _run_case(req, risk.maintenance_inputs(depth=depth, future_high="130"), risk.FEEDBACK_POLICIES[0], risk.C3, risk.RECEIPT, depth, 300)
    rej = [
        {"order_id": int(r["order_id"]), "report_kind": int(r["report_kind"]), "reason": r["reason"]}
        for r in risk.reports(result)
        if r["order_id"] == risk.REDUCTION and r["reason"] == reason
    ]
    assert len(rej) == 1, risk.reports(result)
    assert len(risk.fills(result)) == 1
    cash, = [r for r in risk._rows(result, "account.terminal_balances") if r["currency"] == 1]
    assert int(cash["available"]) == 298
    _record(
        {
            "round": "AG500",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"depth": depth, "capital": 300},
            "clock": {"match": risk.C3, "receipt": risk.RECEIPT},
            "currency": "quote_unit",
            "got": {"rejects": rej, "cash": int(cash["available"])},
            "exp": {"reason": reason, "cash": 298},
        }
    )
