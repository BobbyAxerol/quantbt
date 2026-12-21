"""AG464. Vary expiry receipts on either side of FX availability with fixed funding and horizons 29 and 35."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_physical_action_expiry_receipts import _expiry_only_request
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261464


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


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("expiry_receipt", [18, 28, 29, 30, 34])
@pytest.mark.parametrize("horizon", [29, 35])
def test_ag464_h1_expiry_receipt_shift_across_fx_t29(
    request, cross: bool, expiry_receipt: int, horizon: int
):
    req, plan = _expiry_only_request(horizon, cross=cross, expiry_receipt=expiry_receipt)
    result = _run(req, plan).with_action_fx_basis(req)
    alpha, beta = _actions(result).values()
    ready_at = max(29, expiry_receipt)
    alpha_done = horizon >= ready_at
    exp_term = ready_at if alpha_done else None
    exp_net = 135 if alpha_done else None
    exp_closed = (1 if alpha_done else 0) + (1 if horizon >= 33 else 0)

    got = {
        "alpha_terminal_at": alpha["completion"]["terminal_at_ns"],
        "alpha_net": alpha["reporting_net_count"],
        "alpha_funding": alpha["fx_basis_counts"]["funding_count"],
        "alpha_pending_empty": not alpha["completion"]["pending_obligation_ids"],
        "beta_terminal_at": beta["completion"]["terminal_at_ns"],
        "closed_count": int(_metrics(result)["closed_count"]),
    }
    exp = {
        "alpha_terminal_at": exp_term,
        "alpha_net": exp_net,
        "alpha_funding": -18,
        "alpha_pending_empty": alpha_done,
        "beta_terminal_at": 33 if horizon == 35 else None,
        "closed_count": exp_closed,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG464", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"cross": cross, "expiry_receipt": expiry_receipt, "horizon": horizon},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("horizon", [29, 35])
def test_ag464_h2_reg_unreceived_expiry_34_baseline(request, horizon: int):
    req, plan = _expiry_only_request(horizon, cross=True, expiry_receipt=34)
    result = _run(req, plan).with_action_fx_basis(req)
    alpha = _actions(result)["alpha"]
    assert alpha["completion"]["terminal_at_ns"] == (34 if horizon == 35 else None)
    assert alpha["reporting_net_count"] == (135 if horizon == 35 else None)
    _record({
        "round": "AG464", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"horizon": horizon},
    })


def test_ag464_h3_zero_inventory_never_fabricates_close(request):
    req, plan = _expiry_only_request(35, cross=False, has_position=False)
    result = _run(req, plan).with_action_fx_basis(req)
    alpha = _actions(result)["alpha"]
    assert alpha["completion"]["pending_obligation_ids"] == ["orders:no-received-monetary-exit"]
    assert _metrics(result)["closed_count"] == 1
    _record({
        "round": "AG464", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"has_position": False},
        "expected": "no_synthetic_exit",
    })
