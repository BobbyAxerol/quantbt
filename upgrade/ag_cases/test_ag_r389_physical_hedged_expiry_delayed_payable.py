"""AG389. A payable of five settles before receipt at 23 or 34.\nEight crossed and isolated cases compare warm and restored journals."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_physical_action_hedged_expiry import _prefix
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261389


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


def _delayed_prefix(horizon: int, cross: bool, pay_rcpt: int):
    req, plan = _prefix(horizon, cross=cross)
    products = req.financial.product_bundle
    events = tuple(
        replace(r, received_at=pay_rcpt) if r.event_id == 2006 else r
        for r in products.events
    )
    return replace(req, financial=replace(req.financial, product_bundle=replace(products, events=events))), plan


def _run_restored(cross: bool, final_at: int, pay_rcpt: int):
    horizons = tuple(h for h in (5, 10, 16, 19, 29, 35) if h <= final_at)
    prefixes = tuple(_delayed_prefix(h, cross, pay_rcpt) for h in horizons)
    root, plan = prefixes[0]
    reqs = tuple(r for r, _ in prefixes)
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan)
    for idx, req in enumerate(reqs):
        h = horizons[idx]
        with owner:
            if idx:
                clocks = (
                    tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
                    if h == 29 else ()
                )
                owner.append(req, financial_clocks=clocks, expected_generation=idx - 1)
            _advance(owner)
            res = owner.result(finalize=h == final_at)
            if h < final_at:
                ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                direct = _run(req, plan).with_action_fx_basis(req)
                res = res.with_action_fx_basis(reqs)
                return res, direct
        owner, caller = NativeFinancialStreamSessionV2.restore(
            root, ckpt, expected_sha256=sha256(ckpt).hexdigest(),
            caller_schema=CALLER_SCHEMA, execution_source="recorded_reports", outcome_plan=plan,
        )
        assert caller == CALLER_BYTES
    raise AssertionError("unreachable")


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("pay_rcpt", [23, 34])
@pytest.mark.parametrize("final_at", [29, 35])
def test_ag389_h1_delayed_payable_receipt_through_restore(
    request, cross: bool, pay_rcpt: int, final_at: int
):
    res, direct = _run_restored(cross, final_at, pay_rcpt)
    for page in ("account.operations", "account.cash_postings", "account.position_postings",
                 "account.terminal_positions", "account.terminal_balances", "carry.products.claims"):
        assert res.financial_audit_page(page, 0)["rows"] == direct.financial_audit_page(page, 0)["rows"]

    claims = res.financial_audit_page("carry.products.claims", 0)["rows"]
    pos_lots = [int(r["lots"]) for r in res.financial_audit_page("account.terminal_positions", 0)["rows"]]
    alpha, beta = _actions(res).values()
    metrics = _metrics(res)
    exp_beta_term = (34 if pay_rcpt == 34 else 33) if final_at == 35 else None

    got = {
        "claims": [[int(r["account"]), int(r["amount"]), int(r["remaining"])] for r in claims],
        "all_pos_flat": all(x == 0 for x in pos_lots),
        "alpha_term": alpha["completion"]["terminal_at_ns"],
        "beta_term": beta["completion"]["terminal_at_ns"],
        "closed_count": int(metrics["closed_count"]),
        "net_pnl": int(metrics["net_pnl"]),
    }
    exp = {
        "claims": [[0, 20, 0], [1, -5, 0]],
        "all_pos_flat": True,
        "alpha_term": 29,
        "beta_term": exp_beta_term,
        "closed_count": 1 if final_at == 29 else 2,
        "net_pnl": 135 if final_at == 29 else 29,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["net_pnl"] += 1
    assert _first_diff(bad, exp) == "net_pnl"

    _record(
        {
            "round": "AG389",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "pay_rcpt": pay_rcpt, "final_at": final_at},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("final_at", [29, 35])
def test_ag389_h2_reg_hedged_expiry_baseline(request, final_at: int):
    res, _ = _run_restored(True, final_at, 23)
    metrics = _metrics(res)
    assert metrics["closed_count"] == (1 if final_at == 29 else 2)
    assert metrics["net_pnl"] == (135 if final_at == 29 else 29)
    _record(
        {
            "round": "AG389",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"final_at": final_at},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag389_h3_delayed_payable_leaves_zero_remaining_claims_and_lots(request, cross: bool):
    res, _ = _run_restored(cross, 35, 34)
    claims = res.financial_audit_page("carry.products.claims", 0)["rows"]
    assert all(r["remaining"] == 0 for r in claims)
    assert all(r["lots"] == 0 for r in res.financial_audit_page("account.terminal_positions", 0)["rows"])
    _record(
        {
            "round": "AG389",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"cross": cross},
            "expected": "zero_remaining_claims_and_flat_positions",
        }
    )
