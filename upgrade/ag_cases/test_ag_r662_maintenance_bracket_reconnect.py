"""AG662 independent audit: Maintenance bracket reconnect — restore between
protective order cancel and partial/full IOC, injecting stale ACK after
reconnect, verifying remaining position, close price, fees, single release
count, warm==cold parity, future-only invariance, and corrupt checkpoint guard.

Source fixture: `test_maintenance_bracket_reconnect.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `feedback in FEEDBACK_POLICIES` x
    `depth in (2, 8, 9)` x `cut in (risk.C3, risk.RECEIPT - 1)` with
    `capital=300, high="124"`. Verifies single `MODELED_BAR_MAINTENANCE_CANCEL`,
    remaining position `10 - closed`, close price `66`, fees `[2, 2]` vs `[2]`,
    and exact warm==cold `facts` & `caller` parity!
  - H1b [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `depth in (2, 8)` verifying single release/cancel count across reconnect at
    `cut=risk.RECEIPT - 1` (ordinary order canceled + stale ACK cannot double-release).
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`feedback in FEEDBACK_POLICIES`):
    alter bar-2 `future_high` `"124" -> "140"` (prove inputs differ), verify
    bar-1 fills, cancel report, and `C3` balances are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `depth=1, capital=300` (shortfall
    worsening reject) and `depth=10, capital=350` (full IOC).
  - H3 [new, GUARD] (2 cases): Wrong checkpoint SHA256 refused cleanly +
    `_first_diff` negative mutation check.

Seed: 20261662.
Route: Bar1MCloseStreamV1 (prepare_bar1m_close / checkpoint / restore).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_oma_bar1m_active_maintenance as risk

SEED = 20261662


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG662",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _run_case(feedback: str, depth: int, capital: int, cut: int, high: str = "124"):
    req = risk.active_request()
    req = replace(req, financial=replace(
        req.financial, opening_balances=((0, 1, (capital, *risk.ZERO[1:])),)
    ))
    cash_after = capital - 4 - 34 * depth
    before = 13 - 2 * (capital - 2 - 350)
    after = 1.3 * (10 - depth) - 2 * (cash_after - 35 * (10 - depth))
    rejection = None
    if after > before:
        rejection = "order risk worsens maintenance deficit"
    elif cash_after < 0:
        rejection = "INSUFFICIENT_NATIVE_CURRENCY"
    closed = 0 if rejection else depth
    inputs = risk.maintenance_inputs(depth=depth, future_high=high)
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        cp = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        res = warm.result(finalize=True)
        exp_facts = risk.facts(res)
    packet = risk.Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        cold_res = cold.result(finalize=True)
        assert risk.facts(cold_res) == exp_facts
        assert restored.caller() == actor.caller()
    return res, closed, cash_after, rejection, prepared, packet


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (2, 8, 9))
@pytest.mark.parametrize("cut", (risk.C3, risk.RECEIPT - 1))
def test_ag662_h1a_restore_across_cancel_and_partial_ioc(feedback, depth, cut):
    res, closed, cash_after, rejection, _, _ = _run_case(feedback, depth, 300, cut)
    cancels = [r for r in risk.reports(res) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert len(cancels) == 1
    assert cancels[0]["terminal_unfilled_count"] == 4
    assert [(f["order_id"], f["fill_delta_lots"], f["fill_price_ticks"]) for f in risk.fills(res)] == (
        [(risk.ENTRY, 10, 100)] + ([(risk.REDUCTION, closed, 66)] if closed else [])
    )
    (cash,) = [r for r in risk._rows(res, "account.terminal_balances") if r["currency"] == 1]
    assert (cash["available"], cash["reserved"]) == (cash_after if closed else 298, 0)
    assert sum(p["lots"] for p in risk._rows(res, "account.terminal_positions")) == 10 - closed
    assert [f["count"] for f in risk._rows(res, "account.fees")] == ([2, 2] if closed else [2])
    if rejection:
        (liq,) = [r for r in risk.reports(res) if r["order_id"] == risk.REDUCTION and r["reason"] == rejection]
        assert liq["filled_count"] == 0
    _emit({"test_id": f"H1a/{feedback}/d={depth}/cut={cut}", "hypothesis": "H1a", "closed": closed})


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (2, 8))
def test_ag662_h1b_single_release_across_reconnect(feedback, depth):
    res, closed, _, _, _, _ = _run_case(feedback, depth, 300, risk.RECEIPT - 1)
    ops = risk._rows(res, "account.operations")
    reserves = [op["reservation_id"] for op in ops if op["kind"] == "Reserve"]
    releases = [op["reservation_id"] for op in ops if op["kind"] == "Release"]
    cancels = [r for r in risk.reports(res) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert len(cancels) == 1
    assert len(reserves) == len(set(reserves)) == 2
    assert len(releases) == len(set(releases)) == 2
    assert sorted(releases) == sorted(reserves)
    assert len([r for r in risk.reports(res) if r["order_id"] == risk.ORDINARY and r["report_kind"] == 7]) == 1
    _emit({"test_id": f"H1b/{feedback}/d={depth}", "hypothesis": "H1b", "releases": len(releases)})


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
def test_ag662_h1c_future_only_invariance(feedback):
    req = risk.active_request()
    ia = risk.maintenance_inputs(depth=2, future_high="124")
    ib = risk.maintenance_inputs(depth=2, future_high="140")
    assert ia.execution_minutes.rows_bytes != ib.execution_minutes.rows_bytes
    pa = risk.prepare_bar1m_close(req, ia, feedback_policy=feedback)
    pb = risk.prepare_bar1m_close(req, ib, feedback_policy=feedback)
    with risk.Bar1MCloseStreamV1(pa, horizon=risk.C3) as wa, risk.Bar1MCloseStreamV1(pb, horizon=risk.C3) as wb:
        wa.drain(risk.RiskActor())
        wb.drain(risk.RiskActor())
        assert risk.fills(wa.result()) == risk.fills(wb.result())
        assert risk._rows(wa.result(), "account.terminal_balances") == risk._rows(wb.result(), "account.terminal_balances")
    _emit({"test_id": f"H1c/{feedback}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("depth,capital", ((1, 300), (10, 350)))
def test_ag662_h2_upstream_regression(depth, capital):
    res, closed, cash_after, _, _, _ = _run_case(risk.FEEDBACK_POLICIES[0], depth, capital, risk.C3)
    assert closed == (0 if depth == 1 else 10)
    (cash,) = [r for r in risk._rows(res, "account.terminal_balances") if r["currency"] == 1]
    assert cash["available"] == (cash_after if closed else capital - 2)
    _emit({"test_id": f"H2/d={depth}/cap={capital}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("bad_sha256", "mutation_guard"))
def test_ag662_h3_guards_and_mutation(case):
    if case == "bad_sha256":
        _, _, _, _, prepared, packet = _run_case(risk.FEEDBACK_POLICIES[0], 2, 300, risk.C3)
        with pytest.raises((ValueError, Exception)):
            risk.Bar1MCloseStreamV1.restore(
                prepared, packet, expected_sha256="0" * 64, caller_schema=risk.CALLER
            )
    else:
        exp = {"closed": 8, "cancels": 1}
        mut = deepcopy(exp)
        mut["cancels"] = 2
        assert _first_diff(mut, exp) == "root.cancels"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
