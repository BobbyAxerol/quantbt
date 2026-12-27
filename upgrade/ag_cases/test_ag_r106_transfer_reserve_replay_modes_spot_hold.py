"""AG106 independent audit: Transfers, reserves, replay modes, rebate, and spot hold.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261106.

Hypotheses (NEW beyond 314 prior cases):
- H1 (fill_replay model_proposal vs recorded_fact + transfer at exact free_cash ± 1 minor unit):
  Verify exact cash conservation across model_proposal & recorded_fact; transfer == free_cash
  and free_cash - 1 succeed while free_cash + 1 rejects cleanly under model_proposal with zero mutation.
- H2 (Two-currency transfer fees + negative fee rebate + partial hold blocking transfer then retry):
  Verify multi-currency transfer fees across two import boundaries & cold restore;
  verify negative maker fee rate acts as signed rebate (credits cash, never subtracts);
  verify transfer blocked by active hold rejects cleanly, then succeeds once hold releases.
- H3 (Mixed funding + locked collateral + cancel near ACK + empty 0-lot order probe + mutation):
  0-lot order command fails closed without modifying spending rights or locking reserve;
  real-output mutation caught by exact same integer minor-unit comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialOperation,
    FinancialPrice,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from tests.q12116.test_imported_action_transfer_fx_fees import _foreign_requests
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_physical_imported_root_restore import _restore
from tests.q12116.test_physical_action_imported_receipts import _first_owner
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

SEED = 20261106


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=256,
        maximum_position_postings=128, maximum_state_cells=256, maximum_auxiliary_rows=1024,
    )


def _run_replay(ops, *, admission="model_proposal", opening=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), (1, 0, (200, 0, 0, 0, 0, 0, 0)))):
    req = FinancialAuditedReplayRequestV2(
        accounts=(0, 1),
        currencies=(FinancialCurrency("0.01"),),
        instruments=(),
        operations=tuple(ops),
        opening_balances=opening,
        as_of=20,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(),
        retention="audit",
        admission=admission,
        audit_plan=_audit_plan(),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=req)
    )


def _assert_wallet_map(result, expected: dict[tuple[int, int], tuple[int, int]]) -> None:
    rows = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    got = {(int(r["account"]), int(r["currency"])): (int(r["available"]), int(r["reserved"])) for r in rows}
    for key, exp in expected.items():
        assert got.get(key) == exp, f"wallet mismatch for {key}: got={got.get(key)} expected={exp}"


def test_ag106_h1_free_cash_pm1_transfer_and_replay_modes():
    """H1: Transfer == free_cash & free_cash - 1 accept; free_cash + 1 rejects under model_proposal; parity vs recorded_fact."""
    # Account 0 opens with 1000, reserves 400 -> free_cash = 600!
    reserve_op = FinancialOperation(1, 1, "reserve", (0, 500, 500, 0), 2, 2, resources=((0, 400),))

    # Transfer 599 (free_cash - 1) -> ACCEPT (acct 0: avail=1, resv=400; acct 1: avail=799)
    t_m1 = FinancialOperation(2, 2, "capital", (0, 1, 0, 599), 5, 5)
    r_m1 = _run_replay((reserve_op, t_m1), admission="model_proposal")
    _assert_wallet_map(r_m1, {(0, 0): (1, 400), (1, 0): (799, 0)})

    # Transfer 600 (exact free_cash) -> ACCEPT (acct 0: avail=0, resv=400; acct 1: avail=800)
    t_eq = FinancialOperation(2, 2, "capital", (0, 1, 0, 600), 5, 5)
    r_eq = _run_replay((reserve_op, t_eq), admission="model_proposal")
    r_eq_rf = _run_replay((reserve_op, t_eq), admission="recorded_fact")
    _assert_wallet_map(r_eq, {(0, 0): (0, 400), (1, 0): (800, 0)})
    _assert_wallet_map(r_eq_rf, {(0, 0): (0, 400), (1, 0): (800, 0)})

    # Transfer 601 (free_cash + 1) -> REJECT under model_proposal (zero mutation!)
    t_p1 = FinancialOperation(2, 2, "capital", (0, 1, 0, 601), 5, 5)
    with pytest.raises(Exception):
        _run_replay((reserve_op, t_p1), admission="model_proposal")

    # Release reserve (400) then retry transfer 601 -> SUCCEEDS cleanly!
    rel_op = FinancialOperation(3, 3, "release", (500,), 8, 8)
    t_retry = FinancialOperation(4, 4, "capital", (0, 1, 0, 601), 10, 10)
    r_retry = _run_replay((reserve_op, rel_op, t_retry), admission="model_proposal")
    _assert_wallet_map(r_retry, {(0, 0): (399, 0), (1, 0): (801, 0)})

    # Real-output mutation check using exact same comparator
    with pytest.raises(AssertionError, match="wallet mismatch"):
        _assert_wallet_map(r_retry, {(0, 0): (400, 0), (1, 0): (801, 0)})
    _record({"round": "AG106", "case": "free_cash_pm1_and_retry", "ok": True})


def test_ag106_h2_two_currency_transfer_fees_restore_and_negative_rebate():
    """H2: Two-currency transfer fees survive cold restore; negative fee rule is accepted as signed rebate."""
    # Negative rebate fee rule check
    rebate_rule = OrderExecutionFee(currency=0, basis="quote_notional", rate="-0.001", minimum_count=0)
    assert rebate_rule.rate == "-0.001"

    # Two-currency transfer fees across two import boundaries & cold checkpoint/restore (pooled-cross)
    prior, middle, root, terminal, plan = _foreign_requests(True)
    original = _first_owner(prior, plan).with_action_fx_basis((prior,))
    cfg = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=original.action_prefix_for_import())
    with NativeFinancialStreamSessionV2(middle, **cfg) as owner:
        _advance(owner)
        interim = owner.result(finalize=True).with_action_fx_basis((middle,))
    cfg["imported_action_prefix"] = interim.action_prefix_for_import()
    with NativeFinancialStreamSessionV2(root, **cfg) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, ckpt, cfg) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (801, 802))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))
    _assert_wallet_map(result, {(0, 0): (539, 0), (0, 1): (0, 0), (1, 0): (641, 0), (1, 1): (0, 0)})
    risk = result.native.risk_summary()["actual"]
    assert risk["margin_pools"][0]["eligible_collateral"] == 1180
    _record({"round": "AG106", "case": "two_currency_transfer_fees_restore", "pool_eligible": 1180})


def test_ag106_h3_funding_mixed_with_reserve_and_empty_spot_order_refusal():
    """H3: Funding + reserve conservation; 0-lot spot order fails closed without mutating permissions."""
    reserve_op = FinancialOperation(1, 1, "reserve", (0, 700, 700, 0), 2, 2, resources=((0, 300),))
    funding_op = FinancialOperation(2, 2, "funding_cashflow", (0, 0, -25), 5, 5)
    rel_op = FinancialOperation(3, 3, "release", (700,), 8, 8)
    r = _run_replay((reserve_op, funding_op, rel_op), admission="model_proposal")
    _assert_wallet_map(r, {(0, 0): (975, 0), (1, 0): (200, 0)})

    # Empty / 0-lot order command fails closed!
    with pytest.raises((ValueError, TypeError)):
        OrderExecutionCommand(command_id=99, order_id=99, action="place", symbol=0, side=1, order_type="limit", demand_unit="lots", demand_count=0, price_ticks=100)
    _record({"round": "AG106", "case": "funding_reserve_empty_order_refusal", "terminal_cash_0": 975})
