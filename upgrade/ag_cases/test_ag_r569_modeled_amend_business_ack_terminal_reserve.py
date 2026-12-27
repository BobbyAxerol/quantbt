"""AG569. modeled amend business ack terminal reserve."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

from tests.q12116.test_business_response_stream_frontier import _assert_received_at, _checkpoint, _continuous, restore
from tests.q12116.test_imported_terminal_order_receipts import _client_views
from tests.q12116.test_modeled_amend_business_ack import _order_reports, _position_facts, amendment_request
from tests.q12116.test_modeled_immediate_match_frontier import _fills
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_physical_late_product_restatement import _balances, _rows

SEED = 20261569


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
            "round": "AG569",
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


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize(
    "case,kind,reason,second_lots,last,final_lots,realized",
    [
        ("accepted", "Amended", None, 1, (18, "53"), 1, -148),
        ("rejected", "Rejected", "DECLARED_MODELED_AMEND_REJECTED", 1, (17, "51"), 1, -150),
        ("below_filled", "Rejected", "AMEND_TOTAL_BELOW_FILLED", 1, (17, "51"), 1, -150),
        ("filled_before_effect", "Rejected", "ORDER_ALREADY_TERMINAL", 2, None, 1, -152),
        ("shrink_to_filled", "Amended", None, 1, None, 2, -101),
        ("early_refusal", "Rejected", "PRICE_BAND", 1, (17, "51"), 1, -150),
    ],
)
def test_ag569_h1a_modeled_amend_ack_terminal_and_reserve(
    request, cross: bool, case: str, kind: str, reason: str | None, second_lots: int, last, final_lots: int, realized: int
):
    root, middle, final = (amendment_request(at, cross, case=case) for at in (14, 19, 24))
    views, expected = _continuous(final)
    first_closes = [(103, 0, 11, -1, "50"), (103, 0, 14, -second_lots, "49")]
    exp_fills = [(101, 0, 5, 4, "100"), (102, 1, 7, -1, "100"), *first_closes]
    if last is not None:
        exp_fills.append((103, 0, last[0], -1, last[1]))
    with NativeFinancialStreamSessionV2(root) as owner:
        assert _client_views(owner) == {at: v for at, v in views.items() if at <= 14}
        pending = _checkpoint(owner)
    with restore(root, pending) as owner:
        owner.append(middle, expected_generation=0)
        assert _client_views(owner) == {at: v for at, v in views.items() if 14 < at <= 19}
        awaiting = _checkpoint(owner)
    with restore(root, awaiting) as owner:
        owner.append(final, expected_generation=1)
        assert _client_views(owner) == {at: v for at, v in views.items() if at > 19}
        result = owner.result(finalize=True)
    cash = 218 - 40 + realized - (len(exp_fills) - 1)
    assert _fills(result) == _fills(expected) == exp_fills
    reps = _order_reports(result, 103)
    (amendment,) = [r for r in reps if r[0] == 105 and r[2] in ("Amended", "Rejected")]
    got = {
        "kind": amendment[2],
        "rev": int(amendment[1]),
        "cash_0_1": int(_balances(result)[(0, 1)][0]),
        "res_0_1": int(_balances(result)[(0, 1)][1]),
        "final_lots_0": int(_position_facts(result)[0][1]),
        "realized_0": int(_position_facts(result)[0][2]),
    }
    exp = {
        "kind": kind,
        "rev": 2 if kind == "Amended" else 1,
        "cash_0_1": cash,
        "res_0_1": 0,
        "final_lots_0": final_lots,
        "realized_0": realized,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    if reason is not None:
        assert reason in result.native.order_execution.report_reasons
    mut = deepcopy(got)
    mut["cash_0_1"] += 1
    assert _first_diff(mut, exp) == "root.cash_0_1"
    actual_fills = [list(x) for x in _fills(result)]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "case": case},
        "clock": {"amend_cmd": 12, "effect": 16, "recv": 22},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[3]) for r in actual_fills),
        "branch_evidence": {"reason": reason, "mut_check": "root.cash_0_1"},
    })


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("quote_microstep", [0, 4])
def test_ag569_h1b_same_timestamp_microstep_order(request, cross: bool, quote_microstep: int):
    req = amendment_request(24, cross, response_changes={"microstep": 3}, same_time_quote=quote_microstep)
    views, result = _continuous(req)
    earlier = quote_microstep == 0
    got = {"cash_0_1": int(_balances(result)[(0, 1)][0]), "terminal_reason": "ORDER_ALREADY_TERMINAL" in result.native.order_execution.report_reasons}
    exp = {"cash_0_1": 22 if earlier else 26, "terminal_reason": earlier}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["cash_0_1"] += 1
    assert _first_diff(mut, exp) == "root.cash_0_1"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross, "quote_microstep": quote_microstep},
        "clock": {"microstep_ack": 3, "microstep_quote": quote_microstep},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.cash_0_1"},
    })


@pytest.mark.parametrize("case", ["accepted", "early_refusal"])
def test_ag569_h2_regression_finite_endpoint(request, case: str):
    ep = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1")
    res = ep.simulate(financial_request=amendment_request(24, False, case=case))
    got_cash = int(_balances(res)[(0, 1)][0])
    exp_cash = 26 if case == "accepted" else 24
    assert got_cash == exp_cash
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"case": case},
        "clock": {"regression": case},
        "got": {"cash": got_cash},
        "exp": {"cash": exp_cash},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("changes", [{"revision_id": 1}, {"order_id": 102}, {"outcome": "cancel_accepted"}])
def test_ag569_h3_mismatched_response_identity_guard(request, changes: dict):
    with pytest.raises(ValueError, match="revision_id|action/order_id") as exc:
        amendment_request(24, False, response_changes=changes)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": changes,
        "clock": {"guard": "response_identity"},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": True},
    })
