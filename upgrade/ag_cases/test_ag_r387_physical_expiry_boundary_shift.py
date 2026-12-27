"""AG387. Alpha expiry at 32, 33 or 34 relative to beta at 33.\nCheck reporting PnL and the number of closed actions at each boundary."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_physical_action_expiry_receipts import _expiry_only_request
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261387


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
@pytest.mark.parametrize("alpha_rcpt", [32, 33, 34])
@pytest.mark.parametrize("horizon", [32, 33, 34])
def test_ag387_h1_alpha_expiry_receipt_around_beta_terminal(
    request, cross: bool, alpha_rcpt: int, horizon: int
):
    req, plan = _expiry_only_request(horizon, cross=cross, expiry_receipt=alpha_rcpt)
    res = _run(req, plan).with_action_fx_basis(req)
    alpha, beta = _actions(res).values()
    metrics = _metrics(res)

    exp_alpha_term = alpha_rcpt if horizon >= alpha_rcpt else None
    exp_beta_term = 33 if horizon >= 33 else None
    exp_closed = int(exp_alpha_term is not None) + int(exp_beta_term is not None)
    exp_alpha_pnl = 135 if exp_alpha_term is not None else None
    exp_beta_pnl = -96 if exp_beta_term is not None else None
    exp_net = (135 if exp_alpha_term is not None else 0) + (-96 if exp_beta_term is not None else 0)

    got = {
        "alpha_term": alpha["completion"]["terminal_at_ns"],
        "beta_term": beta["completion"]["terminal_at_ns"],
        "alpha_pnl": alpha["reporting_net_count"],
        "beta_pnl": beta["reporting_net_count"],
        "closed_count": int(metrics["closed_count"]),
        "net_pnl": int(metrics["net_pnl"]),
    }
    exp = {
        "alpha_term": exp_alpha_term,
        "beta_term": exp_beta_term,
        "alpha_pnl": exp_alpha_pnl,
        "beta_pnl": exp_beta_pnl,
        "closed_count": exp_closed,
        "net_pnl": exp_net,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["closed_count"] += 1
    assert _first_diff(bad, exp) == "closed_count"

    _record(
        {
            "round": "AG387",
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
def test_ag387_h2_reg_unreceived_expiry_baseline(request, horizon: int):
    req, plan = _expiry_only_request(horizon, cross=True, expiry_receipt=34)
    res = _run(req, plan).with_action_fx_basis(req)
    alpha = _actions(res)["alpha"]
    assert alpha["completion"]["terminal_at_ns"] == (34 if horizon == 35 else None)
    _record(
        {
            "round": "AG387",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"horizon": horizon},
        }
    )


@pytest.mark.parametrize("guard", ["no_position", "pending_receipt_33"])
def test_ag387_h3_open_action_guards(request, guard: str):
    if guard == "no_position":
        req, plan = _expiry_only_request(35, cross=False, has_position=False)
        res = _run(req, plan).with_action_fx_basis(req)
        assert _actions(res)["alpha"]["completion"]["pending_obligation_ids"] == ["orders:no-received-monetary-exit"]
        assert _metrics(res)["closed_count"] == 1
    else:
        req, plan = _expiry_only_request(33, cross=True, expiry_receipt=34)
        res = _run(req, plan).with_action_fx_basis(req)
        assert _actions(res)["alpha"]["completion"]["pending_obligation_ids"][0].startswith("client-receipt:")
    _record(
        {
            "round": "AG387",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": guard,
        }
    )
