"""AG386. Both expiry payments precede the two owners’ expiry receipts.\nCheck physical cash without exit orders and APF membership at three cutoffs."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_physical_action_expiry_admission import _all_expiry_request
from tests.q12116.test_physical_action_expiry_receipts import _expiry_only_request
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261386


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


def _shifted_request(horizon: int, cross: bool, alpha_rcpt: int):
    req, plan = _all_expiry_request(horizon, cross=cross)
    products = req.financial.product_bundle
    events = tuple(
        replace(r, received_at=alpha_rcpt) if r.event_id == 2003 else r
        for r in products.events
    )
    return replace(req, financial=replace(req.financial, product_bundle=replace(products, events=events))), plan


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("alpha_rcpt", [32, 34])
@pytest.mark.parametrize("horizon", [29, 33, 35])
def test_ag386_h1_expiry_receipt_shift_across_beta(
    request, cross: bool, alpha_rcpt: int, horizon: int
):
    req, plan = _shifted_request(horizon, cross, alpha_rcpt)
    res = _run(req, plan).with_action_fx_basis(req)
    assert res.native.order_execution.order_count == 0
    assert res.native.order_execution.original_fill_count == 0

    alpha_term = alpha_rcpt if horizon >= alpha_rcpt else None
    beta_term = 33 if horizon >= 33 else None
    exp_closed = int(alpha_term is not None) + int(beta_term is not None)
    exp_net = (135 if alpha_term is not None else 0) + (-96 if beta_term is not None else 0)
    claims = res.financial_audit_page("carry.products.claims", 0)["rows"]
    cash = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    actions = tuple(_actions(res).values())
    metrics = _metrics(res)

    got = {
        "claims": [[int(r["account"]), int(r["amount"]), int(r["remaining"])] for r in claims],
        "cash_avail": [int(r["available"]) for r in cash],
        "terminals": [a["completion"]["terminal_at_ns"] for a in actions],
        "closed_count": int(metrics["closed_count"]),
        "net_pnl": int(metrics["net_pnl"]),
    }
    exp = {
        "claims": [[0, 20, 0], [1, 5, 0]],
        "cash_avail": [1335, 0, 1104, 0],
        "terminals": [alpha_term, beta_term],
        "closed_count": exp_closed,
        "net_pnl": exp_net,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["closed_count"] += 1
    assert _first_diff(bad, exp) == "closed_count"

    _record(
        {
            "round": "AG386",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "alpha_rcpt": alpha_rcpt, "horizon": horizon},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("horizon", [29, 35])
def test_ag386_h2_reg_all_expiry_baseline(request, horizon: int):
    req, plan = _all_expiry_request(horizon, cross=True)
    res = _run(req, plan).with_action_fx_basis(req)
    metrics = _metrics(res)
    assert metrics["closed_count"] == (1 if horizon == 29 else 2)
    assert metrics["net_pnl"] == (135 if horizon == 29 else 39)
    _record(
        {
            "round": "AG386",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"horizon": horizon},
        }
    )


@pytest.mark.parametrize("with_command", [False, True])
def test_ag386_h3_missing_exit_ingress_rejected(request, with_command: bool):
    req, plan = _all_expiry_request(35, cross=False)
    fin = req.financial
    if with_command:
        seed, _ = _expiry_only_request(35, cross=False)
        fin = replace(fin, order_bundle=replace(fin.order_bundle, scheduled_commands=seed.financial.order_bundle.scheduled_commands))
    else:
        fin = replace(fin, product_bundle=replace(fin.product_bundle, events=tuple(r for r in fin.product_bundle.events if r.kind not in ("expiry", "payment"))))
    with pytest.raises(ValueError, match="recorded order exits or a dedicated linear expiry"):
        _run(replace(req, financial=fin), plan)
    _record(
        {
            "round": "AG386",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"with_command": with_command},
            "expected": "ValueError_missing_exit_ingress",
        }
    )
