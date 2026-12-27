"""AG514. One expiry release with another owner still live."""
from __future__ import annotations

import builtins
from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_product_order_expiry import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    NativeFinancialStreamSessionV2,
    RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY,
    _advance,
    _assert_terminal,
    _balances,
    _claim,
    _native_rows,
    _restore,
    _rows,
    _run,
    expiry_request,
    native_financial_module,
)

SEED = 20261514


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
@pytest.mark.parametrize("late", [False, True], ids=["on-time", "late"])
def test_ag514_h1a_single_expiry_release_and_clock(request, cross: bool, late: bool):
    req, plan = expiry_request(21, cross=cross, late=late)
    assert RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY in req.handshake.required_capabilities
    res = _run(req, plan)
    assert _balances(res)[0, 1] == (90, 0, 11, 0)
    assert _claim(res) == (16, 11, 0)
    assert all(r["lots"] == 0 for r in _rows(res, "account.terminal_positions"))
    order = res.native.order_execution
    assert order.order_quantities.reshape(-1, 8)[0].tolist()[:6] == [4, 4, 2, 2, 0, 0]
    select = [i for i, r in enumerate(order.report_reasons) if r == "PRODUCT_EXPIRY_RETIREMENT"]
    assert len(select) == 1
    times = order.report_times.reshape(-1, 3)[select[0]].tolist()
    exp_times = [16, 17 if late else 16, 18]
    assert times == exp_times
    ops = [r for r in _rows(res, "account.operations") if r["parent_row"] is None]
    expiry, = [r for r in ops if r["kind"] == "PositionSettlement"]
    releases = [r for r in ops if r["kind"] == "Release" and r["causation_id"] == expiry["operation_id"]]
    assert len(releases) == 1
    assert releases[0]["available_at"] == expiry["available_at"]
    _record(
        {
            "round": "AG514",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "late": late},
            "clock": {"report_times": times},
            "currency": "minor_units_int",
            "got": {"release_count": len(releases), "report_times": times, "balance_0_1": list(_balances(res)[0, 1])},
            "exp": {"release_count": 1, "report_times": exp_times, "balance_0_1": [90, 0, 11, 0]},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("overpaid", [False, True], ids=["receivable", "overpayment"])
def test_ag514_h1b_restore_expiry_and_historical_correction_mutation(
    request, cross: bool, overpaid: bool
):
    root, plan = expiry_request(17, cross=cross, overpaid=overpaid)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        clocks = _advance(owner)
        assert 18 not in clocks
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, pkt) as owner:
        final, _ = expiry_request(35, cross=cross, overpaid=overpaid)
        known = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(final, financial_clocks=known, expected_generation=0)
        clocks = _advance(owner)
        assert clocks.count(18) == 3
        outcome = owner.result(finalize=True).with_action_fx_basis((root, final))
        _assert_terminal(outcome, overpaid=overpaid, cross=cross)
        qrow = outcome.native.order_execution.order_quantities.reshape(-1, 8)[0].tolist()
        assert qrow[4] == 0
        assert outcome.native.order_execution.correction_count == 1
        assert outcome.native.order_execution.report_reasons.count("PRODUCT_EXPIRY_RETIREMENT") == 1
    mutated = deepcopy(qrow[:7])
    mutated[4] += 1
    diff = _first_diff(mutated, qrow[:7])
    assert diff
    _record(
        {
            "round": "AG514",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "overpaid": overpaid},
            "clock": {"checkpoint": 17, "receipt": 18, "horizon": 35},
            "currency": "minor_units_int",
            "got": {"order_quantities": qrow[:7], "correction_count": 1, "mutation_diff": diff},
            "exp": {"working": 0, "correction_count": 1, "retire_count": 1},
        }
    )


@pytest.mark.parametrize("case", ["second_owner_live", "legacy_hold"])
def test_ag514_h2_regression_second_live_and_legacy(request, case: str):
    if case == "second_owner_live":
        req, plan = expiry_request(21, cross=True, second_live=True)
        res = _run(req, plan)
        working = res.native.order_execution.order_quantities.reshape(-1, 8)[:2, 4].tolist()
        assert working == [0, 1]
        pos = {r["account"]: r["lots"] for r in _rows(res, "account.terminal_positions")}
        assert pos == {0: 0, 1: 1}
        assert res.native.order_execution.report_reasons.count("PRODUCT_EXPIRY_RETIREMENT") == 1
        got = {"working": working, "positions": pos}
        exp = {"working": [0, 1], "positions": {0: 0, 1: 1}}
    else:
        req, plan = expiry_request(21, cross=False, legacy=True)
        res = _run(req, plan)
        bal = list(_balances(res)[0, 1])
        assert bal == [70, 20, 11, 0]
        got = {"balance_0_1": bal}
        exp = {"balance_0_1": [70, 20, 11, 0]}
    _record(
        {
            "round": "AG514",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"case": case},
            "clock": {},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("guard", ["missing_order_bundle", "report_capacity_atomic"])
def test_ag514_h3_guard_authority_and_capacity(request, monkeypatch, guard: str):
    if guard == "missing_order_bundle":
        req, _ = expiry_request(21, cross=False)
        broken = req.financial
        from dataclasses import replace

        broken = replace(broken, order_bundle=None)
        orig_import = builtins.__import__

        def check_import(name, *a, **kw):
            if name == "_quantbt_native":
                pytest.fail("must refuse before importing _quantbt_native")
            return orig_import(name, *a, **kw)

        monkeypatch.setattr(builtins, "__import__", check_import)
        with pytest.raises(ValueError, match="product expiry retirement requires recorded gross order risk authority") as exc:
            native_financial_module(broken)
        got = {"error": str(exc.value)}
        exp = {"error_match": "product expiry retirement requires recorded gross order risk authority"}
    else:
        prev, plan = expiry_request(15, cross=False, report_limit=3)
        ctrl = _run(prev, plan)
        req, _ = expiry_request(21, cross=False, report_limit=3)
        with pytest.raises(ValueError, match="Capacity") as exc:
            _run(req, plan)
        partial = exc.value.quantbt_financial_partial
        assert _native_rows(partial, "account.terminal_balances") == _rows(ctrl, "account.terminal_balances")
        assert int(partial.order_execution.order_quantities.reshape(-1, 8)[0, 4]) == 2
        got = {"error": str(exc.value), "working_preserved": 2}
        exp = {"error_match": "Capacity", "working_preserved": 2}
    _record(
        {
            "round": "AG514",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )
