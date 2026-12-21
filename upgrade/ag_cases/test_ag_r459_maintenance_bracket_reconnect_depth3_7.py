"""AG459. Partial maintenance liquidation cancels a competing bracket across reconnect."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_oma_bar1m_active_maintenance as risk

SEED = 20261459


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


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [3, 7])
@pytest.mark.parametrize("high", ["110", "124", "130"])
@pytest.mark.parametrize("cut", [risk.C3 - 1, risk.RECEIPT - 1], ids=["pre_c3", "pre_receipt"])
def test_ag459_h1_depth3_7_high_around_canceled_tp(
    request, feedback: str, depth: int, high: str, cut: int
):
    capital = 300
    req = risk.active_request()
    req = replace(
        req,
        financial=replace(
            req.financial, opening_balances=((0, 1, (capital, *risk.ZERO[1:])),)
        ),
    )
    inputs = risk.maintenance_inputs(depth=depth, future_high=high)
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        assert len(risk.fills(warm.result())) == (2 if cut >= risk.C3 else 0)
        assert not actor.fill_views
        ckpt = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        expected_facts = risk.facts(result)

    packet = risk.Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        assert risk.facts(cold.result(finalize=True)) == expected_facts
        assert restored.caller() == actor.caller()

    entry = risk.fills(result)[0]
    liq = risk.fills(result)[1]
    (cancel,) = [r for r in risk.reports(result) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert entry["report_id"] < cancel["report_id"] < liq["report_id"]
    assert all(risk._clock(x) == (risk.C3, risk.C3, risk.RECEIPT) for x in (entry, cancel, liq))

    (cash,) = [r for r in risk._rows(result, "account.terminal_balances") if r["currency"] == 1]
    exp_cash = capital - 4 - 34 * depth
    got = {
        "fills": [[int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])] for f in risk.fills(result)],
        "cancel_unfilled": int(cancel["terminal_unfilled_count"]),
        "cash": [int(cash["available"]), int(cash["reserved"])],
        "lots_left": int(sum(p["lots"] for p in risk._rows(result, "account.terminal_positions"))),
        "fees": [int(f["count"]) for f in risk._rows(result, "account.fees")],
    }
    exp = {
        "fills": [[risk.ENTRY, 10, 100], [risk.REDUCTION, depth, 66]],
        "cancel_unfilled": 4,
        "cash": [exp_cash, 0],
        "lots_left": 10 - depth,
        "fees": [2, 2],
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG459", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"feedback": feedback, "depth": depth, "high": high, "cut": cut},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
def test_ag459_h2_reg_depth2_high130_baseline(request, feedback: str):
    req = replace(
        risk.active_request(),
        financial=replace(risk.active_request().financial, opening_balances=((0, 1, (300, *risk.ZERO[1:])),)),
    )
    inputs = risk.maintenance_inputs(depth=2, future_high="130")
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    with risk.Bar1MCloseStreamV1(prepared, horizon=risk.C3) as warm:
        warm.drain(risk.RiskActor())
        warm.append(risk.END, expected_generation=0)
        warm.drain(risk.RiskActor())
        res = warm.result(finalize=True)
    assert [(f["order_id"], f["fill_delta_lots"], f["fill_price_ticks"]) for f in risk.fills(res)] == [
        (risk.ENTRY, 10, 100), (risk.REDUCTION, 2, 66),
    ]
    _record({
        "round": "AG459", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"feedback": feedback},
    })


@pytest.mark.parametrize("mutation", ["rematched_tp", "wrong_forced_qty"])
def test_ag459_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fills": [[risk.ENTRY, 10, 100], [risk.REDUCTION, 3, 66]], "lots_left": 7}
    bad = deepcopy(exp)
    if mutation == "rematched_tp":
        bad["fills"].append([101, 4, 124])
    else:
        bad["fills"][1][1] = 4
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG459", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
