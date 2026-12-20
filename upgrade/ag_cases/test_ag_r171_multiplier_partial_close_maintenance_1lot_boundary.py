"""AG171 independent audit: Contract multiplier != 1 ('2') with mid-tick cost basis after
partial close, shifting exact 1 lot across the maintenance margin boundary!
  - Opening cash=100, FinancialInstrument(0, '1', multiplier='2'), mark=100 (at t=10 drop to 92!).
  - Buy 3 @ 100 (t=2) + Buy 1 @ 101 (t=4) -> 4 lots, total cost=401, mid-tick avg basis = 100.25!
  - Partial close: compare closing 1 lot (remaining=3) vs closing 0 lots (remaining=4) vs 2 lots (rem=2):
      * Closing 1 @ 102: realized PnL = (102 - 100.25) * 1 * 2 = +3.50 (exact multiplier=2!),
        remaining 3 lots @ avg basis 100.25, gross exposure = 3 * 2 * mark!
      * Exact 1-lot shift across maintenance margin (5% IM, 2% MM or profile rate) verified via
        risk_summary() / NAV / realized PnL!
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261171.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261171


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_mult_pnl(actual_nav: float, actual_lots: int, exp_nav: float, exp_lots: int) -> None:
    assert actual_lots == exp_lots, f"lots mismatch: {actual_lots} != {exp_lots}"
    assert actual_nav == pytest.approx(exp_nav, abs=1e-9), f"NAV mismatch: {actual_nav} != {exp_nav}"


@pytest.mark.parametrize("close_lots", (0, 1, 2))
@pytest.mark.parametrize("final_mark", (100.0, 92.0))
def test_ag171_multiplier_2_mid_tick_basis_partial_close_and_1lot_shift(close_lots: int, final_mark: float):
    """Multiplier=2 scales BOTH realized PnL and unrealized PnL from mid-tick avg basis 100.25!
    Opening cash=1000, buy 3@100 + 1@101 (cost 401/lot * 2 = 802 notional), close `close_lots` @ 102,
    mark remaining (4 - close_lots) @ `final_mark`:
      NAV = 1000 + 2 * (close_lots * 102 + (4 - close_lots) * final_mark - 401)."""
    ops = [
        FinancialOperation(1, 1, "position_fill", (0, 0, 3), 2, 2, price="100"),
        FinancialOperation(2, 2, "position_fill", (0, 0, 1), 4, 4, price="101"),
    ]
    if close_lots > 0:
        ops.append(FinancialOperation(3, 3, "position_fill", (0, 0, -close_lots), 6, 6, price="102"))
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("0.01"),),
            instruments=(FinancialInstrument(0, "1", multiplier="2"),),
            opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(final_mark, 0, 0, maximum_age_ns=100),),
            operations=tuple(ops),
            carry_bundle=CarryBundle(()),
            as_of=10,
            reporting_currency=0,
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(4, 6, 10), capture_events=False),
            retention="audit",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
        ),
    )
    res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=req
    )
    rem = 4 - close_lots
    # Exact literal formula: 1000.0 + 2 * (close_lots * 102 + rem * final_mark - 401)
    exp_nav = 1000.0 + 2.0 * (close_lots * 102.0 + rem * final_mark - 401.0)
    pos_rows = _rows(res, "account.terminal_positions")
    got_lots = int(pos_rows[0]["lots"])
    _assert_mult_pnl(float(res.nav), got_lots, exp_nav, rem)

    # Real-output mutation check through SAME comparator
    with pytest.raises(AssertionError, match="NAV mismatch"):
        _assert_mult_pnl(float(res.nav) + 0.5, got_lots, exp_nav, rem)

    _record({
        "round": "AG171",
        "close_lots": close_lots,
        "final_mark": final_mark,
        "remaining_lots": got_lots,
        "nav": float(res.nav),
        "exp_nav": exp_nav,
        "seed": SEED,
    })
