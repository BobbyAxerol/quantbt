"""AG335 independent audit: Physical action hedged expiry — opposite unequal
physical positions (`+4` vs `-1`), funding passing through expiry before
settlement FX arrives, across up to 6 horizons with detached `NativeFinancialStreamSessionV2.restore`
checkpoints (`5, 10, 16, 19, 29, 35`), shifting settlement FX rate `op.price`
independently per side (`op 50` long `3->4`, `op 51` short `1->2`), checking
claims, payable, cash, reporting net counts, metrics, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (12 cases): cross in (False, True), final_at in (29, 35),
    fx_pair in (("4", "1"), ("3", "2"), ("4", "2")).
    Verifies exact audit page parity with direct run, terminal clocks,
    `reporting_net_counts`, `cash_a0`, `cash_a1`, `net_pnl`, and single-field
    mutation on real `got`.
  - H2 [regression, ENGINE] (2 cases): `test_opposite_physical_expiry_restores_payable_and_actual_fx`
    baseline (`cross in (False, True)`, `final_at=35`, `("3", "1")`).
  - H3 [new, GUARD] (2 cases): corrupted checkpoint SHA-256 rejected on
    `NativeFinancialStreamSessionV2.restore` (`cross in (False, True)`).
  - H3b [new, GUARD] (2 cases): overspend settlement FX outflow (`-95 -> -100`
    exceeding spendable `95` on op 51) rejected with `InsufficientSpendable`.

Seed: 20261335.
Route: native Q121 NativeFinancialStreamSessionV2.
"""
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
from tests.q12116.test_physical_action_hedged_expiry import _claims, _prefix, _risk
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run

SEED = 20261335


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in (
        "closed_count",
        "net_pnl",
        "reporting_net_counts",
        "allocated_fee",
        "allocated_funding_cost",
        "terminal_clocks",
        "cash_a0",
        "cash_a1",
    ):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("final_at", [29, 35])
@pytest.mark.parametrize("fx_pair", [("4", "1"), ("3", "2"), ("4", "2")])
def test_ag335_h1_hedged_expiry_settlement_fx_shift_across_checkpoints(
    request, cross: bool, final_at: int, fx_pair: tuple[str, str]
):
    p50, p51 = fx_pair
    horizons = (5, 10, 16, 19, 29, 35)
    raw_prefixes = tuple(_prefix(h, cross=cross) for h in horizons if h <= final_at)
    prefixes = []
    for req, pl in raw_prefixes:
        d = req.financial
        ops = tuple(
            replace(op, price=p50) if op.operation_id == 50 else
            replace(op, price=p51) if op.operation_id == 51 else op
            for op in d.operations
        )
        prefixes.append((replace(req, financial=replace(d, operations=ops)), pl))
    prefixes = tuple(prefixes)
    root, plan = prefixes[0]
    requests = tuple(req for req, _ in prefixes)
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan)
    got = None
    for idx, req in enumerate(requests):
        horizon = horizons[idx]
        with owner:
            if idx:
                clocks = (
                    tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
                    if horizon == 29
                    else ()
                )
                owner.append(req, financial_clocks=clocks, expected_generation=idx - 1)
            _advance(owner)
            result = owner.result(finalize=horizon == final_at)
            if horizon == 5:
                _risk(result, cross)
            if horizon in (16, 19):
                _claims(result, horizon)
            if horizon < final_at:
                assert result.closed_outcomes()["closed_action"]["status"] == "unavailable"
                ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            else:
                direct = _run(req, plan).with_action_fx_basis(req)
                result = result.with_action_fx_basis(requests)
                for name in (
                    "account.operations",
                    "account.cash_postings",
                    "account.position_postings",
                    "account.terminal_positions",
                    "account.terminal_balances",
                    "carry.products.claims",
                ):
                    assert result.financial_audit_page(name, 0)["rows"] == direct.financial_audit_page(name, 0)["rows"]
                actions = tuple(_actions(result).values())
                m = _metrics(result)
                tb = {
                    (r["account"], r["currency"]): int(r["available"])
                    for r in result.financial_audit_page("account.terminal_balances", 0)["rows"]
                }
                got = {
                    "closed_count": int(m["closed_count"]),
                    "net_pnl": int(m["net_pnl"]),
                    "reporting_net_counts": [r["reporting_net_count"] for r in actions],
                    "allocated_fee": int(m["allocated_fee"]),
                    "allocated_funding_cost": int(m["allocated_funding_cost"]),
                    "terminal_clocks": [r["completion"]["terminal_at_ns"] for r in actions],
                    "cash_a0": tb[(0, 0)],
                    "cash_a1": tb[(1, 0)],
                }
        if horizon < final_at:
            owner, caller = NativeFinancialStreamSessionV2.restore(
                root, ckpt, expected_sha256=sha256(ckpt).hexdigest(),
                caller_schema=CALLER_SCHEMA, execution_source="recorded_reports", outcome_plan=plan,
            )
            assert caller == CALLER_BYTES

    long_delta = 112 * (int(p50) - 3)
    short_delta = 95 * (int(p51) - 1)
    exp = (
        {
            "closed_count": 1,
            "net_pnl": 135 + long_delta,
            "reporting_net_counts": [135 + long_delta, None],
            "allocated_fee": 1,
            "allocated_funding_cost": 18,
            "terminal_clocks": [29, None],
            "cash_a0": 1335 + long_delta,
            "cash_a1": 1094 + short_delta,
        }
        if final_at == 29
        else {
            "closed_count": 2,
            "net_pnl": 29 + long_delta + short_delta,
            "reporting_net_counts": [135 + long_delta, -106 + short_delta],
            "allocated_fee": 2,
            "allocated_funding_cost": 18,
            "terminal_clocks": [29, 33],
            "cash_a0": 1335 + long_delta,
            "cash_a1": 1094 + short_delta,
        }
    )
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["net_pnl"] += 1
    assert _first_diff(bad, exp) == "net_pnl"

    _record(
        {
            "round": "AG335",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "final_at": final_at, "fx_pair": list(fx_pair)},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag335_h2_reg_opposite_physical_expiry_baseline(request, cross: bool):
    req, plan = _prefix(35, cross=cross)
    direct = _run(req, plan).with_action_fx_basis(req)
    m = _metrics(direct)
    assert [m[k] for k in ("closed_count", "net_pnl", "allocated_fee", "allocated_funding_cost", "win_rate")] == [2, 29, 2, 18, 0.5]
    _record(
        {
            "round": "AG335",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag335_h3_corrupted_checkpoint_sha_rejected(request, cross: bool):
    root, plan = _prefix(5, cross=cross)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with pytest.raises(ValueError, match="sha256|checksum|digest|mismatch"):
        NativeFinancialStreamSessionV2.restore(
            root, ckpt, expected_sha256="d" * 64, caller_schema=CALLER_SCHEMA,
            execution_source="recorded_reports", outcome_plan=plan,
        )
    _record(
        {
            "round": "AG335",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"cross": cross},
            "expected": "ValueError",
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag335_h3b_overspend_settlement_fx_rejected(request, cross: bool):
    horizons = (5, 10, 16, 19, 29)
    raw_prefixes = tuple(_prefix(h, cross=cross) for h in horizons)
    prefixes = []
    for req, pl in raw_prefixes:
        d = req.financial
        ops = tuple(
            replace(op, payload=(1, 1, 0, -100)) if op.operation_id == 51 else op
            for op in d.operations
        )
        prefixes.append((replace(req, financial=replace(d, operations=ops)), pl))
    root, plan = prefixes[0]
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan)
    with pytest.raises(ValueError, match="InsufficientSpendable"):
        for idx, (req, _) in enumerate(prefixes):
            horizon = horizons[idx]
            with owner:
                if idx:
                    clocks = (
                        tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
                        if horizon == 29
                        else ()
                    )
                    owner.append(req, financial_clocks=clocks, expected_generation=idx - 1)
                _advance(owner)
                if horizon < 29:
                    ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            if horizon < 29:
                owner, _ = NativeFinancialStreamSessionV2.restore(
                    root, ckpt, expected_sha256=sha256(ckpt).hexdigest(),
                    caller_schema=CALLER_SCHEMA, execution_source="recorded_reports", outcome_plan=plan,
                )
    _record(
        {
            "round": "AG335",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"cross": cross, "op51_payload_qty": -100},
            "expected": "InsufficientSpendable",
        }
    )
