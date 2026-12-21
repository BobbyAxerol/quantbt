"""AG388. Vary correction receipt time with fixed execution FX.\nThe separate scope FX tests change a later quote after both settlements."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_physical_action_corrected_receipts import _corrected_request
from tests.q12116.test_physical_action_fx_receipts import _fx_inputs
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261388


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


def _shifted_fx_inputs(horizon: int, cross: bool, corr_rcpt: int):
    typed, plan = _corrected_request(horizon, cross=cross, correction_receipt=corr_rcpt)
    base, _ = _fx_inputs(horizon, cross=cross)
    # Copy updated correction receipt into recorded_reports while preserving FX structure.
    rcpts = {r.report_id: r.received_at for r in typed.financial.order_bundle.recorded_reports}
    old_bundle = base.financial.order_bundle
    new_reports = tuple(
        replace(r, received_at=rcpts.get(r.report_id, r.received_at))
        for r in old_bundle.recorded_reports
    )
    new_fin = replace(base.financial, order_bundle=replace(old_bundle, recorded_reports=new_reports))
    req = FinancialExecutionRequestV1(financial=new_fin)
    return replace(req, handshake=base.handshake), plan


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("corr_rcpt", [32, 33, 34])
@pytest.mark.parametrize("horizon", [33, 35])
def test_ag388_h1_correction_receipt_across_beta_and_fx_isolation(
    request, cross: bool, corr_rcpt: int, horizon: int
):
    req, plan = _shifted_fx_inputs(horizon, cross, corr_rcpt)
    res = _run(req, plan).with_action_fx_basis(req)
    alpha, beta = _actions(res).values()
    metrics = _metrics(res)
    exp_alpha_term = corr_rcpt if horizon >= corr_rcpt else None
    exp_beta_term = 33 if horizon >= 33 else None
    exp_closed = int(exp_alpha_term is not None) + int(exp_beta_term is not None)
    exp_net = (75 if exp_alpha_term is not None else 0) + (-96 if exp_beta_term is not None else 0)
    balances = res.financial_audit_page("account.terminal_balances", 0)["rows"]

    got = {
        "alpha_term": alpha["completion"]["terminal_at_ns"],
        "beta_term": beta["completion"]["terminal_at_ns"],
        "fee_counts": [alpha["fx_basis_counts"]["fee_count"], beta["fx_basis_counts"]["fee_count"]],
        "closed_count": int(metrics["closed_count"]),
        "net_pnl": int(metrics["net_pnl"]),
        "balances": [[int(r["account"]), int(r["currency"]), int(r["available"])] for r in balances],
    }
    exp = {
        "alpha_term": exp_alpha_term,
        "beta_term": exp_beta_term,
        "fee_counts": [7, 7],
        "closed_count": exp_closed,
        "net_pnl": exp_net,
        "balances": [[0, 0, 375], [0, 1, 0], [1, 0, 204], [1, 1, 0]],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fee_counts"][0] += 1
    assert _first_diff(bad, exp) == "fee_counts"

    _record(
        {
            "round": "AG388",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "corr_rcpt": corr_rcpt, "horizon": horizon},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("horizon", [32, 35])
def test_ag388_h2_reg_corrected_fx_baseline(request, horizon: int):
    req, plan = _fx_inputs(horizon, cross=True)
    res = _run(req, plan).with_action_fx_basis(req)
    metrics = _metrics(res)
    assert metrics["closed_count"] == (1 if horizon == 32 else 2)
    assert metrics["net_pnl"] == (75 if horizon == 32 else -21)
    _record(
        {
            "round": "AG388",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"horizon": horizon},
        }
    )


@pytest.mark.parametrize("guard", ["missing_fx_basis", "stale_scope_fx"])
def test_ag388_h3_fx_basis_guards(request, guard: str):
    if guard == "missing_fx_basis":
        req, plan = _fx_inputs(35, cross=False)
        res = _run(req, plan)
        assert res.closed_outcomes()["closed_action"]["status"] == "unavailable"
    else:
        req, plan = _fx_inputs(35, cross=False, opening_fx_age=20)
        res = _run(req, plan).with_action_fx_basis(req)
        assert res.closed_outcomes(start_ns=22, end_ns=35)["closed_action"]["status"] == "unavailable"
    _record(
        {
            "round": "AG388",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": guard,
        }
    )
