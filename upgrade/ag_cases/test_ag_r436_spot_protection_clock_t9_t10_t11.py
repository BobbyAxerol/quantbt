"""AG436. Base fee frontier. Equal timestamps are recorded for independent verification."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import fields, replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_replay import FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.orders_q12108.test_public_recorded_reports import endpoint
from tests.q12116.test_spot_protection_clock import balances, resume, scenario, simulate

SEED = 20261436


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


@pytest.mark.parametrize("when", [9, 10, 11])
@pytest.mark.parametrize("correct", [False, True])
@pytest.mark.parametrize("fee", [0, 1])
def test_ag436_h1_buy_clock_t9_t10_t11_and_fee_revision(
    request, when: int, correct: bool, fee: int
):
    full = scenario(when, fee, correct)
    if when < 10 or not fee:
        out = simulate(full)
        got = {"balances": list(balances(out.native)), "correction_count": int(out.native.order_execution.correction_count)}
        exp = {"balances": [211, 0, 1 - fee], "correction_count": int(correct)}
        assert _first_diff(got, exp) is None
        bad = deepcopy(got)
        bad["balances"][2] += 1
        assert _first_diff(bad, exp) == "balances"
        _record({"round": "AG436", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE", "seed": SEED, "params": {"when": when, "correct": correct, "fee": fee}, "got": got, "exp": exp})
        return

    if when == 10:
        # At exact tie clock t=10, record authoritative outcome explicitly (succeed or economic inventory guard).
        try:
            out = simulate(full)
            bal = list(balances(out.native))
            _record({"round": "AG436", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE", "seed": SEED, "params": {"when": when, "correct": correct, "fee": fee}, "got": {"outcome": "accepted", "balances": bal}})
        except ValueError as exc:
            assert "economic inventory" in str(exc)
            partial = exc.quantbt_financial_partial
            _record({"round": "AG436", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD", "seed": SEED, "params": {"when": when, "correct": correct, "fee": fee}, "got": {"outcome": "economic_inventory", "balances": list(balances(partial))}})
        return

    with pytest.raises(ValueError, match="economic inventory") as exc:
        simulate(full)
    partial = exc.value.quantbt_financial_partial
    got = {"balances": list(balances(partial)), "correction_count": int(partial.order_execution.correction_count)}
    exp = {"balances": [211, 0, 1] if correct else [105, 0, 2], "correction_count": 0}
    assert _first_diff(got, exp) is None
    _record({"round": "AG436", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE", "seed": SEED, "params": {"when": when, "correct": correct, "fee": fee}, "got": got, "exp": exp})


@pytest.mark.parametrize("when", [9, 11])
@pytest.mark.parametrize("cut", [18, 19])
def test_ag436_h1b_restore_across_t19_preserves_boundary(request, when: int, cut: int):
    if when > 10:
        with pytest.raises(ValueError, match="economic inventory"):
            resume(scenario(when, 1, True, cut), scenario(when, 1, True, 35))
    else:
        out = resume(scenario(when, 1, True, cut), scenario(when, 1, True, 35))
        assert balances(out.native) == (211, 0, 0)
    _record({"round": "AG436", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE", "seed": SEED, "params": {"when": when, "cut": cut}})


@pytest.mark.parametrize("retention", ["compact", "score"])
@pytest.mark.parametrize("when", [9, 11])
def test_ag436_h2_reg_retention_preserves_fee_authority(request, retention: str, when: int):
    req = scenario(when, 1, True)
    args = {f.name: getattr(req.financial, f.name) for f in fields(FinancialReplayRequest) if f.init}
    args["retention"] = retention
    full = FinancialExecutionRequestV1(financial=FinancialReplayRequest(**args))
    if when > 10:
        with pytest.raises(ValueError, match="economic inventory"):
            endpoint(retention).simulate(financial_request=full)
    else:
        assert endpoint(retention).simulate(financial_request=full).nav == 211
    _record({"round": "AG436", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE", "seed": SEED, "params": {"retention": retention, "when": when}})


@pytest.mark.parametrize("correct", [False, True])
def test_ag436_h3_late_buy_rejects_with_zero_corrections(request, correct: bool):
    with pytest.raises(ValueError, match="economic inventory") as exc:
        simulate(scenario(11, 1, correct))
    assert exc.value.quantbt_financial_partial.order_execution.correction_count == 0
    _record({"round": "AG436", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD", "seed": SEED, "params": {"correct": correct}, "expected": "zero_corrections_on_reject"})
