"""AG521. Check shared capital after a partial order shrinks before the third owner places."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2 as Stream
from tests.q12116.test_shared_capital_pressure import (
    _advance,
    check_book,
    fills,
    reserved_after,
    rows,
    scenario,
    wallets,
)

SEED = 20261521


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


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("total", [3, 4])
def test_ag521_h1a_shrink_to_exact_filled_vs_leave_one(
    request, side: int, gap: int, total: int
):
    # When total=4: A keeps 1 working lot -> reserve at t=8 is block*5; threshold cash = 210 (long) / 211 (short).
    # When total=3: A shrinks to exact filled (3) -> A terminates at t=8 releasing 1 more lot + fee!
    # C adds 2 at IM 200 + paid fee 3 + fee witnesses for pending (0 or 1), 4, 2!
    # Option A: keep total lots across A+B+C constant at 10 (total=4, third=2 vs total=3, third=3)
    # so B is ALWAYS accepted at t=1 (above 189 long / 198 short) and ONLY C flips at gap in (-1, 0, 1).
    # Exact B+C acceptance threshold (IM=200 + paid_fee=3 + per-order rounded fee witness):
    # - total=4, third=2: long pending=(1+4+2)=7 -> 210; short pending=(1+5+2)=8 -> 211.
    # - total=3, third=3: long pending=(0+4+3)=7 -> 210; short pending=(0+5+4)=9 -> 212.
    block = 1 if side > 0 else 2
    a_rem = total - 3
    third = 6 - total
    if total == 4:
        base_cash = 210 if side > 0 else 211
    else:
        base_cash = 210 if side > 0 else 212
    cash = base_cash + gap
    out = scenario(side, cash, total=total, third=third, depth=4).simulate()
    c = third if gap >= 0 else 0
    entries = [(10, 3)] + ([(10, 1)] if a_rem else []) + [(20, 4)] + ([(40, c)] if c else [])
    # Independent MM check before forced close:
    # total_lots = total + 4 + c, entry_fees = total_lots, bill = total_lots (funding debit),
    # unrealized_pnl = -20 * total_lots, NAV = cash - 2 * total_lots - 20 * total_lots.
    total_lots = total + 4 + c
    end_gross = (100 - 20 * side) * total_lots
    nav_before_close = cash - 2 * total_lots - 20 * total_lots
    closed = 4 if nav_before_close * 20 < end_gross else 0
    check_book(out, side, cash, entries, (total, 4, c), closed)
    got_res = [reserved_after(out, t) for t in (3, 6, 8, 11, 12)]
    exp_res = [block * n for n in (9, 6, a_rem + 4, a_rem + 4 + c, 0)]
    assert got_res == exp_res
    amend_recs = [(r.report.kind, int(r.report.working)) for r in out.receipts if r.order_id == 10 and r.report.economic_at == 8]
    assert amend_recs == [("Amended", a_rem)]
    got_c_filled = sum(abs(int(f.signed_lots)) for f in fills(out) if f.order_id == 40)
    got_closed = sum(abs(int(f.signed_lots)) for f in fills(out) if f.order_id == 50)
    _record(
        {
            "round": "AG521",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "gap": gap, "total": total, "third": third, "cash": cash},
            "clock": {"effect": 8, "receipt": 11, "fill2": 12, "close": 22},
            "currency": "minor_units_int",
            "got": {
                "reserved_trace": got_res,
                "c_filled": got_c_filled,
                "closed": got_closed,
                "amend_receipt": [list(x) for x in amend_recs],
            },
            "exp": {"reserved_trace": exp_res, "c_filled": c, "closed": closed},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("depth", [1, 4])
def test_ag521_h1b_restore_and_post_cutoff_depth_divergence(request, side: int, depth: int):
    plan_1 = scenario(side, 214, depth=1)
    plan_4 = scenario(side, 214, depth=4)
    assert plan_1.financial_request != plan_4.financial_request
    plan = plan_1 if depth == 1 else plan_4
    req = plan.financial_request
    out = plan.simulate()
    with Stream(req) as session:
        while (view := session.advance_orders()) is not None:
            session.submit_orders(())
            if view.received_at == 15:
                pkt = session.checkpoint(caller_schema="qbt.ag521.v1", caller_state=b"cut15")
                break
    cold, st = Stream.restore(req, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema="qbt.ag521.v1")
    with cold:
        assert st == b"cut15"
        _advance(cold)
        res = cold.result(finalize=True)
    after = plan.reconcile(res, expected_plan_identity=plan.identity)
    assert wallets(after) == wallets(out)
    got_fill_count = len(fills(after))
    got_closed = abs(fills(after)[-1].signed_lots)
    assert got_closed == depth
    mutated = deepcopy([got_fill_count, got_closed])
    mutated[1] += 1
    diff = _first_diff(mutated, [got_fill_count, got_closed])
    assert diff
    _record(
        {
            "round": "AG521",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "depth": depth},
            "clock": {"cut": 15, "depth_event": 22},
            "currency": "minor_units_int",
            "got": {"fill_count": got_fill_count, "closed_lots": got_closed, "post_cut_inputs_differ": True, "mutation_diff": diff},
            "exp": {"closed_lots": depth},
        }
    )


@pytest.mark.parametrize("cancel_at", [17, 19])
def test_ag521_h2_regression_cancel_uniqueness(request, cancel_at: int):
    out = scenario(1, 227, total=6, third=6, second_depth=6, cancel_at=cancel_at, fix=12).simulate()
    cancels = [int(r.report.economic_at) for r in out.receipts if r.report.kind == "Canceled"]
    assert cancels == [cancel_at + 2]
    closed = 4 if cancel_at == 17 else 0
    check_book(out, 1, 227, [(10, 3), (20, 4), (10, 2)], (3, 0, 0), closed, reserve=0)
    _record(
        {
            "round": "AG521",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cancel_at": cancel_at},
            "clock": {"cancel_effect": cancel_at + 2},
            "currency": "minor_units_int",
            "got": {"cancel_clocks": cancels, "closed": closed},
            "exp": {"cancel_clocks": [cancel_at + 2], "closed": closed},
        }
    )


@pytest.mark.parametrize("guard", ["c_rejected_gap_minus1", "amend_total_15_rejected"])
def test_ag521_h3_guard_explicit_rejects(request, guard: str):
    if guard == "c_rejected_gap_minus1":
        out = scenario(1, 209, depth=4).simulate()
        rej = [(int(r.order_id), r.report.kind) for r in out.receipts if r.report.kind == "Rejected"]
        assert rej == [(40, "Rejected")]
    else:
        out = scenario(1, 228, total=15, third=6, second_depth=6, credit=False, fix=12).simulate()
        rej = [(int(r.order_id), r.report.kind) for r in out.receipts if r.report.kind == "Rejected"]
        assert rej == [(10, "Rejected"), (40, "Rejected")]
    _record(
        {
            "round": "AG521",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"rejected": [list(x) for x in rej]},
            "exp": {"rejected_count": len(rej)},
        }
    )
