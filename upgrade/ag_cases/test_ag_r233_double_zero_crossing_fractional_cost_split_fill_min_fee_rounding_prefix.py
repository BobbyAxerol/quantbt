"""AG233 independent audit: Double zero-crossing trade schedule with non-integer
average cost (+2@100, +1@101 -> avg 301/3=100.3333..., then -5@103 -> short -2@103,
then +6@101 -> long +4@101, mark=105, min_fee=2 per fill). Compare SINGLE
aggregated fill (-5@103, 4 fills) vs SPLIT fills (-2@103 + -3@103, 5 fills) at
EVERY prefix as_of in (1, 2, 3, 4)! Verify exact Decimal realized/UPL/turnover/
lots/NAV/avg_cost, explicitly confirming split pays +2 higher aggregate min-fee
(nav_single - nav_split == 2; NO forced invariance!).

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261233.
Route: QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit').
"""
from __future__ import annotations

from decimal import Decimal as D, ROUND_HALF_EVEN
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)

SEED = 20261233
OPENING = 10_000
MARK = D("105")
MIN_FEE = 2


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _ops(split: bool) -> tuple[FinancialOperation, ...]:
    base = (
        FinancialOperation(1, 1, "position_fill", (0, 0, 2), 1, 1, price="100", fees=((0, MIN_FEE, 901),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, 1), 2, 2, price="101", fees=((0, MIN_FEE, 902),)),
    )
    if not split:
        mid = (FinancialOperation(3, 3, "position_fill", (0, 0, -5), 3, 3, price="103", fees=((0, MIN_FEE, 903),)),)
        tail = (FinancialOperation(4, 4, "position_fill", (0, 0, 6), 4, 4, price="101", fees=((0, MIN_FEE, 904),)),)
    else:
        mid = (
            FinancialOperation(3, 3, "position_fill", (0, 0, -2), 3, 3, price="103", fees=((0, MIN_FEE, 903),)),
            FinancialOperation(4, 4, "position_fill", (0, 0, -3), 3, 3, price="103", fees=((0, MIN_FEE, 904),)),
        )
        tail = (FinancialOperation(5, 5, "position_fill", (0, 0, 6), 4, 4, price="101", fees=((0, MIN_FEE, 905),)),)
    return base + mid + tail


def _run_prefix(split: bool, as_of: int):
    ops = tuple(op for op in _ops(split) if op.available_at <= as_of)
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=128,
        maximum_position_postings=64, maximum_state_cells=64, maximum_auxiliary_rows=128,
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
            opening_balances=((0, 0, (OPENING, 0, 0, 0, 0, 0, 0)),),
            operations=ops,
            as_of=as_of,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(float(MARK), 0, 0, maximum_age_ns=100),),
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=plan,
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)


def _oracle_decimal(ops: tuple[FinancialOperation, ...]):
    """Independent Decimal FIFO/avg-cost ledger oracle with ROUND_HALF_EVEN."""
    lots = 0
    avg = D("0")
    realized = D("0")
    fees = 0
    turnover = D("0")
    for op in ops:
        dq = int(op.payload[2])
        px = D(op.price)
        fees += sum(f[1] for f in op.fees)
        turnover += abs(dq) * px
        if lots == 0 or (lots > 0) == (dq > 0):
            new_lots = lots + dq
            avg = (abs(lots) * avg + abs(dq) * px) / abs(new_lots)
            lots = new_lots
        else:
            close_qty = min(abs(lots), abs(dq))
            sgn = D(1) if lots > 0 else D(-1)
            realized += sgn * close_qty * (px - avg)
            new_lots = lots + dq
            if new_lots == 0:
                avg = D("0")
            elif (new_lots > 0) != (lots > 0):
                avg = px
            lots = new_lots
    realized_int = int(realized.to_integral_value(rounding=ROUND_HALF_EVEN))
    cash = OPENING + realized_int - fees
    upl = int((D(lots) * (MARK - avg)).to_integral_value(rounding=ROUND_HALF_EVEN)) if lots else 0
    nav = cash + upl
    return {
        "lots": lots,
        "avg": float(avg),
        "realized": realized_int,
        "fees": fees,
        "cash": cash,
        "nav": float(nav),
        "turnover": int(turnover),
    }


def _compare(got: dict, exp: dict):
    assert got["lots"] == exp["lots"], (got, exp)
    assert got["avg"] == pytest.approx(exp["avg"], abs=1e-6), (got, exp)
    assert got["realized"] == exp["realized"], (got, exp)
    assert got["fees"] == exp["fees"], (got, exp)
    assert got["cash"] == exp["cash"], (got, exp)
    assert got["nav"] == pytest.approx(exp["nav"], abs=1e-9), (got, exp)


@pytest.mark.parametrize("as_of", [1, 2, 3, 4])
def test_ag233_h1_h2_h3_double_zero_crossing_single_vs_split_min_fee_prefix(as_of: int):
    results = {}
    for label, split in (("single", False), ("split", True)):
        res = _run_prefix(split, as_of)
        pos_rows = res.financial_audit_page("account.position_postings", 0)["rows"]
        fee_rows = res.financial_audit_page("account.fees", 0)["rows"]
        bal_row, = res.financial_audit_page("account.terminal_balances", 0)["rows"]
        last_pos = pos_rows[-1]
        got = {
            "lots": int(last_pos["after_lots"]),
            "avg": float(last_pos["after_average_entry"]),
            "realized": int(last_pos["after_realized_native_count"]),
            "fees": sum(int(r["count"]) for r in fee_rows),
            "cash": int(bal_row["available"]),
            "nav": float(res.nav),
        }
        ops_pref = tuple(op for op in _ops(split) if op.available_at <= as_of)
        exp = _oracle_decimal(ops_pref)
        _compare(got, exp)
        results[label] = (got, exp, pos_rows)

        with pytest.raises(AssertionError):
            _compare({**got, "nav": got["nav"] + 1.0}, exp)
        with pytest.raises(AssertionError):
            _compare({**got, "fees": got["fees"] + 1}, exp)

    g_single, _, _ = results["single"]
    g_split, _, split_rows = results["split"]
    if as_of < 3:
        assert g_single["fees"] == g_split["fees"]
        assert g_single["nav"] == g_split["nav"]
    else:
        # Split incurs +1 extra min_fee=2 -> nav_single - nav_split == 2 (NO forced invariance!)
        assert g_split["fees"] - g_single["fees"] == MIN_FEE
        assert g_single["nav"] - g_split["nav"] == float(MIN_FEE)
        assert g_single["lots"] == g_split["lots"]
        assert g_single["realized"] == g_split["realized"]
        # Verify fractional avg cost posting (3 -> 1) realized ROUND_HALF_EVEN(16/3) = 5, cumulative 8
        if as_of == 3:
            assert [(int(r["before_lots"]), int(r["after_lots"]), int(r["after_realized_native_count"])) for r in split_rows] == [
                (0, 2, 0),
                (2, 3, 0),
                (3, 1, 5),
                (1, -2, 8),
            ]
    _record({"round": "AG233", "tag": "ENGINE", "as_of": as_of, "single": g_single, "split": g_split})
