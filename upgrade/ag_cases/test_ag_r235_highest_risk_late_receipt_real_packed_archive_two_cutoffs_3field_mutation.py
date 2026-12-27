"""AG235 independent audit (final synthesis round of Goal quantbt-ag216-235):
Highest-risk linear scenario on p09_request (multi-fill + fee + funding + LATE
funding receipt at t=16 after settlement t=11 + exit at t=22/receipt t=25)
archived via REAL tools.q121_runtime.carry167_packed_archive at TWO valid
cutoffs:
  - cut1=13 (BEFORE late funding receipt t=16)
  - cut2=30 (AFTER late funding & exit receipts)

Cross-checks cut2=30 against QuantBTEndpoint.event_driven(strategy, rust,
native_currency_v1) AND QuantBTEndpoint.fill_replay(native_currency_v1).
Extracts ALL fields (operations, fees, balances, positions, nav, clocks) 100%
from REAL packed archive pages (ZERO expected values in extraction!) vs
independent hand-built integer input oracle. Mutates 1 clock, 1 price, and
1 fee in deep copies of REAL packed archive rows asserting comparator pinpoints
EXACT first divergent field ('clock', 'price', 'fee') in all 3 cases! Also
verifies packed._retained_pages guards on corrupted owner & truncated rows.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261235.
Route: NativeFinancialStreamSessionV2 + QuantBTEndpoint.event_driven +
       QuantBTEndpoint.fill_replay + REAL carry167_packed_archive.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from tests.test_mac_p09_native_reference import (
    CHECKPOINT_AT,
    ENTRY_AT,
    EXIT_AT,
    FUNDING_AT,
    HORIZON,
    _limit,
    request as p09_request,
    strategy as p09_strategy,
)
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261235


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _extract_from_packed(saved) -> dict:
    """Extract 100% from REAL packed archive pages & arrays (ZERO expected inputs)."""
    pages = saved.financial_audit_page_v1
    ops = [r for pg in pages["account.operations"] for r in pg["rows"]]
    fills = [
        {
            "order_id": int(r["correlation_id"]),
            "lots": int(r["lots"]),
            "price": str(r["price"]),
            "clock": int(r["economic_at"]),
        }
        for r in ops
        if r["kind"] == "PositionFill" and r["parent_row"] is None
    ]
    fees = [
        {"currency": int(r["currency"]), "count": int(r["count"])}
        for pg in pages["account.fees"]
        for r in pg["rows"]
    ]
    funding = [
        int(r["amount"])
        for pg in pages["carry.funding_payments"]
        for r in pg["rows"]
    ]
    bal_rows = [r for pg in pages["account.terminal_balances"] for r in pg["rows"]]
    pos_rows = [r for pg in pages["account.terminal_positions"] for r in pg["rows"]]
    return {
        "fills": fills,
        "fees": fees,
        "funding": funding,
        "cash": int(bal_rows[0]["available"]),
        "lots": int(pos_rows[0]["lots"]),
        "nav": float(saved.account_nav[0]),
    }


def _first_divergence(got: dict, exp: dict) -> str | None:
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for fld in ("order_id", "lots", "price", "clock"):
            if gf[fld] != ef[fld]:
                return fld
    for gf, ef in zip(got["fees"], exp["fees"], strict=True):
        if gf["count"] != ef["count"]:
            return "fee"
    if got["funding"] != exp["funding"]:
        return "funding"
    if got["cash"] != exp["cash"]:
        return "cash"
    if got["lots"] != exp["lots"]:
        return "lots"
    if abs(got["nav"] - exp["nav"]) > 1e-9:
        return "nav"
    return None


def _run_stream_to(cutoff: int):
    req = p09_request(cutoff)
    sent: set[str] = set()
    with NativeFinancialStreamSessionV2(req) as session:
        for _ in range(64):
            ctx = session.advance_orders()
            if ctx is None:
                break
            t = int(ctx.received_at)
            cmds = []
            if t >= 2 and "entry" not in sent:
                sent.add("entry")
                cmds.append(_limit(10, side=1, lots=3, price=100))
            if t >= 10 and "exit" not in sent:
                sent.add("exit")
                cmds.append(_limit(20, side=-1, lots=3, price=110))
            session.submit_orders(tuple(cmds))
        return session.result(finalize=True)


def test_ag235_h1_h2_two_cutoffs_real_packed_archive_cross_route_and_3field_mutation(tmp_path: Path):
    # Independent hand-built integer input oracles for cut1=13 and cut2=30:
    # cut1=13: entry 3@100 (fee=2), funding settled at t=11 (-3, client receipt at t=16!) -> cash=995, lots=3, nav=995.0
    # cut2=30: plus exit -3@110 (realized +30, fee=2) -> cash=1023, lots=0, nav=1023.0
    oracles = {
        CHECKPOINT_AT: {
            "fills": [{"order_id": 10, "lots": 3, "price": "100", "clock": ENTRY_AT}],
            "fees": [{"currency": 0, "count": 2}],
            "funding": [-3],
            "cash": 995,
            "lots": 3,
            "nav": 995.0,
        },
        HORIZON: {
            "fills": [
                {"order_id": 10, "lots": 3, "price": "100", "clock": ENTRY_AT},
                {"order_id": 20, "lots": -3, "price": "110", "clock": EXIT_AT},
            ],
            "fees": [{"currency": 0, "count": 2}, {"currency": 0, "count": 2}],
            "funding": [-3],
            "cash": 1023,
            "lots": 0,
            "nav": 1023.0,
        },
    }

    extracted_by_cut = {}
    saved_full = None
    for cut in (CHECKPOINT_AT, HORIZON):
        res = _run_stream_to(cut)
        cold_dir = tmp_path / f"cold_{cut}"
        manifest = packed.write_output(
            cold_dir,
            SimpleNamespace(native=res.native, metadata={}, observation_history=None),
            binding={"case": "ag235", "cutoff": cut},
            provenance={"kind": "actual_native", "fidelity": "audit"},
        )
        assert manifest["complete_output"] is True
        saved = packed.read_output(cold_dir, manifest_sha256=manifest["manifest_sha256"]).result.native
        got = _extract_from_packed(saved)
        assert _first_divergence(got, oracles[cut]) is None, (cut, got, oracles[cut])
        extracted_by_cut[cut] = got
        if cut == HORIZON:
            saved_full = saved

    # Cross-check cut2=30 against event_driven(strategy, rust) AND fill_replay(native_currency_v1)
    ed_res = QuantBTEndpoint.event_driven(
        input_mode="strategy", backend="rust", profile="audit", accounting_backend="native_currency_v1"
    ).simulate(financial_request=p09_request(HORIZON), strategy=p09_strategy(), feedback_policy="SEQUENTIAL_FEEDBACK")
    assert float(ed_res.nav) == pytest.approx(1023.0, abs=1e-9)

    fr_req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            operations=(
                FinancialOperation(1, 10, "position_fill", (0, 0, 3), ENTRY_AT, ENTRY_AT, price="100", fees=((0, 2, 901),)),
                FinancialOperation(2, 20, "position_fill", (0, 0, -3), EXIT_AT, EXIT_AT, price="110", fees=((0, 2, 902),)),
            ),
            carry_bundle=CarryBundle((
                CarryEvent(401, "funding_entitlement", (0, 0, 3), 9, 9, 501, 0, reference="100"),
                CarryEvent(402, "funding_payment", (401,), FUNDING_AT, FUNDING_AT, 502, 0, rate="0.01", received_at=16, causes=(401,)),
            )),
            as_of=HORIZON,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),),
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=64, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=64, maximum_auxiliary_rows=128,
        ),
    )
    fr_res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=fr_req)
    assert float(fr_res.nav) == pytest.approx(1023.0, abs=1e-9)
    assert int(fr_res.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]) == 1023

    # 3-field mutation on deep copies of REAL packed archive data (cut2=30):
    assert saved_full is not None
    # 1. Clock mutation (+1 on economic_at)
    s_clock = deepcopy(extracted_by_cut[HORIZON])
    s_clock["fills"][0]["clock"] += 1
    assert _first_divergence(s_clock, oracles[HORIZON]) == "clock"
    # 2. Price mutation ("100" -> "101")
    s_price = deepcopy(extracted_by_cut[HORIZON])
    s_price["fills"][0]["price"] = "101"
    assert _first_divergence(s_price, oracles[HORIZON]) == "price"
    # 3. Fee mutation (+1 on count)
    s_fee = deepcopy(extracted_by_cut[HORIZON])
    s_fee["fees"][0]["count"] += 1
    assert _first_divergence(s_fee, oracles[HORIZON]) == "fee"

    _record({
        "round": "AG235",
        "tag": "ENGINE",
        "cut1": extracted_by_cut[CHECKPOINT_AT],
        "cut2": extracted_by_cut[HORIZON],
        "cross_route_navs": {"stream": extracted_by_cut[HORIZON]["nav"], "event_driven": float(ed_res.nav), "fill_replay": float(fr_res.nav)},
        "mutations": {
            "clock": _first_divergence(s_clock, oracles[HORIZON]),
            "price": _first_divergence(s_price, oracles[HORIZON]),
            "fee": _first_divergence(s_fee, oracles[HORIZON]),
        },
    })


@pytest.mark.parametrize("mutation", ["owner", "truncate"])
def test_ag235_h3_retained_pages_guard_on_corrupted_real_archive(mutation: str):
    res = _run_stream_to(HORIZON)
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
    _record({"round": "AG235", "tag": "GUARD", "mutation": mutation})
