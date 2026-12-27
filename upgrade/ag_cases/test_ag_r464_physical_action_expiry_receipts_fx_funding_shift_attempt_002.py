"""AG464 second submission. Separate correction receipt, expiry receipt and FX completion."""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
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


def _req_with_corr_receipt(horizon: int, *, cross: bool, expiry_receipt: int, corr_receipt: int):
    req, plan = _expiry_only_request(horizon, cross=cross, expiry_receipt=expiry_receipt)
    carry = req.financial.carry_bundle
    events = tuple(
        replace(ev, received_at=corr_receipt) if ev.event_id == 1005 else ev
        for ev in carry.events
    )
    return replace(req, financial=replace(req.financial, carry_bundle=replace(carry, events=events))), plan


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("expiry_receipt", [18, 30])
@pytest.mark.parametrize("corr_receipt", [28, 29, 30])
@pytest.mark.parametrize("horizon", [28, 29, 30, 35])
def test_ag464_h1_funding_correction_receipt_shift_vs_expiry_and_fx(
    request, cross: bool, expiry_receipt: int, corr_receipt: int, horizon: int
):
    req, plan = _req_with_corr_receipt(
        horizon, cross=cross, expiry_receipt=expiry_receipt, corr_receipt=corr_receipt
    )
    base_result = _run(req, plan)
    reader_result = base_result.with_action_fx_basis(req)
    alpha, beta = _actions(reader_result).values()
    term_rows = base_result.financial_audit_page("account.terminal_balances", 0)["rows"]
    ledger_avail = [int(r["available"]) for r in term_rows]

    # Exact availability clocks:
    # - funding_correction (1005) has available_at=10 (fixed), received_at=corr_receipt.
    # - expiry (2003) has received_at=expiry_receipt.
    # - FX (1006, 1:1) arrives at t=26 (available_at=26, received_at=26); FX conversion 50 is at t=23 (avail=23);
    #   expiry payment 2004 is at t=19 (received=21); FX (1004) received=24; alpha completes at max(29, expiry_receipt, corr_receipt?)
    # Record BOTH reader completion and ledger balances separately to catch any receipt-shift gap!
    fx_ready_at = max(29, expiry_receipt)
    alpha_term = alpha["completion"]["terminal_at_ns"]
    alpha_net = alpha["reporting_net_count"]
    alpha_funding = alpha["fx_basis_counts"]["funding_count"]
    alpha_pending = list(alpha["completion"]["pending_obligation_ids"])

    # Ledger always has correction applied at available_at=10 (so identical across corr_receipt for horizon >= 28).
    assert ledger_avail == [1335, 0, 1104, 0]
    assert alpha_funding == -18

    # Reader tracks FX (t=29), expiry_receipt, AND funding_correction.received_at (corr_receipt)!
    ready_at = max(29, expiry_receipt, corr_receipt)
    done = horizon >= ready_at
    assert bool(alpha_term is not None) == done
    if done:
        assert alpha_term == ready_at
        assert alpha_net == 135
        assert not alpha_pending
    else:
        assert alpha_net is None
        assert alpha_pending

    _record({
        "round": "AG464",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {
            "cross": cross,
            "expiry_receipt": expiry_receipt,
            "corr_receipt": corr_receipt,
            "horizon": horizon,
            "corr_available_at": 10,
        },
        "got": {
            "ledger_avail": ledger_avail,
            "alpha_terminal_at": alpha_term,
            "alpha_net": alpha_net,
            "alpha_funding": alpha_funding,
            "alpha_pending": alpha_pending,
            "beta_terminal_at": beta["completion"]["terminal_at_ns"],
            "closed_count": int(_metrics(reader_result)["closed_count"]),
        },
    })


@pytest.mark.parametrize("horizon", [29, 35])
def test_ag464_h2_reg_unreceived_expiry_34_baseline(request, horizon: int):
    req, plan = _expiry_only_request(horizon, cross=True, expiry_receipt=34)
    result = _run(req, plan).with_action_fx_basis(req)
    alpha = _actions(result)["alpha"]
    assert alpha["completion"]["terminal_at_ns"] == (34 if horizon == 35 else None)
    assert alpha["reporting_net_count"] == (135 if horizon == 35 else None)
    _record({
        "round": "AG464",
        "test_id": request.node.nodeid,
        "kind": "regression",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"horizon": horizon},
    })


def test_ag464_h3a_zero_inventory_never_fabricates_close(request):
    req, plan = _expiry_only_request(35, cross=False, has_position=False)
    result = _run(req, plan).with_action_fx_basis(req)
    alpha = _actions(result)["alpha"]
    assert alpha["completion"]["pending_obligation_ids"] == ["orders:no-received-monetary-exit"]
    assert _metrics(result)["closed_count"] == 1
    _record({
        "round": "AG464",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "GUARD",
        "seed": SEED,
        "params": {"guard": "zero_inventory"},
        "expected": "no_synthetic_exit",
    })


def test_ag464_h3b_corr_receipt_before_available_guard(request):
    req, plan = _req_with_corr_receipt(35, cross=True, expiry_receipt=18, corr_receipt=9)
    with pytest.raises(ValueError, match="existing carry times must be ordered") as exc:
        _run(req, plan)
    _record({
        "round": "AG464",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "GUARD",
        "seed": SEED,
        "params": {"guard": "corr_receipt_before_available"},
        "got_error": f"{type(exc.value).__name__}: {exc.value}",
    })


def test_ag464_h3c_inverse_future_product_guard(request):
    req, _ = _expiry_only_request(35, cross=False)
    products = req.financial.product_bundle
    definition = products.events[0]
    component = replace(
        req.financial,
        product_bundle=replace(
            products,
            events=(
                replace(definition, profile=replace(definition.profile, kind="inverse_future")),
                *products.events[1:],
            ),
        ),
    )
    with pytest.raises(ValueError, match="ordinary linear futures expiry and payment") as exc:
        FinancialExecutionRequestV1(financial=component)
    _record({
        "round": "AG464",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "GUARD",
        "seed": SEED,
        "params": {"guard": "inverse_future"},
        "got_error": f"{type(exc.value).__name__}: {exc.value}",
    })
