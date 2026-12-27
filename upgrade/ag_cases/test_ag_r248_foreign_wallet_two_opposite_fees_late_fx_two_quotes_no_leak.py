"""AG248 independent audit: Foreign fee wallet (ccy=2, opening=30) with two
opposite fees in the same currency ((2, 5) charge and (2, -2) rebate -> net 27)
and two FX quotes in one session (rev=2: 5.0 at avail=15; future unreceived
rev=3: future_fx in (9.0, 99.0) at avail=25). Verify zero leakage of future_fx
into earlier read cutoffs (as_of in (14, 15, 20)), unchanged native foreign
wallet balance (27), exact fee rows [(2, 5), (2, -2)], turnover (400), clocks,
and strict sensitivity at as_of=25.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261248.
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
from tests.algorithms_q12110.test_q12110_public import balances

SEED = 20261248


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run(as_of: int, future_fx: float = 9.0):
    # Put BOTH FX quotes (rev=2: 5.0 at avail=15, rev=3: future_fx at avail=25)
    # unconditionally inside ONE session's CarryBundle alongside opening fx[2]=3.0.
    fx_list = (
        FinancialPrice(1.0, 0, 0, revision=1, maximum_age_ns=1000),
        FinancialPrice(100.0, 0, 0, revision=1, maximum_age_ns=1000),
        FinancialPrice(3.0, 0, 0, revision=1, maximum_age_ns=1000),
    )
    carry_events = (
        CarryEvent(601, "fx", (2, 1000), 10, 15, 600, 1, reference="5.0", revision=2),
        CarryEvent(602, "fx", (2, 1000), 22, 25, 600, 2, reference=str(future_fx), revision=3),
    )

    ops = (
        FinancialOperation(
            1, 1, "position_fill", (0, 0, 4), 5, 5, price="100",
            fees=((2, 5, 901), (2, -2, 902)),
        ),
    )
    req = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1"), FinancialCurrency("1")),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), (0, 2, (30, 0, 0, 0, 0, 0, 0))),
        operations=ops,
        carry_bundle=CarryBundle(carry_events),
        as_of=as_of,
        reporting_currency=0,
        fx=fx_list,
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),),
        retention="audit",
        admission="model_proposal",
    )
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=32, maximum_cash_postings=64,
        maximum_position_postings=32, maximum_state_cells=32, maximum_auxiliary_rows=64,
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(req, audit_plan=plan)
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=audited)


def _extract(res):
    pos_rows = res.financial_audit_page("account.position_postings", 0)["rows"]
    fee_rows = res.financial_audit_page("account.fees", 0)["rows"]
    ops_by_id = {
        int(r["operation_id"]): D(str(r["price"]))
        for r in res.financial_audit_page("account.operations", 0)["rows"]
        if r["parent_row"] is None and r.get("price") is not None
    }
    w = {k: int(v[0]) for k, v in balances(res).items()}
    turnover = sum(
        abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])]
        for r in pos_rows
    )
    return {
        "wallets": w,
        "fees": [(int(r["currency"]), int(r["count"])) for r in fee_rows],
        "turnover": int(turnover),
        "lots": int(pos_rows[-1]["after_lots"]),
        "nav": float(res.nav),
    }


def _compare(got: dict, exp: dict):
    assert got == exp, (got, exp)


@pytest.mark.parametrize("as_of,exp_fx", [
    (14, 3.0),
    (15, 5.0),
    (20, 5.0),
])
def test_ag248_h1_h2_opposite_fees_late_fx_no_future_leak(as_of: int, exp_fx: float):
    r9 = _extract(_run(as_of=as_of, future_fx=9.0))
    r99 = _extract(_run(as_of=as_of, future_fx=99.0))
    exp = {
        "wallets": {(0, 0): 1000, (0, 2): 27},
        "fees": [(2, 5), (2, -2)],
        "turnover": 400,
        "lots": 4,
        "nav": 1000.0 + 27.0 * exp_fx,
    }
    _compare(r9, exp)
    _compare(r99, exp)
    with pytest.raises(AssertionError):
        _compare({**r9, "wallets": {(0, 0): 1000, (0, 2): 28}}, exp)
    with pytest.raises(AssertionError):
        _compare({**r9, "fees": [(2, 5), (0, -2)]}, exp)
    _record({
        "round": "AG248",
        "tag": "ENGINE",
        "as_of": as_of,
        "fx": exp_fx,
        "got": {**r9, "wallets": {str(k): v for k, v in r9["wallets"].items()}},
    })


@pytest.mark.parametrize("future_fx", [9.0, 99.0])
def test_ag248_h3_future_fx_applies_only_at_or_after_avail_25(future_fx: float):
    got = _extract(_run(as_of=25, future_fx=future_fx))
    exp = {
        "wallets": {(0, 0): 1000, (0, 2): 27},
        "fees": [(2, 5), (2, -2)],
        "turnover": 400,
        "lots": 4,
        "nav": 1000.0 + 27.0 * future_fx,
    }
    _compare(got, exp)
    _record({"round": "AG248", "tag": "ENGINE", "as_of": 25, "future_fx": future_fx, "nav": got["nav"]})
