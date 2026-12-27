"""AG435. Reconcile four filled lots across an amendment group and vary
the receipt order of older reports, including cold restore."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.orders_q12108.test_public_recorded_reports import endpoint
from tests.q12116.test_group_amend_reconciliation import check, resume, tape

SEED = 20261435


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


@pytest.mark.parametrize("first", [1, 2, 3])
@pytest.mark.parametrize("terminal", [False, True])
@pytest.mark.parametrize("older,received", [(12, 33), (45, 26)])
@pytest.mark.parametrize("mode", ["direct", "restore"])
def test_ag435_h1_last4_rev3_reconciliation_and_restore(
    request, first: int, terminal: bool, older: int, received: int, mode: str
):
    cfg = dict(first=first, last=4, third=True, terminal=terminal, extra=False, older=older, received=received)
    full = tape(cut=60, **cfg)
    out = endpoint("audit").simulate(financial_request=full) if mode == "direct" else resume(tape(cut=24, **cfg), full)
    check(out, first, 4, True, terminal, False, received)

    paid = 99 * first + 89 * (4 - first) + 1
    held = 0 if terminal else 96
    avail = 10000 - paid - held
    got = {
        "cash": [int(x) for x in balances(out)[0, 0][:2]],
        "lots": int(balances(out)[0, 1][0]),
        "nav": int(out.nav),
        "correction_count": int(out.native.order_execution.correction_count),
    }
    exp = {
        "cash": [avail, held],
        "lots": 4,
        "nav": avail + held + 400,
        "correction_count": 1,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cash"][0] -= 96
    bad["cash"][1] += 96
    assert bad["nav"] == exp["nav"]
    assert _first_diff(bad, exp) == "cash"

    _record(
        {
            "round": "AG435",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"first": first, "last": 4, "third": True, "terminal": terminal, "older": older, "received": received, "mode": mode},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("terminal", [False, True])
def test_ag435_h2_reg_first2_last3_rev2_baseline(request, terminal: bool):
    full = tape(cut=60, first=2, last=3, third=False, terminal=terminal, extra=False, older=12, received=33)
    out = endpoint("audit").simulate(financial_request=full)
    check(out, 2, 3, False, terminal, False, 33)
    _record(
        {
            "round": "AG435",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"terminal": terminal},
        }
    )


@pytest.mark.parametrize("terminal", [False, True])
def test_ag435_h3_wrong_last_member_revision_atomic_reject(request, terminal: bool):
    params = dict(first=2, last=4, third=True, terminal=terminal, wrong=True, extra=False)
    before = endpoint("audit").simulate(financial_request=tape(cut=24, **params))
    full = tape(cut=60, **params)
    with pytest.raises(ValueError, match="invalid order lifecycle transition") as err:
        endpoint("audit").simulate(financial_request=full)
    partial = err.value.quantbt_financial_partial
    assert partial.order_execution.correction_count == 0
    assert partial.order_execution.report_fee_counts.tolist() == [2, 1]
    assert partial.balance_counts.tolist() == before.native.balance_counts.tolist()
    _record(
        {
            "round": "AG435",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"terminal": terminal, "wrong": True},
            "expected": "ValueError:invalid order lifecycle transition",
            "partial_correction_count": int(partial.order_execution.correction_count),
            "partial_fee_counts": partial.order_execution.report_fee_counts.tolist(),
        }
    )


@pytest.mark.parametrize("received", [26, 33])
@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("terminal", [False, True])
@pytest.mark.parametrize("mode", ["direct", "restore"])
def test_ag435_h4_exact_1ns_receipt_boundary_keeps_paid(
    request, received: int, delta: int, terminal: bool, mode: str
):
    older = received + delta
    cfg = dict(first=2, last=4, third=True, terminal=terminal, extra=False, older=older, received=received)
    full = tape(cut=60, **cfg)
    out = endpoint("audit").simulate(financial_request=full) if mode == "direct" else resume(tape(cut=24, **cfg), full)
    check(out, 2, 4, True, terminal, False, received)

    paid = 99 * 2 + 89 * 2 + 1  # 377 unchanged across -1/0/+1 ns around group receipt
    held = 0 if terminal else 96
    avail = 10000 - paid - held
    got = {
        "cash": [int(x) for x in balances(out)[0, 0][:2]],
        "paid": paid,
        "lots": int(balances(out)[0, 1][0]),
        "nav": int(out.nav),
        "older": older,
        "received": received,
    }
    exp = {
        "cash": [avail, held],
        "paid": 377,
        "lots": 4,
        "nav": avail + held + 400,
        "older": older,
        "received": received,
    }
    assert _first_diff(got, exp) is None

    _record(
        {
            "round": "AG435",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "BOUNDARY",
            "seed": SEED,
            "params": {"older": older, "received": received, "delta": delta, "terminal": terminal, "mode": mode},
            "got": got,
            "exp": exp,
        }
    )
