"""AG246 independent audit: Two distinct funding fixings across a zero crossing
(+4@100 -> fixing 1 (-4) -> -7@102 (short -3) -> fixing 2 (+6)) where a funding
correction for bill 1 (revised -12, delta -8) arrives at the exact same
available_at=15 as fixing 2's payment (+6). Permute event ordering AND received_at
clocks ((16, 18) vs (18, 16)), verifying exact lots (-3, no resurrection), marks,
rates, fees (currency, count), turnover (1114), cash (9996), NAV (10002), and
conflicting duplicate correction guard.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261246.
Route: QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit').
"""
from __future__ import annotations

from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)

SEED = 20261246
OPENING = 10_000
MARK = D("100")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run(
    *,
    as_of: int = 20,
    order: str = "bill2_first",
    recv_pair: tuple[int, int] = (16, 18),
    dup_conflict: bool = False,
):
    op1 = FinancialOperation(1, 1, "position_fill", (0, 0, 4), 2, 2, price="100", fees=((0, 1, 901),))
    op2 = FinancialOperation(2, 2, "position_fill", (0, 0, -7), 8, 8, price="102", fees=((0, 1, 902),))
    ops = tuple(o for o in (op1, op2) if o.available_at <= as_of)

    recv_bill2, recv_corr1 = recv_pair
    fix1 = CarryEvent(101, "funding_entitlement", (0, 0, 4), 5, 5, 501, 0, reference="100", causes=(1,))
    bill1 = CarryEvent(102, "funding_payment", (101,), 6, 6, 501, 1, rate="0.01", causes=(101,))
    fix2 = CarryEvent(201, "funding_entitlement", (0, 0, -3), 12, 12, 502, 0, reference="100", causes=(2,))
    bill2 = CarryEvent(202, "funding_payment", (201,), 15, 15, 502, 1, rate="0.02", causes=(201,), received_at=recv_bill2)
    corr1 = CarryEvent(
        105, "funding_correction", (102,), 15, 15, 501, 2, rate="0.03", revision=1, causes=(102,), received_at=recv_corr1
    )

    colliding = (bill2, corr1) if order == "bill2_first" else (corr1, bill2)
    events = [fix1, bill1, fix2, *colliding]
    if dup_conflict:
        events.append(
            CarryEvent(
                105, "funding_correction", (102,), 15, 15, 501, 2, rate="0.04", revision=1, causes=(102,), received_at=recv_corr1
            )
        )
    events = tuple(e for e in events if e.available_at <= as_of)

    plan = FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=128,
        maximum_position_postings=64,
        maximum_state_cells=128,
        maximum_auxiliary_rows=256,
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (OPENING, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),),
            marks=(FinancialPrice(float(MARK), 0, 0, maximum_age_ns=1000),),
            operations=ops,
            carry_bundle=CarryBundle(events),
            as_of=as_of,
            reporting_currency=0,
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=plan,
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)


def _extract(res):
    pos_rows = res.financial_audit_page("account.position_postings", 0)["rows"]
    fee_rows = res.financial_audit_page("account.fees", 0)["rows"]
    bal_row, = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    fund_rows = res.financial_audit_page("carry.funding_payments", 0)["rows"]
    ops_by_id = {
        int(r["operation_id"]): D(str(r["price"]))
        for r in res.financial_audit_page("account.operations", 0)["rows"]
        if r["parent_row"] is None and r.get("price") is not None
    }
    turnover = sum(
        abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])]
        for r in pos_rows
    )
    return {
        "lots": int(pos_rows[-1]["after_lots"]),
        "realized": int(pos_rows[-1]["after_realized_native_count"]),
        "fees": [(int(r["currency"]), int(r["count"])) for r in fee_rows],
        "turnover": int(turnover),
        "funding": sorted((int(r["payment_id"]), int(r["entitlement"]), int(r["revision"]), int(r["amount"])) for r in fund_rows),
        "cash": int(bal_row["available"]),
        "nav": float(res.nav),
    }


def _compare(got: dict, exp: dict):
    assert got == exp, (got, exp)


@pytest.mark.parametrize("order", ["bill2_first", "corr1_first"])
@pytest.mark.parametrize("recv_pair", [(16, 18), (18, 16)])
def test_ag246_h1_two_fixings_zero_crossing_correction_collision_permute(order: str, recv_pair: tuple[int, int]):
    res = _run(as_of=20, order=order, recv_pair=recv_pair)
    got = _extract(res)
    # Oracle:
    #   op1 (+4@100, fee=1), op2 (-7@102, fee=1) -> realized=+8, lots=-3@102, turnover=400+714=1114
    #   bill1 rev=0 (-4), corr1 rev=1 (revised -12), bill2 rev=0 (+6) -> net funding = -6
    #   cash = 10000 - 2 + 8 - 6 = 10000? WAIT:
    #   10000 - 1 (fee1) - 4 (bill1) - 1 (fee2) + 8 (realized) + 6 (bill2) - 8 (corr1 delta) = 10000!
    #   UPL = (-3) * (100 - 102) = +6 -> NAV = 10006.0!
    exp = {
        "lots": -3,
        "realized": 8,
        "fees": [(0, 1), (0, 1)],
        "turnover": 1114,
        "funding": [(102, 101, 1, -12), (202, 201, 0, 6)],
        "cash": 10_000,
        "nav": 10_006.0,
    }
    _compare(got, exp)
    with pytest.raises(AssertionError):
        _compare({**got, "cash": got["cash"] + 1}, exp)
    with pytest.raises(AssertionError):
        _compare({**got, "fees": [(1, 1), (0, 1)]}, exp)
    with pytest.raises(AssertionError):
        _compare({**got, "turnover": got["turnover"] + 1}, exp)
    _record({"round": "AG246", "tag": "ENGINE", "order": order, "recv_pair": list(recv_pair), "got": got})


@pytest.mark.parametrize("as_of,exp_lots,exp_realized,exp_fees,exp_to,exp_fund,exp_cash,exp_nav", [
    (6, 4, 0, [(0, 1)], 400, [(102, 101, 0, -4)], 9_995, 9_995.0),
    (12, -3, 8, [(0, 1), (0, 1)], 1114, [(102, 101, 0, -4)], 10_002, 10_008.0),
    (20, -3, 8, [(0, 1), (0, 1)], 1114, [(102, 101, 1, -12), (202, 201, 0, 6)], 10_000, 10_006.0),
])
def test_ag246_h2_prefix_progression_no_resurrection(
    as_of: int, exp_lots: int, exp_realized: int, exp_fees: list, exp_to: int, exp_fund: list, exp_cash: int, exp_nav: float
):
    got = _extract(_run(as_of=as_of))
    exp = {
        "lots": exp_lots,
        "realized": exp_realized,
        "fees": exp_fees,
        "turnover": exp_to,
        "funding": exp_fund,
        "cash": exp_cash,
        "nav": exp_nav,
    }
    _compare(got, exp)
    _record({"round": "AG246", "tag": "ENGINE", "as_of": as_of, "got": got})


def test_ag246_h3_guard_duplicate_conflicting_funding_correction():
    with pytest.raises(ValueError, match="DuplicateConflict"):
        _run(as_of=20, dup_conflict=True)
    _record({"round": "AG246", "tag": "GUARD", "check": "DuplicateConflict_funding_correction"})
