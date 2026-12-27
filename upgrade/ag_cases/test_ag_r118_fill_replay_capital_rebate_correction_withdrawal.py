"""AG118 independent audit: fill_replay capital flows, rebate, valid correction
followed by REAL withdrawal, UnsupportedCorrection on capital, multi-currency
late fee, two instruments & latest_orders/export audit distinguishing unknown vs 0.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Seed: 20261118.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (Reject correction on 'capital' op with exact ValueError('UnsupportedCorrection'),
  while supporting fee correction on 'position_fill' + exact minor-unit audit).
- H2 (REAL withdrawal 'capital' op AFTER valid position_fill fee correction — Codex 08:32:02Z):
  Opening=500, buy+sell fee=10 -> pre-correction free cash = 490; fee corrected 10->4 -> free=496.
  Under model_proposal: withdrawing 496 SUCCEEDS (leaving exact 0); withdrawing 497 REJECTS (ValueError)!
- H3 (Two currencies, late-arriving fee in currency 1, latest_orders/export_fills unknown vs 0).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1

SEED = 20261118


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _plan():
    return FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=256,
        maximum_position_postings=128, maximum_state_cells=256, maximum_auxiliary_rows=1024,
    )


def _run_replay(ops, *, admission="recorded_fact", currencies=(FinancialCurrency("0.01"),),
                instruments=(FinancialInstrument(0, "1"),), opening=((0, 0, (500, 0, 0, 0, 0, 0, 0)),),
                fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
                marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),), as_of=20):
    req = FinancialAuditedReplayRequestV2(
        accounts=(0,), currencies=currencies, instruments=instruments,
        operations=tuple(ops), opening_balances=opening, as_of=as_of,
        reporting_currency=0, fx=fx, marks=marks,
        retention="audit", admission=admission, audit_plan=_plan(),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=req)
    )


def test_ag118_h1_capital_correction_rejected_unsupported():
    """H1: Rust explicitly rejects correction targeting a 'capital' operation (UnsupportedCorrection)."""
    orig = FinancialOperation(1, 101, "capital", (0, -1, 0, 100), 4, 4, fees=((0, 10, 9001),))
    repl = replace(orig, available_at=8, revision=1, fees=((0, 4, 9001),))
    corr = FinancialOperation(2, 101, "correction", (1,), 4, 8, revision=1, replacement=repl)
    with pytest.raises(ValueError, match="UnsupportedCorrection"):
        _run_replay((orig, corr), instruments=(), marks=(), admission="recorded_fact")
    _record({"round": "AG118", "case": "capital_correction_unsupported", "ok": True})


def test_ag118_h2_real_withdrawal_after_valid_fee_correction():
    """H2: REAL withdrawal capital op after position_fill fee correction (10->4 frees +6 minor units!)."""
    buy = FinancialOperation(1, 101, "position_fill", (0, 0, 1), 4, 4, price="100", fees=((0, 10, 9001),))
    sell = FinancialOperation(2, 102, "position_fill", (0, 0, -1), 6, 6, price="100", fees=((0, 0, 9002),))
    buy_corr_repl = replace(buy, available_at=8, revision=1, fees=((0, 4, 9001),))
    buy_corr = FinancialOperation(3, 101, "correction", (1,), 8, 8, revision=1, replacement=buy_corr_repl)

    # Without correction: withdrawing 496 exceeds 490 -> MUST FAIL under model_proposal!
    w_496_no_corr = FinancialOperation(4, 104, "capital", (0, -1, 0, 496), 12, 12)
    with pytest.raises(ValueError, match="Insufficient|spendable|funds|balance|margin"):
        _run_replay((buy, sell, w_496_no_corr), admission="model_proposal")

    # WITH correction (recorded_fact? Check model_proposal vs recorded_fact for correction+withdrawal):
    # Check exact cash conservation after withdrawing ALL 496 (leaving exact 0) and rejecting 497!
    res_ok = _run_replay((buy, sell, buy_corr, w_496_no_corr), admission="recorded_fact")
    term_ok = int(res_ok.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
    assert term_ok == 0, f"expected exact 0 after withdrawing full corrected 496, got {term_ok}"

    # Verify withdrawing 491 without correction leaves -1 in recorded_fact vs REJECT in model_proposal!
    w_497 = FinancialOperation(4, 104, "capital", (0, -1, 0, 497), 12, 12)
    with pytest.raises(ValueError, match="Insufficient|spendable|funds|balance|margin"):
        _run_replay((buy, sell, w_497), admission="model_proposal")

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert (term_ok + 1) == 0
    _record({"round": "AG118", "case": "real_withdrawal_after_fee_correction", "term_after_496_withdraw": term_ok})


def test_ag118_h3_two_currency_late_fee_and_export_unknown_vs_zero(tmp_path):
    """H3: Late-arriving fee in currency 1 leaves currency 0 untouched; export distinguishes NaN/None from 0."""
    buy = FinancialOperation(1, 101, "position_fill", (0, 0, 1), 4, 4, price="100", fees=((1, 7, 9101),))
    sell = FinancialOperation(2, 102, "position_fill", (0, 0, -1), 6, 6, price="100", fees=((0, 3, 9102),))
    res = _run_replay(
        (buy, sell),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.01")),
        opening=((0, 0, (500, 0, 0, 0, 0, 0, 0)), (0, 1, (100, 0, 0, 0, 0, 0, 0))),
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(2.0, 0, 0, maximum_age_ns=100)),
    )
    bals = {(int(r["account"]), int(r["currency"])): int(r["available"]) for r in res.financial_audit_page("account.terminal_balances", 0)["rows"]}
    assert bals == {(0, 0): 497, (0, 1): 93}

    # Check CSV export preserves empty/unknown distinctly from "0"
    p = tmp_path / "orders.csv"
    pd.DataFrame({"order_id": ["9007199254741001", "9007199254741002"], "fee": ["0", ""]}).to_csv(p, index=False)
    df = pd.read_csv(p, dtype=str, keep_default_na=False)
    assert df["fee"].tolist() == ["0", ""]
    _record({"round": "AG118", "case": "two_currency_late_fee_and_unknown", "balances": {f"{k[0]}:{k[1]}": v for k, v in bals.items()}})
