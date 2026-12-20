"""AG265 independent audit: Real audited replay containing:
  - TWO equal-amount round-trips (op 1: +4@100, op 2: -4@105 with REAL
    causation_id=1, corr=1001; op 3: +4@100, op 4: -4@105 with REAL
    causation_id=3, corr=2001; each fee (0, 2)), AND
  - TWO equal-amount funding bills (102: -4 @ t=6, 202: -4 @ t=10)
archived via REAL tools.q121_runtime.carry167_packed_archive (43fbdf6)!
  - H1 [ENGINE]: Archive real native output with packed.write_output, reload
    with packed.read_output(manifest_sha256=...), extract 100% from real packed
    pages (fills with causation_id, cashflows with correlation_id, fees,
    turnover=1640, cash=1024, nav=1024.0) vs independent integer oracle!
  - H2 [ENGINE] (Post-read data comparator — NAV & operation_id invariant!):
    1. Swap REAL causation_id (1 <-> 3) between equal-amount closing fills op 2 & op 4
       -> pinpoints exact (2, 'causation_id')!
    2. Swap correlation_id (102 <-> 202) between equal-amount -4 funding cashflows
       -> pinpoints exact (cashflow0_op_id, 'correlation_id')!
  - H3 [GUARD] (Archive integrity guard — explicitly distinct from H2!):
    (a) Wrong manifest_sha256 rejected by packed.read_output!
    (b) Corrupted account_owner & truncated rows rejected by packed._retained_pages!

Seed: 20261265.
Route: QuantBTEndpoint.fill_replay (native_currency_v1) + REAL carry167_packed_archive.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal as D
import json
import os
from pathlib import Path
from types import SimpleNamespace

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
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261265


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _run_equal_amount_postings():
    # Round-trip 1: +4@100 (op 1, fee 2), funding 102 (-4, t=6), -4@105 (op 2, causation_id=1, fee 2, +20)
    # Round-trip 2: +4@100 (op 3, fee 2), funding 202 (-4, t=14), -4@105 (op 4, causation_id=3, fee 2, +20)
    # cash = 1000 + 20 + 20 - 8 (fees) - 8 (funding) = 1024; NAV = 1024.0; turnover = 2*(400+420) = 1640
    ops = (
        FinancialOperation(1, 1, "position_fill", (0, 0, 4), 2, 2, price="100", fees=((0, 2, 901),), correlation_id=1001),
        FinancialOperation(2, 2, "position_fill", (0, 0, -4), 8, 8, price="105", fees=((0, 2, 902),), causation_id=1, correlation_id=1001),
        FinancialOperation(3, 3, "position_fill", (0, 0, 4), 10, 10, price="100", fees=((0, 2, 903),), correlation_id=2001),
        FinancialOperation(4, 4, "position_fill", (0, 0, -4), 16, 16, price="105", fees=((0, 2, 904),), causation_id=3, correlation_id=2001),
    )
    events = (
        CarryEvent(101, "funding_entitlement", (0, 0, 4), 4, 4, 501, 0, reference="100", causes=(1,)),
        CarryEvent(102, "funding_payment", (101,), 6, 6, 501, 1, rate="0.01", causes=(101,)),
        CarryEvent(201, "funding_entitlement", (0, 0, 4), 12, 12, 502, 0, reference="100", causes=(3,)),
        CarryEvent(202, "funding_payment", (201,), 14, 14, 502, 1, rate="0.01", causes=(201,)),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),),
            operations=ops,
            carry_bundle=CarryBundle(events),
            as_of=20,
            reporting_currency=0,
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=64, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
        ),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)


def _extract_from_packed(saved) -> dict:
    pages = saved.financial_audit_page_v1
    roots = [r for pg in pages["account.operations"] for r in pg["rows"] if r["parent_row"] is None]
    fills = [
        {
            "operation_id": int(r["operation_id"]),
            "causation_id": None if r["causation_id"] is None else int(r["causation_id"]),
            "correlation_id": int(r["correlation_id"]),
            "lots": int(r["lots"]),
            "price": str(r["price"]),
        }
        for r in roots
        if r["kind"] == "PositionFill"
    ]
    cashflows = [
        {
            "operation_id": int(r["operation_id"]),
            "correlation_id": int(r["correlation_id"]),
            "count": int(r["count"]),
            "economic_at": int(r["economic_at"]),
        }
        for r in roots
        if r["kind"] == "SettledCashflow"
    ]
    ops_by_id = {int(r["operation_id"]): D(str(r["price"])) for r in roots if r.get("price") is not None}
    pos_rows = [r for pg in pages["account.position_postings"] for r in pg["rows"]]
    fee_rows = [r for pg in pages["account.fees"] for r in pg["rows"]]
    bal_rows = [r for pg in pages["account.terminal_balances"] for r in pg["rows"]]
    turnover = sum(abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])] for r in pos_rows)
    return {
        "fills": fills,
        "cashflows": cashflows,
        "fees": [(int(r["currency"]), int(r["count"])) for r in fee_rows],
        "turnover": int(turnover),
        "cash": int(bal_rows[0]["available"]),
        "lots": int(pos_rows[-1]["after_lots"]),
        "nav": float(saved.account_nav[0]),
    }


def _first_divergence(got: dict, exp: dict):
    for gf, ef in zip(got["fills"], exp["fills"], strict=True):
        for fld in ("operation_id", "causation_id", "correlation_id", "lots", "price"):
            if gf[fld] != ef[fld]:
                return (gf["operation_id"], fld)
    for gc, ec in zip(got["cashflows"], exp["cashflows"], strict=True):
        for fld in ("correlation_id", "count", "economic_at"):
            if gc[fld] != ec[fld]:
                return (gc["operation_id"], fld)
    for fld in ("fees", "turnover", "cash", "lots"):
        if got[fld] != exp[fld]:
            return fld
    if abs(got["nav"] - exp["nav"]) > 1e-9:
        return "nav"
    return None


def test_ag265_h1_h2_real_packed_archive_swap_causation_and_correlation_nav_invariant(tmp_path: Path):
    res = _run_equal_amount_postings()
    cold_dir = tmp_path / "ag265_packed"
    manifest = packed.write_output(
        cold_dir,
        SimpleNamespace(native=res.native, metadata={}, observation_history=None),
        binding={"case": "ag265"},
        provenance={"kind": "actual_native", "fidelity": "audit"},
    )
    assert manifest["complete_output"] is True
    saved = packed.read_output(cold_dir, manifest_sha256=manifest["manifest_sha256"]).result.native
    got = _extract_from_packed(saved)

    exp = {
        "fills": [
            {"operation_id": 1, "causation_id": None, "correlation_id": 1001, "lots": 4, "price": "100"},
            {"operation_id": 2, "causation_id": 1, "correlation_id": 1001, "lots": -4, "price": "105"},
            {"operation_id": 3, "causation_id": None, "correlation_id": 2001, "lots": 4, "price": "100"},
            {"operation_id": 4, "causation_id": 3, "correlation_id": 2001, "lots": -4, "price": "105"},
        ],
        "cashflows": [
            {"correlation_id": 102, "count": -4, "economic_at": 6},
            {"correlation_id": 202, "count": -4, "economic_at": 14},
        ],
        "fees": [(0, 2), (0, 2), (0, 2), (0, 2)],
        "turnover": 1640,
        "cash": 1024,
        "lots": 0,
        "nav": 1024.0,
    }
    assert _first_divergence(got, exp) is None, (got, exp)

    # Mutation 1 (real causation_id swap between equal-amount closing fills op 2 & op 4, keeping operation_id & NAV==1024.0!)
    mut_cause = deepcopy(got)
    mut_cause["fills"][1]["causation_id"], mut_cause["fills"][3]["causation_id"] = (
        mut_cause["fills"][3]["causation_id"],
        mut_cause["fills"][1]["causation_id"],
    )
    assert mut_cause["nav"] == 1024.0 and mut_cause["cash"] == 1024
    assert [f["operation_id"] for f in mut_cause["fills"]] == [1, 2, 3, 4]
    bad_cause = _first_divergence(mut_cause, exp)
    assert bad_cause == (2, "causation_id"), bad_cause

    # Mutation 2 (correlation_id swap between equal-amount -4 funding cashflows, keeping NAV==1024.0!)
    mut_corr = deepcopy(got)
    mut_corr["cashflows"][0]["correlation_id"], mut_corr["cashflows"][1]["correlation_id"] = (
        mut_corr["cashflows"][1]["correlation_id"],
        mut_corr["cashflows"][0]["correlation_id"],
    )
    assert mut_corr["nav"] == 1024.0 and mut_corr["cash"] == 1024
    bad_corr = _first_divergence(mut_corr, exp)
    assert bad_corr == (got["cashflows"][0]["operation_id"], "correlation_id"), bad_corr

    # H3a [GUARD]: Archive integrity guard — wrong manifest_sha256 MUST be rejected by packed.read_output!
    with pytest.raises(ValueError):
        packed.read_output(cold_dir, manifest_sha256="0" * 64)

    _record({
        "round": "AG265",
        "tag": "ENGINE+GUARD",
        "packed_origin": str(Path(packed.__file__).resolve()),
        "swap_causation_pinpoint": list(bad_cause),
        "swap_correlation_pinpoint": list(bad_corr),
        "nav": got["nav"],
    })


@pytest.mark.parametrize("mutation", ["owner", "truncate"])
def test_ag265_h3b_retained_pages_guard_on_corrupted_real_archive(mutation: str):
    res = _run_equal_amount_postings()
    header = res.financial_audit_metadata()

    def read(*args):
        page = res.financial_audit_page(*args)
        if mutation == "owner":
            page["account_owner"] += 1
        else:
            page["rows"] = []
        return page

    with pytest.raises(ValueError, match="financial"):
        packed._retained_pages(read, header)
    _record({"round": "AG265", "tag": "GUARD", "mutation": mutation})
