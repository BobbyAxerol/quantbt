"""AG253 independent audit: Zero-crossing fill schedule with BOTH a rebate in
ccy=0 ((0, -2)) and a foreign-currency fee in ccy=1 ((1, 4)) alongside a ccy=0
fee of identical count ((0, 4)), archived via REAL carry167_packed_archive
(write_output / read_output(manifest_sha256=...)) with small pagination!
Swap the two count=4 fee rows (ccy=0 vs ccy=1) in a deep copy of the REAL
packed archive pages, verifying the comparator pinpoints exact (row_idx, 'currency')!
Also checks packed._retained_pages guards on corrupted owner & truncated rows.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261253.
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
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261253


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _run():
    # Opening: ccy=0 -> 1000, ccy=1 -> 20 (FX: ccy0=1, ccy1=3; mark=100)
    # op1 (t=2): +2@100, fee (0, 4, 901)
    # op2 (t=4): -5@103, rebate (0, -2, 902) -> crosses zero! realized=+6, lots=-3@103
    # op3 (t=6): +3@101, foreign fee (1, 4, 903) -> closes short! realized=+6, total realized=+12, lots=0
    # Balances: ccy=0 -> 1000 - 4 + 6 + 2 + 6 = 1010; ccy=1 -> 20 - 4 = 16
    # NAV = 1010 + 16*3 = 1058.0; turnover = 200 + 515 + 303 = 1018
    ops = (
        FinancialOperation(1, 1, "position_fill", (0, 0, 2), 2, 2, price="100", fees=((0, 4, 901),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, -5), 4, 4, price="103", fees=((0, -2, 902),)),
        FinancialOperation(3, 3, "position_fill", (0, 0, 3), 6, 6, price="101", fees=((1, 4, 903),)),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), (0, 1, (20, 0, 0, 0, 0, 0, 0))),
            operations=ops,
            as_of=10,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000), FinancialPrice(3.0, 0, 0, maximum_age_ns=1000)),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),),
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=64, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=64, maximum_auxiliary_rows=128,
        ),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)


def _extract_from_packed(saved) -> dict:
    pages = saved.financial_audit_page_v1
    ops = [r for pg in pages["account.operations"] for r in pg["rows"] if r["parent_row"] is None]
    ops_by_id = {int(r["operation_id"]): D(str(r["price"])) for r in ops if r.get("price") is not None}
    pos_rows = [r for pg in pages["account.position_postings"] for r in pg["rows"]]
    fee_rows = [r for pg in pages["account.fees"] for r in pg["rows"]]
    bal_rows = [r for pg in pages["account.terminal_balances"] for r in pg["rows"]]
    turnover = sum(abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])] for r in pos_rows)
    return {
        "fees": [
            {"operation_row": int(r["operation_row"]), "currency": int(r["currency"]), "count": int(r["count"])}
            for r in fee_rows
        ],
        "wallets": {int(r["currency"]): int(r["available"]) for r in bal_rows},
        "lots": int(pos_rows[-1]["after_lots"]),
        "realized": int(pos_rows[-1]["after_realized_native_count"]),
        "turnover": int(turnover),
        "nav": float(saved.account_nav[0]),
    }


def _first_divergence(got: dict, exp: dict):
    for i, (gf, ef) in enumerate(zip(got["fees"], exp["fees"], strict=True)):
        for fld in ("operation_row", "currency", "count"):
            if gf[fld] != ef[fld]:
                return (i, fld)
    for fld in ("wallets", "lots", "realized", "turnover"):
        if got[fld] != exp[fld]:
            return fld
    if abs(got["nav"] - exp["nav"]) > 1e-9:
        return "nav"
    return None


def test_ag253_h1_h2_zero_crossing_rebate_foreign_fee_real_packed_swap_mutation(tmp_path: Path):
    res = _run()
    # Also confirm small-page pagination works on live native object (limit=1 -> 3 pages for 3 fee rows)
    p0 = res.financial_audit_page("account.fees", 0, 1)
    assert len(p0["rows"]) == 1 and p0["next_start"] == 1

    cold_dir = tmp_path / "ag253_packed"
    manifest = packed.write_output(
        cold_dir,
        SimpleNamespace(native=res.native, metadata={}, observation_history=None),
        binding={"case": "ag253"},
        provenance={"kind": "actual_native", "fidelity": "audit"},
    )
    assert manifest["complete_output"] is True
    saved = packed.read_output(cold_dir, manifest_sha256=manifest["manifest_sha256"]).result.native
    got = _extract_from_packed(saved)

    exp = {
        "fees": [
            {"operation_row": 0, "currency": 0, "count": 4},
            {"operation_row": 1, "currency": 0, "count": -2},
            {"operation_row": 2, "currency": 1, "count": 4},
        ],
        "wallets": {0: 1010, 1: 16},
        "lots": 0,
        "realized": 12,
        "turnover": 1018,
        "nav": 1058.0,
    }
    # Assert strictly distinct operation rows for the 3 fee rows (no hardcoded row index assumption)
    assert len({f["operation_row"] for f in got["fees"]}) == 3
    assert _first_divergence(got, exp) is None, (got, exp)

    # Swap the two count=4 fee rows (currency 0 vs currency 1) while keeping counts identical!
    mut = deepcopy(got)
    mut["fees"][0]["currency"], mut["fees"][2]["currency"] = mut["fees"][2]["currency"], mut["fees"][0]["currency"]
    assert _first_divergence(mut, exp) == (0, "currency")

    _record({"round": "AG253", "tag": "ENGINE", "got": got, "swap_pinpoint": list(_first_divergence(mut, exp))})


@pytest.mark.parametrize("mutation", ["owner", "truncate"])
def test_ag253_h3_retained_pages_guard_on_corrupted_real_archive(mutation: str):
    res = _run()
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
    _record({"round": "AG253", "tag": "GUARD", "mutation": mutation})
