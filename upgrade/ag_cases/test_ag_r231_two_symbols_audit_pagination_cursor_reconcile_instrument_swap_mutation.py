"""AG231 independent audit: Two instruments (0, 1) with fills, fees, and funding
archived via REAL carry167_packed_archive (loaded from TOOLS b1fa811). Paginate
EVERY audit section using limit=1 following next_start cursors until complete;
reconcile per-instrument fills/fees/funding/cash/UPL/NAV strictly from REAL
packed pages vs independent integer oracle. Mutate ONE row's instrument (0 -> 1)
while keeping total cash identical and assert comparator pinpoints (0, 'instrument').
Also verify packed._retained_pages guards on owner/truncate/oversize/partial,
and check duplicate local source_event_id contract.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261231.
Route: QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit')
       + tools.q121_runtime.carry167_packed_archive (real write_output/read_output).
"""
from __future__ import annotations

from copy import deepcopy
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

SEED = 20261231


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _make_request(*, source_ids: tuple[int, int] = (101, 102)):
    plan = FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=128,
        maximum_position_postings=64,
        maximum_state_cells=64,
        maximum_auxiliary_rows=128,
    )
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(
                FinancialInstrument(settlement=0, quantity_quantum="1"),
                FinancialInstrument(settlement=0, quantity_quantum="1"),
            ),
            opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
            operations=(
                FinancialOperation(1, source_ids[0], "position_fill", (0, 0, 2), 2, 2, price="100", fees=((0, 1, 901),)),
                FinancialOperation(2, source_ids[1], "position_fill", (0, 1, 3), 3, 3, price="50", fees=((0, 2, 902),)),
            ),
            carry_bundle=CarryBundle((
                CarryEvent(501, "funding_entitlement", (0, 0, 2), 4, 4, 501, 0, reference="100"),
                CarryEvent(502, "funding_payment", (501,), 5, 5, 502, 0, received_at=5, rate="0.01", causes=(501,)),
                CarryEvent(503, "funding_entitlement", (0, 1, 3), 4, 4, 503, 0, reference="50"),
                CarryEvent(504, "funding_payment", (503,), 5, 5, 504, 0, received_at=5, rate="0.02", causes=(503,)),
            )),
            as_of=10,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(105.0, 0, 0, maximum_age_ns=100), FinancialPrice(52.0, 0, 0, maximum_age_ns=100)),
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=plan,
    )


def _first_pos_diff(got_rows: list[dict], exp_rows: list[dict]) -> tuple[int, str] | None:
    for idx, (g, e) in enumerate(zip(got_rows, exp_rows, strict=True)):
        for k in ("operation_id", "source_event_id", "instrument", "after_lots", "after_average_entry"):
            if g[k] != e[k]:
                return (idx, k)
    return None


def _paginate_all(live, header: dict) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for section, total in header["sections"].items():
        pages = []
        cursor: int | None = 0
        while cursor is not None:
            pg = live.financial_audit_page(section, cursor, limit=1)
            pages.append(pg)
            assert pg["section"] == section
            assert pg["account_owner"] == header["account_owner"]
            assert pg["account_generation"] == header["account_generation"]
            if pg["section_complete"]:
                assert pg["next_start"] is None
                cursor = None
            else:
                assert pg["next_start"] == cursor + 1
                cursor = int(pg["next_start"])
        assert len(pages) == max(1, total)
        out[section] = pages
    return out


def test_ag231_h1_h2_two_symbols_real_packed_pagination_and_instrument_swap_mutation(tmp_path: Path):
    req = _make_request(source_ids=(101, 102))
    live = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)
    header = live.financial_audit_metadata()

    cold_dir = tmp_path / "cold"
    manifest = packed.write_output(
        cold_dir,
        SimpleNamespace(native=live.native, metadata={}, observation_history=None),
        binding={"case": "ag231"},
        provenance={"kind": "actual_native", "fidelity": "audit"},
    )
    assert manifest["complete_output"] is True
    saved = packed.read_output(cold_dir, manifest_sha256=manifest["manifest_sha256"]).result.native

    # Every section header & page matches REAL cursor pagination bit-for-bit!
    assert saved.financial_audit_metadata_v1 == header
    live_pages = _paginate_all(live, header)
    saved_pages = saved.financial_audit_page_v1
    assert set(saved_pages) == set(header["sections"])
    assert saved_pages == live_pages

    # Extract 100% from REAL packed archive pages (ZERO expected values in extraction).
    pos_rows = [r for pg in saved_pages["account.position_postings"] for r in pg["rows"]]
    fee_rows = [r for pg in saved_pages["account.fees"] for r in pg["rows"]]
    fund_rows = [r for pg in saved_pages["carry.funding_payments"] for r in pg["rows"]]
    term_bal = [r for pg in saved_pages["account.terminal_balances"] for r in pg["rows"]]
    term_pos = [r for pg in saved_pages["account.terminal_positions"] for r in pg["rows"]]

    # Independent integer oracle:
    # cash = 10000 - fee(1) - fee(2) - fund_0(2*100*0.01=2) - fund_1(3*50*0.02=3) = 9992
    # UPL  = 2*(105-100) + 3*(52-50) = 10 + 6 = 16 -> NAV = 10008.0
    exp_pos = [
        {"operation_id": 1, "source_event_id": 101, "instrument": 0, "after_lots": 2, "after_average_entry": 100.0},
        {"operation_id": 2, "source_event_id": 102, "instrument": 1, "after_lots": 3, "after_average_entry": 50.0},
    ]
    assert _first_pos_diff(pos_rows, exp_pos) is None, (pos_rows, exp_pos)
    assert sorted((int(r["currency"]), int(r["count"])) for r in fee_rows) == [(0, 1), (0, 2)]
    assert sorted(int(r["amount"]) for r in fund_rows) == [-3, -2]
    assert [(int(r["account"]), int(r["currency"]), int(r["available"]), int(r["reserved"])) for r in term_bal] == [(0, 0, 9992, 0)]
    assert sorted((int(r["instrument"]), int(r["lots"])) for r in term_pos) == [(0, 2), (1, 3)]
    assert float(saved.account_nav[0]) == pytest.approx(10008.0, abs=1e-9)

    # Mutate ONE row's instrument (0 -> 1) keeping total cash 9992 identical!
    mutated = deepcopy(pos_rows)
    mutated[0]["instrument"] = 1
    assert int(term_bal[0]["available"]) == 9992
    assert _first_pos_diff(mutated, exp_pos) == (0, "instrument")

    _record({
        "round": "AG231",
        "tag": "ENGINE",
        "sections_count": len(header["sections"]),
        "manifest_sha256": manifest["manifest_sha256"],
        "cash": int(term_bal[0]["available"]),
        "nav": float(saved.account_nav[0]),
        "instrument_swap_detected": _first_pos_diff(mutated, exp_pos),
    })


def test_ag231_h3_same_local_source_event_id_contract():
    # Engine contract guard: distinct operations across distinct instruments MUST NOT
    # reuse the same local source_event_id=101 (raises ValueError DuplicateConflict).
    req = _make_request(source_ids=(101, 101))
    with pytest.raises(ValueError, match=r"DuplicateConflict; failed_operation=Some\(2\)"):
        QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)
    _record({"round": "AG231", "tag": "GUARD", "case": "same_local_source_event_id_rejected", "error": "DuplicateConflict"})


@pytest.mark.parametrize("mutation", ["owner", "truncate", "oversize", "partial"])
def test_ag231_h3_retained_pages_guard_rejects_corrupted_archive_page(mutation: str):
    req = _make_request()
    live = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)
    header = live.financial_audit_metadata()
    if mutation == "oversize":
        header["sections"]["account.fees"] = 4097
    if mutation == "partial":
        header["capture_status"] = "PARTIAL"

    def read(*args):
        assert mutation in ("owner", "truncate")
        page = live.financial_audit_page(*args)
        if mutation == "owner":
            page["account_owner"] += 1
        else:
            page["rows"] = []
        return page

    with pytest.raises(ValueError, match="financial"):
        packed._retained_pages(read, header)
    _record({"round": "AG231", "tag": "GUARD", "mutation": mutation})
