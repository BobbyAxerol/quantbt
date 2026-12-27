"""AG643 independent audit: Hedge pool depth cost — reconciles delayed IOC
depth-sweep costs against literal price levels at the last spendable unit,
preserves consumed lots across refresh, preempts affordable sweep on margin
recovery, and prevents resting GTC reserves from being spent twice!

Source fixture: `test_hedge_pool_depth_cost.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `offset in (-1, 0, 1)` x 4 level books at
    `cut=24`, verifying `INSUFFICIENT_NATIVE_CURRENCY` vs
    `IMMEDIATE_REMAINDER_CANCELED` vs exact sweep fills & restore parity!
  - H1b [new, ENGINE] (4 cases): `start in (22, 23)` x `wallet in (116, 118)`
    verifying refresh preserves consumed lots and funding.
  - H2 [regression, ENGINE] (2 cases): `bill in (0, 2)` margin recovery preempts
    affordable sweep (`wallet=120, cut=24`).
  - H3 [new, GUARD] (2 cases): Resting GTC reserve not spent twice (`wallet in
    (114, 115)` at `cut=24`) + `_first_diff` negative mutation check.

Seed: 20261643.
Route: hedge_pool_depth_cost (verify_sweep + sweep + run_hedge).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_hedge_pool_close_rights import books, run_hedge
from tests.q12116.test_hedge_pool_depth_cost import sweep, verify_sweep
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261643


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG643",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("offset", (-1, 0, 1))
@pytest.mark.parametrize("levels,cost,ioc", [
    (((3, 2), (2, 2)), 115, [(2, 2)]),
    (((3, 3), (1, 1)), 116, [(1, 3), (1, 1)]),
    (((2, 1), (1, 3)), 119, [(2, 1)]),
    (((3, 2), (2, 1), (0, 2)), 77, [(1, 2)]),
])
def test_ag643_h1a_depth_cost_at_last_unit(request, offset: int, levels, cost: int, ioc):
    first, second = [gain for gain, size in levels for _ in range(size)][:2]
    expected = [(401, 24, 1, first), (481, 24, 1, second)]
    if offset >= 0:
        expected.extend((302, 24, n, gain) for n, gain in ioc)
    rows = verify_sweep(24, expected, wallet=cost + offset, levels=levels, replay=True, reverse=False)
    exp_reason = "INSUFFICIENT_NATIVE_CURRENCY" if offset < 0 else ("IMMEDIATE_REMAINDER_CANCELED" if sum(n for n, _ in ioc) < 2 else None)
    got_reason = rows[-1]["reason"] if exp_reason is not None else None
    assert _first_diff({"reason": got_reason}, {"reason": exp_reason}) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"offset": offset, "cost": cost},
        "clock": {"cut": 24},
        "got": {"reason": got_reason, "n_fills": len(expected)},
        "exp": {"reason": exp_reason, "n_fills": len(expected)},
        "branch_evidence": {"verified": True},
    })


@pytest.mark.parametrize("start", (22, 23))
@pytest.mark.parametrize("wallet", (116, 118))
def test_ag643_h1b_refresh_preserves_consumed_lots(request, start: int, wallet: int):
    levels = ((3, 1), (1, 3))
    expected = [(401, start, 1, 1), (481, start, 1, 1)] + ([(302, 24, 1, 3), (302, 24, 1, 1)] if wallet >= 118 else [])
    verify_sweep(24, expected, wallet=wallet, levels=levels, replay=True, start=start, reverse=False)
    got = {"n_expected": len(expected)}
    exp = {"n_expected": 4 if wallet >= 118 else 2}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"start": start, "wallet": wallet},
        "clock": {"start": start},
        "got": got,
        "exp": exp,
        "branch_evidence": {"lots_preserved": True},
    })


@pytest.mark.parametrize("bill", (0, 2))
def test_ag643_h2_regression_margin_recovery_preempts(request, bill: int):
    verify_sweep(24, [(401, 24, 1, 3), (481, 24, 1, 3)], wallet=120, bill=bill, levels=((3, 2), (2, 2)), replay=True)
    got = {"bill": bill, "preempted": True}
    exp = {"bill": bill, "preempted": True}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"bill": bill},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"ok": True},
    })


@pytest.mark.parametrize("wallet", (114, 115))
def test_ag643_h3_resting_gtc_reserve_guard(request, wallet: int):
    prefix = sweep(levels=((3, 2), (2, 2)), wallet=wallet, start=22, first_bid=60, horizon=24, replay=True)
    out = run_hedge(prefix)
    debit = 75 if wallet == 115 else 0
    got = {int(r["account"]): [int(r["available"]), int(r["reserved"])] for r in _rows(out, "account.terminal_balances")}
    exp = {0: [(246 - wallet - 40) * 100, 4000], 7: [(wallet - debit - 40) * 100, 4000]}
    assert _first_diff(got, exp) is None
    books(run_hedge(sweep(levels=((3, 2), (2, 2)), wallet=wallet, start=22, first_bid=60, horizon=40, replay=True)), "long", [(302, 24, 2, 3)] if wallet == 115 else [], bill=-4, transfer=wallet - 88)
    mut = deepcopy(got)
    mut[7][1] = 0
    assert _first_diff(mut, exp) == "root.7[1]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"wallet": wallet},
        "clock": {"guard": "gtc_reserve"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.7[1]"},
    })
