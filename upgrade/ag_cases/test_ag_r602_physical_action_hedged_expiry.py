"""AG602. physical action hedged expiry."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_physical_action_hedged_expiry import _claims, _prefix, _risk
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261602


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
            "round": "AG602",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_chain(cross: bool, final_at: int):
    horizons = (5, 10, 16, 19, 29, 35)
    prefixes = tuple(_prefix(h, cross=cross) for h in horizons if h <= final_at)
    root, plan = prefixes[0]
    reqs = tuple(r for r, _ in prefixes)
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan)
    snaps = {}
    for idx, req in enumerate(reqs):
        h = horizons[idx]
        with owner:
            if idx:
                clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51)) if h == 29 else ()
                owner.append(req, financial_clocks=clocks, expected_generation=idx - 1)
            _advance(owner)
            res = owner.result(finalize=h == final_at)
            if h == 5:
                _risk(res, cross)
                snaps["risk_gross"] = [int(r["gross_exposure"]) for r in res.native.risk_summary()["actual"]["units"]]
            if h in (16, 19):
                _claims(res, h)
                snaps[f"claims_{h}"] = [[int(r["account"]), int(r["amount"]), int(r["remaining"])] for r in res.financial_audit_page("carry.products.claims", 0)["rows"]]
            if h < final_at:
                ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                direct = _run(req, plan).with_action_fx_basis(req)
                res = res.with_action_fx_basis(reqs)
                for name in ("account.operations", "account.cash_postings", "account.position_postings", "account.terminal_positions", "account.terminal_balances", "carry.products.claims"):
                    assert res.financial_audit_page(name, 0)["rows"] == direct.financial_audit_page(name, 0)["rows"]
                return res, snaps
        owner, caller = NativeFinancialStreamSessionV2.restore(root, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=CALLER_SCHEMA, execution_source="recorded_reports", outcome_plan=plan)
        assert caller == CALLER_BYTES


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("final_at", (29, 35))
def test_ag602_h1a_opposite_physical_expiry_chain(request, cross: bool, final_at: int):
    res, _ = _run_chain(cross, final_at)
    actions = tuple(_actions(res).values())
    m = _metrics(res)
    got = {
        "terms": [r["completion"]["terminal_at_ns"] for r in actions],
        "pnls": [r["reporting_net_count"] for r in actions],
        "closed_count": int(m["closed_count"]),
        "net_pnl": int(m["net_pnl"]),
    }
    exp = {
        "terms": [29, 33 if final_at == 35 else None],
        "pnls": [135, -106 if final_at == 35 else None],
        "closed_count": 1 if final_at == 29 else 2,
        "net_pnl": 135 if final_at == 29 else 29,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["net_pnl"] += 1
    assert _first_diff(mut, exp) == "root.net_pnl"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "final_at": final_at},
        "clock": {"final_at": final_at},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.net_pnl"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag602_h1b_action0_horizon_invariance(request, cross: bool):
    r29, _ = _run_chain(cross, 29)
    r35, _ = _run_chain(cross, 35)
    a29 = tuple(_actions(r29).values())[0]
    a35 = tuple(_actions(r35).values())[0]
    g29 = {"term": int(a29["completion"]["terminal_at_ns"]), "net": int(a29["reporting_net_count"])}
    g35 = {"term": int(a35["completion"]["terminal_at_ns"]), "net": int(a35["reporting_net_count"])}
    assert _first_diff(g29, g35) is None
    mut = deepcopy(g29)
    mut["net"] += 1
    assert _first_diff(mut, g35) == "root.net"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross},
        "clock": {"horizons": [29, 35]},
        "got": g29,
        "exp": g35,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.net"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag602_h2_regression_horizon5_risk_summary(request, cross: bool):
    _, snaps = _run_chain(cross, 29)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": cross},
        "clock": {"regression": "horizon5_risk"},
        "got": {"risk_gross": snaps["risk_gross"]},
        "exp": {"risk_gross": [800, 200]},
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag602_h3_claims_unsettled_then_settled_guard(request, cross: bool):
    _, snaps = _run_chain(cross, 29)
    got = {"c16": snaps["claims_16"], "c19": snaps["claims_19"]}
    exp = {"c16": [[0, 20, 20], [1, -5, -5]], "c19": [[0, 20, 0], [1, -5, 0]]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cross": cross},
        "clock": {"guard": "claims_16_vs_19"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"guard": "claims_transition"},
    })
