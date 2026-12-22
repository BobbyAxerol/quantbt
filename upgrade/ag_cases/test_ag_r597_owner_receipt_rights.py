"""AG597. owner receipt rights."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.outcome_source import OutcomeInvalid

from tests.q12116.test_oma_bar1m_cross_margin import case, execute, prepare_bar1m_close
from tests.q12116.test_owner_receipt_rights import dynamic
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261597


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
            "round": "AG597",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "lots",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("at", [8, 9, 10])
@pytest.mark.parametrize("total", [3, 5])
def test_ag597_h1a_dynamic_rights_at_receipt(request, side: int, at: int, total: int):
    value = dynamic(side, at, total, 5)
    if at <= 9:
        with pytest.raises(OutcomeInvalid, match="insufficient received") as exc:
            value.simulate()
        got = {"rejected": True, "error_type": type(exc.value).__name__}
        exp = {"rejected": True, "error_type": "OutcomeInvalid"}
        actual_fills = []
    else:
        out = value.simulate()
        lots = out.received_lots(40)
        got = {"rejected": False, "a_net": int(lots[0, 0, "net", "a"]), "b_net": int(lots[0, 0, "net", "b"]), "cash": int(wallets(out)[0, 1][0])}
        exp = {"rejected": False, "a_net": side * (5 - total), "b_net": 3 * side, "cash": 20000}
        actual_fills = [[int(f.report.economic_at), int(f.signed_lots)] for f in fills(out)]
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["rejected"] = not mut["rejected"]
    assert _first_diff(mut, exp) == "root.rejected"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "at": at, "total": total},
        "clock": {"submit_at": at},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"mut_check": "root.rejected"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("total", [3, 5])
def test_ag597_h1b_future_quote_prefix_invariance(request, side: int, total: int):
    v5, v1 = dynamic(side, 10, total, 5), dynamic(side, 10, total, 1)
    assert v5.financial_request.financial.order_bundle.opportunities != v1.financial_request.financial.order_bundle.opportunities
    o5, o1 = v5.simulate(), v1.simulate()
    p5 = [r for r in o5.receipts if r.report.received_at < 22]
    p1 = [r for r in o1.receipts if r.report.received_at < 22]
    assert p5 == p1
    g5 = {"prefix_len": len(p5), "b_net": int(o5.received_lots(40)[0, 0, "net", "b"])}
    g1 = {"prefix_len": len(p1), "b_net": int(o1.received_lots(40)[0, 0, "net", "b"])}
    assert _first_diff(g5, g1) is None
    mut = deepcopy(g5)
    mut["prefix_len"] += 1
    assert _first_diff(mut, g1) == "root.prefix_len"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "total": total},
        "clock": {"futures": [5, 1]},
        "got": g5,
        "exp": g1,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.prefix_len"},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag597_h2_regression_pooled_bar_retires_protection(request, feedback):
    r, m = case("79", depth=4)
    p = prepare_bar1m_close(r, m, feedback_policy=feedback)
    plan = SharedNettingV1.from_orders(financial_request=p.request, command_owners=((1000, "alpha"),), pooled_maintenance=(300,))
    result, _ = execute(r, m, feedback)
    out = plan.reconcile(result, expected_plan_identity=plan.identity)
    actual_fills = [[int(f.signed_lots)] for f in fills(out)]
    assert actual_fills == [[10], [-4]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": str(feedback)},
        "clock": {"regression": "pooled_bar_retires_protection"},
        "got": {"fills": actual_fills},
        "exp": {"fills": [[10], [-4]]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag597_h3_amend_over_received_guard(request, side: int):
    with pytest.raises(OutcomeInvalid, match="insufficient received") as exc:
        dynamic(side, 10, 6, 5).simulate()
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side},
        "clock": {"guard": "insufficient received"},
        "got": {"error_type": type(exc.value).__name__},
        "exp": {"error_type": "OutcomeInvalid"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "insufficient received"},
    })
