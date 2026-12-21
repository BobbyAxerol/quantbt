"""AG513. Pending and terminal funding with signed and zero corrections."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_physical_action_funding_completion import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    NativeFinancialStreamSessionV2,
    _actions,
    _advance,
    _funding_request,
    _metrics,
    _restore,
    _run,
    _scoped,
)

SEED = 20261513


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


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("rate,amount", [("0.004", 0), ("0.01", -1), ("-0.01", 1)])
@pytest.mark.parametrize("horizon", [23, 24])
def test_ag513_h1a_funding_completion_both_sides_of_clock(
    request, cross: bool, rate: str, amount: int, horizon: int
):
    res = _run(*_funding_request(horizon, cross=cross, rate=rate))
    if horizon == 23:
        pending = _actions(res)["alpha"]["completion"]["pending_obligation_ids"]
        assert pending == ["carry.entitlements:0:1001"]
        assert _metrics(res)["win_rate"] is None
        got = {"pending": pending, "terminal_at_ns": None}
        exp = {"pending": ["carry.entitlements:0:1001"], "terminal_at_ns": None}
    else:
        rows = res.financial_audit_page("carry.funding_payments", 0)["rows"]
        assert rows == [{"payment_id": 1002, "entitlement": 1001, "amount": amount, "revision": 0}]
        ops = res.financial_audit_page("account.operations", 0)["rows"]
        cf = [r["count"] for r in ops if r["kind"] == "SettledCashflow" and r["channel"] == "Funding"]
        assert cf == ([amount] if amount else [])
        term = _actions(res)["alpha"]["completion"]["terminal_at_ns"]
        assert term == (None if amount else 24)
        got = {"payment_amount": int(rows[0]["amount"]), "cashflows": cf, "terminal_at_ns": term}
        exp = {"payment_amount": amount, "cashflows": [amount] if amount else [], "terminal_at_ns": None if amount else 24}
    _record(
        {
            "round": "AG513",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "rate": rate, "horizon": horizon},
            "clock": {"payment_avail": 24, "payment_recv": 30, "horizon": horizon},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("revised_rate,amount,completion", [("0.003", 0, 24), ("0.01", -1, 33), ("-0.01", 1, 33)])
def test_ag513_h1b_zero_revised_to_signed_unit_and_mutation(
    request, cross: bool, revised_rate: str, amount: int, completion: int
):
    res = _run(*_funding_request(35, cross=cross, rate="0.004", revised_rate=revised_rate))
    pay, = res.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert (pay["amount"], pay["revision"]) == (amount, 1)
    native = res.native.financial_action_receipt_frontier_v1()
    got_frontier = [(r[1], r[5]) for r in native["rows"] if r[1] in (1002, 1003)]
    assert got_frontier == ([(1003, 33)] if amount else [])
    got_term = _actions(res)["alpha"]["completion"]["terminal_at_ns"]
    assert got_term == completion
    assert _scoped(res, 24, 35) == (2, amount, 5, 0.5)
    mutated = deepcopy([int(pay["amount"]), int(got_term)])
    mutated[0] += 1
    diff = _first_diff(mutated, [amount, completion])
    assert diff
    _record(
        {
            "round": "AG513",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "initial_rate": "0.004", "revised_rate": revised_rate},
            "clock": {"initial_avail": 24, "revision_avail": 26, "revision_recv": 33},
            "currency": "minor_units_int",
            "got": {"amount": int(pay["amount"]), "revision": int(pay["revision"]), "terminal_at_ns": got_term, "mutation_diff": diff},
            "exp": {"amount": amount, "revision": 1, "terminal_at_ns": completion},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag513_h2_regression_restore_rounded_zero(request, cross: bool):
    root, plan = _funding_request(23, cross=cross, rate="0.004")
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, pkt) as owner:
        suffix, _ = _funding_request(35, cross=cross, rate="0.004")
        owner.append(suffix, expected_generation=0)
        assert _advance(owner) == [31]
        final = owner.result(finalize=True)
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        got_terms = [r["completion"]["terminal_at_ns"] for r in _actions(final).values()]
        assert got_terms == [24, 31]
    _record(
        {
            "round": "AG513",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cross": cross, "checkpoint_at": 23},
            "clock": {"checkpoint": 23, "payment": 24},
            "currency": "minor_units_int",
            "got": {"terminal_at_ns": got_terms},
            "exp": {"terminal_at_ns": [24, 31]},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag513_h3_guard_revise_paid_back_to_zero(request, cross: bool):
    res = _run(*_funding_request(35, cross=cross, rate="0.01", revised_rate="0.003"))
    pay, = res.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert (pay["amount"], pay["revision"]) == (0, 1)
    ops = res.financial_audit_page("account.operations", 0)["rows"]
    cfs = [int(r["count"]) for r in ops if r["kind"] == "SettledCashflow" and r["channel"] == "Funding"]
    assert cfs == [-1, 1]
    got_term = _actions(res)["alpha"]["completion"]["terminal_at_ns"]
    assert got_term == 33
    assert _scoped(res, 24, 35) == (2, 0, 5, 0.5)
    _record(
        {
            "round": "AG513",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"cross": cross, "initial_rate": "0.01", "revised_rate": "0.003"},
            "clock": {"initial_recv": 30, "revision_recv": 33},
            "currency": "minor_units_int",
            "got": {"payment_amount": int(pay["amount"]), "cashflows": cfs, "terminal_at_ns": got_term},
            "exp": {"payment_amount": 0, "cashflows": [-1, 1], "terminal_at_ns": 33},
        }
    )
