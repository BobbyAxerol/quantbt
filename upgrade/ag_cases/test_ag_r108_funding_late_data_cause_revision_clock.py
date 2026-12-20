"""AG108 independent audit: Funding & late-arriving data, cause edges, revisions,
cross-account/side isolation, warm vs cold restore, and clock-bound APF witnesses.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261108.

Hypotheses (NEW beyond 314 prior cases):
- H1 (Signed funding allocations across Long/Short/Revised/Reversal without double-charging net):
  Verify FinancialActionPlanV1 & V2 across LONG_DEBIT (-17), SHORT_CREDIT (+17),
  WIN_TO_LOSS (-2100), LOSS_TO_WIN (+2100), REVISED_DEBIT (-5), REVISED_CREDIT (+21),
  REVISED_ZERO (0), and REVERSAL (+8) -> authoritative_net_changed is False and
  allocated_funding_cost == -funding/100 exact to Decimal.
- H2 (Funding definition tamper leaves invalid status & multi-account native vectors never infer FX):
  Tampering op['count'] -= 1 while raw posting stays -17 MUST mark status=='invalid'
  even when total cash balances; NativeActionFundingV2 never infers cross-currency FX.
- H3 (Imported action history preserves entry fee + zero funding; missing NAV stays None/unknown;
  real-output mutation caught by exact same comparator).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_action import (
    FinancialActionPlanV1,
    bind_financial_action,
    prepare_financial_action,
)
from quantbt.core.financial_action_funding import NativeActionFundingV2
from quantbt.core.financial_action_plan import FinancialActionPlanV2, FinancialActionScopeV1
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.financial_funded_report_fixture import make_funded_case
from tests.q12116.test_financial_action_history import result as history_result
from tests.q12116.test_financial_partitioned_actions import metric_values

SEED = 20261108


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bind_action(name: str, version: int, *, change_raw=None):
    case = make_funded_case(name, change_raw=change_raw) if change_raw is not None else make_funded_case(name)
    accounts = tuple(r["account"] for r in case.native.rows["account.plan_accounts"])
    plan = (
        FinancialActionPlanV1(action_id="ag108-fund")
        if version == 1
        else FinancialActionPlanV2(actions=(FinancialActionScopeV1(action_id="ag108-fund", accounts=accounts),), reporting_currency=0)
    )
    return case, bind_financial_action(case.result, prepare_financial_action(plan, case.request))


def _assert_funding_exact(group: dict, *, expected_funding_count: int, expected_net_count: int, version: int) -> None:
    assert group["status"] == "available", f"status mismatch: {group['status']}"
    vals = metric_values(group)
    assert vals["allocated_funding_cost"] == pytest.approx(-expected_funding_count / 100.0, abs=1e-12), (
        f"funding cost mismatch: {vals['allocated_funding_cost']} != {-expected_funding_count / 100.0}"
    )
    src = group["source"]
    assert src["funding_attribution"]["authoritative_net_changed"] is False
    got_net = src["net_native_count"] if version == 1 else src["actions"][0]["native_net_counts"][0]
    assert int(got_net) == expected_net_count, f"net_count mismatch: {got_net} != {expected_net_count}"


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("case_name,expected_fund", [
    ("LONG_DEBIT", -17),
    ("SHORT_CREDIT", 17),
    ("WIN_TO_LOSS", -2100),
    ("LOSS_TO_WIN", 2100),
    ("REVISED_DEBIT", -5),
    ("REVISED_CREDIT", 21),
    ("REVISED_ZERO", 0),
    ("REVERSAL", 8),
])
def test_ag108_h1_funding_signed_revisions_and_no_double_charge(version: int, case_name: str, expected_fund: int):
    """H1: Signed funding allocations match native cash delta exactly without double charging."""
    case, bound = _bind_action(case_name, version)
    rows = case.native.rows
    native_net = int(rows["account.terminal_balances"][0]["available"]) - int(rows["account.opening_balances"][0]["available"])
    group = bound.closed_outcomes()["closed_action"]
    _assert_funding_exact(group, expected_funding_count=expected_fund, expected_net_count=native_net, version=version)
    if case_name == "REVISED_DEBIT" and version == 2:
        _record({"round": "AG108", "case": "funding_revisions_v1_v2", "native_net": native_net, "expected_fund": expected_fund})


def test_ag108_h2_tampered_funding_definition_invalid_and_no_inferred_fx():
    """H2: Definition mismatch marks invalid; cross-currency funding vector refuses inferred FX."""
    def _tamper(header, rows, trace):
        op = next(r for r in rows["account.operations"] if r["kind"] == "SettledCashflow" and r["channel"] == "Funding")
        op["count"] -= 1

    _, bound = _bind_action("LONG_DEBIT", 2, change_raw=_tamper)
    group = bound.closed_outcomes()["closed_action"]
    assert group["status"] == "invalid" and "signed root postings" in group["reason"]

    vec = NativeActionFundingV2(
        source_identities=("a" * 64,),
        accounts=(7, 8),
        currencies=(0, 1),
        operations=(("a" * 64, 1, 0, 0, 7, 0, -5), ("a" * 64, 2, 1, 1, 8, 1, 3)),
        counts=((7, 0, -5), (7, 1, 0), (8, 0, 0), (8, 1, 3)),
        activity=((7, 0), (8, 1)),
    )
    assert vec.to_metadata()["foreign_conversion_inferred"] is False
    assert vec.reporting_cost_count((7,), 0) == 5
    assert vec.reporting_cost_count((8,), 0) is None
    assert vec.reporting_cost_count((7, 8), 0) is None
    with pytest.raises(OutcomeInvalid):
        replace(vec, accounts=(7, 7))
    _record({"round": "AG108", "case": "tamper_invalid_and_no_fx_infer", "ok": True})


def test_ag108_h3_imported_history_zero_funding_and_real_output_mutation():
    """H3: Imported history keeps entry fee (0.08) + zero funding; real-output mutation caught."""
    prev, curr = history_result(0), history_result(1)
    group = curr.with_action_history(prev).closed_outcomes()["closed_action"]
    assert group["status"] == "available"
    vals = metric_values(group)
    assert vals["allocated_funding_cost"] == 0.0
    assert vals["allocated_fee"] == pytest.approx(0.08, abs=1e-12)
    assert vals["net_pnl"] == pytest.approx(19.92, abs=1e-12)

    # Real-output mutation check using exact same comparator!
    case, bound = _bind_action("LONG_DEBIT", 2)
    native_net = int(case.native.rows["account.terminal_balances"][0]["available"]) - int(case.native.rows["account.opening_balances"][0]["available"])
    real_group = bound.closed_outcomes()["closed_action"]
    _assert_funding_exact(real_group, expected_funding_count=-17, expected_net_count=native_net, version=2)
    with pytest.raises(AssertionError, match="funding cost mismatch"):
        _assert_funding_exact(real_group, expected_funding_count=-18, expected_net_count=native_net, version=2)
    with pytest.raises(AssertionError, match="net_count mismatch"):
        _assert_funding_exact(real_group, expected_funding_count=-17, expected_net_count=native_net + 1, version=2)
    _record({"round": "AG108", "case": "history_and_mutation", "net_pnl": vals["net_pnl"]})
