"""AG275 independent audit: Close and reopen position on the SAME symbol between
TWO equal-amount funding bills (-4 each), reading the new epoch from REAL
`tools.q121_runtime.carry167_packed_archive` (43fbdf6)!
Swap `parent`/`causation_id` OR `entitlement` between the two bills/fills while
keeping `correlation_id` and `NAV=1024.0` identical -> comparator pinpoints the
exact first wrong row. Explicitly separate corrupted manifest / blob archive
guards from post-read data mutation!

Hypotheses:
  - H1 [ENGINE]: Real audited replay (Epoch 1: +4@100 op 1 -> ent 101 / bill 102
    (-4) -> close -4@105 op 2 causation_id=1; position returns to 0; Epoch 2 reopen
    same symbol 0: +4@100 op 3 -> ent 201 / bill 202 (-4) -> close -4@105 op 4
    causation_id=3) archived via REAL `carry167_packed_archive.write_output` and
    reloaded via `read_output(manifest_sha256=...)`. Verify `packed.__file__`
    resolves inside `causal-execution-conformance` (43fbdf6). Extract 100% from
    real packed pages vs independent integer oracle (`cash=1024`, `NAV=1024.0`,
    `turnover=1640`, position `0->4->0->4->0`, entitlements `(101, 201)`).
  - H2 [ENGINE — Post-read data mutation, SEPARATE from archive corruption!]:
    (a) Swap `entitlement` (`101 <-> 201`) between the two equal-amount -4 funding
        bills 102 & 202 keeping `correlation_id`, `amount=-4`, `cash=1024`, `NAV=1024.0`
        -> pinpoints `("funding_payment", 102, "entitlement")`!
    (b) Swap `causation_id` (`1 <-> 3`) between closing fills op 2 & op 4 keeping
        `operation_id`, `correlation_id`, and `NAV=1024.0` -> pinpoints
        `("fill", 2, "causation_id")`!
  - H3 [GUARD — Corrupted archive / manifest guards, SEPARATE from H2!]:
    (a) Wrong `manifest_sha256` rejected by `packed.read_output`.
    (b) Flipped byte in an archived `.blob` payload on disk rejected by `packed.read_output`.
    (c) Corrupted `_retained_pages` (`account_owner` tamper & row truncation)
        rejected with `ValueError("financial")`.

Seed: 20261275.
Route: QuantBTEndpoint.fill_replay (native_currency_v1) + REAL carry167_packed_archive (43fbdf6).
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

SEED = 20261275


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _run_two_epochs_same_symbol():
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
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=req
    )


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
    entitlements = [
        int(r["entitlement_id"])
        for pg in pages["carry.entitlements"]
        for r in pg["rows"]
    ]
    funding_payments = [
        {
            "payment_id": int(r["payment_id"]),
            "entitlement": int(r["entitlement"]),
            "amount": int(r["amount"]),
        }
        for pg in pages["carry.funding_payments"]
        for r in pg["rows"]
    ]
    pos_rows = [r for pg in pages["account.position_postings"] for r in pg["rows"]]
    pos_trace = [(int(r["before_lots"]), int(r["after_lots"])) for r in pos_rows]
    ops_by_id = {int(r["operation_id"]): D(str(r["price"])) for r in roots if r.get("price") is not None}
    turnover = sum(
        abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])]
        for r in pos_rows
    )
    fee_rows = [r for pg in pages["account.fees"] for r in pg["rows"]]
    bal_rows = [r for pg in pages["account.terminal_balances"] for r in pg["rows"]]
    return {
        "fills": fills,
        "pos_trace": pos_trace,
        "entitlements": entitlements,
        "funding_payments": funding_payments,
        "fees": [(int(r["currency"]), int(r["count"])) for r in fee_rows],
        "turnover": int(turnover),
        "cash": int(bal_rows[0]["available"]),
        "nav": float(saved.account_nav[0]),
    }


def _first_divergence(got: dict, exp: dict):
    for gf, ef in zip(got["fills"], exp["fills"], strict=True):
        for fld in ("operation_id", "causation_id", "correlation_id", "lots", "price"):
            if gf[fld] != ef[fld]:
                return ("fill", gf["operation_id"], fld)
    if got["pos_trace"] != exp["pos_trace"]:
        return "pos_trace"
    if got["entitlements"] != exp["entitlements"]:
        return "entitlements"
    for gp, ep in zip(got["funding_payments"], exp["funding_payments"], strict=True):
        for fld in ("payment_id", "entitlement", "amount"):
            if gp[fld] != ep[fld]:
                return ("funding_payment", gp["payment_id"], fld)
    for fld in ("fees", "turnover", "cash"):
        if got[fld] != exp[fld]:
            return fld
    if abs(got["nav"] - exp["nav"]) > 1e-9:
        return "nav"
    return None


def test_ag275_h1_h2_close_reopen_same_symbol_packed_swap_entitlement_and_parent(request, tmp_path: Path):
    packed_path = Path(packed.__file__).resolve()
    assert "causal-execution-conformance" in str(packed_path), packed_path

    res = _run_two_epochs_same_symbol()
    cold_dir = tmp_path / "ag275_packed"
    manifest = packed.write_output(
        cold_dir,
        SimpleNamespace(native=res.native, metadata={}, observation_history=None),
        binding={"case": "ag275"},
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
        "pos_trace": [(0, 4), (4, 0), (0, 4), (4, 0)],
        "entitlements": [101, 201],
        "funding_payments": [
            {"payment_id": 102, "entitlement": 101, "amount": -4},
            {"payment_id": 202, "entitlement": 201, "amount": -4},
        ],
        "fees": [(0, 2), (0, 2), (0, 2), (0, 2)],
        "turnover": 1640,
        "cash": 1024,
        "nav": 1024.0,
    }
    assert _first_divergence(got, exp) is None, (got, exp)

    # H2a [ENGINE]: Swap entitlement (101 <-> 201) between equal-amount -4 funding bills
    # while keeping payment_id/correlation_id, amount, cash, and NAV==1024.0 identical!
    mut_ent = deepcopy(got)
    mut_ent["funding_payments"][0]["entitlement"], mut_ent["funding_payments"][1]["entitlement"] = (
        mut_ent["funding_payments"][1]["entitlement"],
        mut_ent["funding_payments"][0]["entitlement"],
    )
    assert mut_ent["nav"] == 1024.0 and mut_ent["cash"] == 1024
    bad_ent = _first_divergence(mut_ent, exp)
    assert bad_ent == ("funding_payment", 102, "entitlement"), bad_ent

    # H2b [ENGINE]: Swap parent/causation_id (1 <-> 3) between equal-amount closing fills
    # while keeping operation_id, correlation_id, and NAV==1024.0 identical!
    mut_par = deepcopy(got)
    mut_par["fills"][1]["causation_id"], mut_par["fills"][3]["causation_id"] = (
        mut_par["fills"][3]["causation_id"],
        mut_par["fills"][1]["causation_id"],
    )
    assert mut_par["nav"] == 1024.0 and mut_par["cash"] == 1024
    bad_par = _first_divergence(mut_par, exp)
    assert bad_par == ("fill", 2, "causation_id"), bad_par

    _record({
        "test_id": request.node.nodeid,
        "round": "AG275",
        "tag": "ENGINE",
        "packed_origin": str(packed_path),
        "entitlement_swap_pinpoint": list(bad_ent),
        "parent_swap_pinpoint": list(bad_par),
        "nav": got["nav"],
    })


def test_ag275_h3a_corrupted_manifest_and_blob_archive_guards(request, tmp_path: Path):
    res = _run_two_epochs_same_symbol()
    cold_dir = tmp_path / "ag275_corrupt"
    manifest = packed.write_output(
        cold_dir,
        SimpleNamespace(native=res.native, metadata={}, observation_history=None),
        binding={"case": "ag275_corrupt"},
        provenance={"kind": "actual_native", "fidelity": "audit"},
    )
    # Guard 1: wrong manifest_sha256
    with pytest.raises(ValueError):
        packed.read_output(cold_dir, manifest_sha256="0" * 64)

    # Guard 2: corrupted .blob payload byte on disk (packed blobs are 0444 read-only)
    blobs = sorted((cold_dir / "blobs").glob("*.blob"))
    assert blobs, "expected packed blob files"
    raw = blobs[0].read_bytes()
    blobs[0].chmod(0o644)
    blobs[0].write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    with pytest.raises(ValueError, match="hash|mismatch|corrupt|encoded|checksum"):
        packed.read_output(cold_dir, manifest_sha256=manifest["manifest_sha256"])

    _record({"test_id": request.node.nodeid, "round": "AG275", "tag": "GUARD", "guard": "wrong_manifest_sha256_and_corrupted_blob"})


@pytest.mark.parametrize("mutation", ["owner", "truncate"])
def test_ag275_h3b_retained_pages_guard(request, mutation: str):
    res = _run_two_epochs_same_symbol()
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
    _record({"test_id": request.node.nodeid, "round": "AG275", "tag": "GUARD", "mutation": mutation})
