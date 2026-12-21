"""AG485. Hedged physical expiry with delayed payment receipts and staged restore."""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_physical_action_durable_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _advance,
)
from tests.q12116.test_physical_action_expiry_admission import _all_expiry_request
from tests.q12116.test_physical_action_expiry_receipts import _expiry_only_request
from tests.q12116.test_physical_action_hedged_expiry import _prefix
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261485
_PAGES = (
    "account.operations",
    "account.cash_postings",
    "account.position_postings",
    "account.terminal_positions",
    "account.terminal_balances",
    "carry.products.claims",
)


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _prefix_delayed(horizon: int, *, cross: bool, delay_mode: str):
    req, plan = _prefix(horizon, cross=cross)
    if delay_mode == "baseline":
        return req, plan
    products = req.financial.product_bundle
    target_id = 2004 if delay_mode == "alpha_pay_31" else 2006
    new_recv = 31 if delay_mode == "alpha_pay_31" else 34
    events = tuple(
        replace(ev, received_at=new_recv) if ev.event_id == target_id else ev
        for ev in products.events
    )
    return replace(req, financial=replace(req.financial, product_bundle=replace(products, events=events))), plan


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("delay_mode", ["baseline", "alpha_pay_31", "beta_pay_34"])
@pytest.mark.parametrize("final_at", [29, 35])
def test_ag485_h1a_hedged_expiry_delayed_payment_receipt_reconnect(
    request, cross: bool, delay_mode: str, final_at: int
):
    horizons = (5, 10, 16, 19, 29, 35)
    prefixes = tuple(_prefix_delayed(h, cross=cross, delay_mode=delay_mode) for h in horizons if h <= final_at)
    root, plan = prefixes[0]
    requests = tuple(r for r, _ in prefixes)
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan)
    result = None
    for index, req in enumerate(requests):
        horizon = horizons[index]
        with owner:
            if index:
                clocks = (
                    tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
                    if horizon == 29 else ()
                )
                owner.append(req, financial_clocks=clocks, expected_generation=index - 1)
            _advance(owner)
            res = owner.result(finalize=horizon == final_at)
            if horizon < final_at:
                checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                direct = _run(req, plan).with_action_fx_basis(req)
                result = res.with_action_fx_basis(requests)
                for name in _PAGES:
                    assert result.financial_audit_page(name, 0)["rows"] == direct.financial_audit_page(name, 0)["rows"]
        if horizon < final_at:
            owner, caller = NativeFinancialStreamSessionV2.restore(
                root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(),
                caller_schema=CALLER_SCHEMA, execution_source="recorded_reports", outcome_plan=plan,
            )
            assert caller == CALLER_BYTES

    actions = tuple(_actions(result).values())
    alpha_ready = 31 if delay_mode == "alpha_pay_31" else 29
    beta_ready = 34 if delay_mode == "beta_pay_34" else 33
    exp_terms = [
        alpha_ready if final_at >= alpha_ready else None,
        beta_ready if final_at >= beta_ready else None,
    ]
    exp_nets = [
        135 if final_at >= alpha_ready else None,
        -106 if final_at >= beta_ready else None,
    ]
    got_terms = [r["completion"]["terminal_at_ns"] for r in actions]
    got_nets = [r["reporting_net_count"] for r in actions]
    m = _metrics(result)
    assert got_terms == exp_terms
    assert got_nets == exp_nets
    exp_closed = sum(1 for t in exp_terms if t is not None)
    assert int(m["closed_count"]) == exp_closed
    _record({
        "round": "AG485", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"cross": cross, "delay_mode": delay_mode, "final_at": final_at},
        "got": {
            "terminal_at_ns": got_terms,
            "reporting_net_count": got_nets,
            "closed_count": int(m["closed_count"]),
            "allocated_fee": m["allocated_fee"],
            "allocated_funding_cost": m["allocated_funding_cost"],
        },
        "exp": {"terminal_at_ns": exp_terms, "reporting_net_count": exp_nets, "closed_count": exp_closed},
    })


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
def test_ag485_h1b_zero_inventory_never_fabricates_close(request, cross: bool):
    req, plan = _expiry_only_request(35, cross=cross, has_position=False)
    result = _run(req, plan).with_action_fx_basis(req)
    alpha = _actions(result)["alpha"]
    pending = list(alpha["completion"]["pending_obligation_ids"])
    closed = int(_metrics(result)["closed_count"])
    assert pending == ["orders:no-received-monetary-exit"]
    assert closed == 1
    _record({
        "round": "AG485", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"cross": cross},
        "got": {"pending": pending, "closed_count": closed},
        "exp": {"pending": ["orders:no-received-monetary-exit"], "closed_count": 1},
    })


@pytest.mark.parametrize("final_at", [29, 35])
def test_ag485_h2_reg_opposite_expiry_baseline(request, final_at: int):
    req, plan = _all_expiry_request(final_at, cross=True)
    result = _run(req, plan).with_action_fx_basis(req)
    actions = tuple(_actions(result).values())
    got_terms = [r["completion"]["terminal_at_ns"] for r in actions]
    exp_terms = [29, 33 if final_at == 35 else None]
    assert got_terms == exp_terms
    _record({
        "round": "AG485", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"final_at": final_at},
        "got": {"terminal_at_ns": got_terms}, "exp": {"terminal_at_ns": exp_terms},
    })


@pytest.mark.parametrize("with_command", [False, True])
def test_ag485_h3_static_v6_requires_actual_exit_ingress(request, with_command: bool):
    req, plan = _all_expiry_request(35, cross=False)
    financial = req.financial
    if with_command:
        seed, _ = _expiry_only_request(35, cross=False)
        bundle = replace(financial.order_bundle, scheduled_commands=seed.financial.order_bundle.scheduled_commands)
        financial = replace(financial, order_bundle=bundle)
    else:
        products = financial.product_bundle
        financial = replace(financial, product_bundle=replace(products, events=tuple(r for r in products.events if r.kind not in ("expiry", "payment"))))
    with pytest.raises(ValueError, match="recorded order exits or a dedicated linear expiry") as exc:
        _run(replace(req, financial=financial), plan)
    _record({
        "round": "AG485", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"with_command": with_command},
        "got_error": f"{type(exc.value).__name__}: {exc.value}",
    })
