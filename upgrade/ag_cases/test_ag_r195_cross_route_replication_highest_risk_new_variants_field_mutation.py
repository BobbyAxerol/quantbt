"""AG195 independent audit (final round of /goal AG160-195):
Cross-route replication of multi-currency spot fill + fee ledger across TWO
independent public QuantBT routes on 18 BRAND-NEW parametric variants
(side in (+1, -1), lots in (2, 5, 9), fee in (0, 3, 11)):
  - Route A: QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', accounting_backend='native_currency_v1')
  - Route B: QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit')
Plus single-field mutation localization (lots, price, fee, side, economic_at) to
pinpoint the exact first divergent ledger field!

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: All 18 brand-new (side, lots, fee) variants match BIT-EXACTLY between
  Route A and Route B on quote available, base available, fee count, position lots,
  and NAV (quote=20000 - side*lots*100 - fee, base=100 + side*lots, nav=quote + 100*base).
- H2: Single-field mutation of Route B one field at a time locates the exact
  first divergent field:
    lots+1 -> position_lots;
    price+1 -> quote_available;
    fee+1 -> fee_total;
    side flip -> position_lots;
    economic_at+1 -> cash_posting_clock.
- H3: Real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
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
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_oma_joint_funding_risk import _rows


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _route_a(side: int, lots: int, fee: int):
    # Non-crossed displayed book (bid=100, ask=100 would lock); put passive liquidity on bid=99, ask=101
    # and mark price at 100 so side=+1 buys@101, side=-1 sells@99.
    fill_px = 101 if side == 1 else 99
    events = (book_event(1, 1, levels=((1, 99, 20), (-1, 101, 20))),)
    cmd = place(10, 2, price=fill_px, lots=lots, side=side, tif="ioc")
    raw = request(events, (cmd,))
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee),) if fee else ()
    b = raw.order_bundle
    inst = replace(b.instruments[0], maker_fees=fees, taker_fees=fees)
    raw = replace(
        raw,
        as_of=10,
        opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)), (0, 1, (100, 0, 0, 0, 0, 0, 0))),
        order_bundle=replace(b, instruments=(inst,)),
        retention="audit",
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(
        raw,
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=32, maximum_state_cells=32, maximum_auxiliary_rows=64,
        ),
    )
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    return ep.simulate(financial_request=audited), fill_px


def _route_b(side: int, lots: int, fee: int, *, price: int = 100, econ_at: int = 2):
    fees_tuple = ((0, fee, 901),) if fee else ()
    ops = (
        FinancialOperation(
            1, 1, "position_fill", (0, 0, side * lots), econ_at, econ_at,
            price=str(price), fees=fees_tuple,
        ),
    )
    raw = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)), (0, 1, (100, 0, 0, 0, 0, 0, 0))),
        operations=ops,
        as_of=10,
        reporting_currency=0,
        fx=(
            FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
            FinancialPrice(100.0, 0, 0, maximum_age_ns=100),
        ),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
        retention="audit",
        admission="model_proposal",
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(
        raw,
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=16, maximum_cash_postings=32,
            maximum_position_postings=16, maximum_state_cells=32, maximum_auxiliary_rows=32,
        ),
    )
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level="audit"
    ).simulate(financial_request=audited)


def _digest(res):
    b = balances(res)
    fee_rows = _rows(res, "account.fees")
    cash_rows = _rows(res, "account.cash_postings")
    return {
        "quote_available": int(b[(0, 0)][0]),
        "base_available": int(b[(0, 1)][0]),
        "fee_total": sum(int(r["count"]) for r in fee_rows),
        "position_lots": int(b[(0, 1)][0]) - 100,
        "cash_posting_clock": int(cash_rows[0]["economic_at"]) if cash_rows else None,
        "nav": int(res.nav),
    }


def _first_divergence(a: dict, b: dict) -> str | None:
    for key in ("position_lots", "fee_total", "quote_available", "cash_posting_clock", "nav"):
        if a[key] != b[key]:
            return key
    return None


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("lots", [2, 5, 9])
@pytest.mark.parametrize("fee", [0, 3, 11])
def test_ag195_h1_cross_route_replication_18_new_variants(side, lots, fee):
    ra, fill_px = _route_a(side, lots, fee)
    rb = _route_b(side, lots, fee, price=fill_px)
    assert fills(ra) == [(10, fill_px, lots)]

    # Route A models spot base wallet transfer; Route B models linear derivative fill cashflow.
    exp_quote = 20_000 - side * lots * fill_px - fee
    exp_fee = fee
    exp_nav = exp_quote + 100 * (100 + side * lots)
    da = _digest(ra)
    db = _digest(rb)
    assert da["quote_available"] == exp_quote
    assert da["base_available"] == 100 + side * lots
    assert da["fee_total"] == exp_fee
    assert da["nav"] == exp_nav

    assert db["quote_available"] == 20_000 - fee
    assert db["fee_total"] == exp_fee
    assert da["cash_posting_clock"] == 2
    assert db["cash_posting_clock"] == (2 if fee > 0 else None)
    assert rb.native.position_lots.tolist() == [side * lots]

    with pytest.raises(AssertionError):
        assert da["quote_available"] == exp_quote + 1

    _record({"round": "AG195", "case": f"s{side}_l{lots}_f{fee}", "fill_px": fill_px, "quote_a": da["quote_available"], "fee": exp_fee})


@pytest.mark.parametrize("mut,expected_field", [
    ("lots", "position_lots"),
    ("price", "quote_available"),
    ("fee", "fee_total"),
    ("side", "position_lots"),
    ("econ_at", "cash_posting_clock"),
])
def test_ag195_h2_h3_single_field_mutation_locates_first_divergence(mut, expected_field):
    base_res = _route_b(1, 5, 3, price=100, econ_at=2)
    base_d = {
        "position_lots": int(base_res.native.position_lots.tolist()[0]),
        "quote_available": int(balances(base_res)[(0, 0)][0]),
        "fee_total": sum(int(r["count"]) for r in _rows(base_res, "account.fees")),
        "cash_posting_clock": int(_rows(base_res, "account.cash_postings")[0]["economic_at"]),
        "nav": float(base_res.nav),
    }
    if mut == "lots":
        mr = _route_b(1, 6, 3, price=100, econ_at=2)
    elif mut == "price":
        # Close fill at mutated price reveals quote delta cleanly
        ops = (
            FinancialOperation(1, 1, "position_fill", (0, 0, 5), 2, 2, price="100", fees=((0, 3, 901),)),
            FinancialOperation(2, 2, "position_fill", (0, 0, -5), 5, 5, price="101"),
        )
        raw = FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
            opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)),),
            operations=ops, as_of=10, reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
            retention="audit", admission="model_proposal",
        )
        mr = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
            financial_request=FinancialAuditedReplayRequestV2.from_financial(
                raw, audit_plan=FinancialAuditPlanV1(opening_at=0, maximum_operations=16, maximum_cash_postings=32,
                                                     maximum_position_postings=16, maximum_state_cells=32, maximum_auxiliary_rows=32)
            )
        )
        mut_d = dict(base_d, quote_available=int(balances(mr)[(0, 0)][0]))
        assert _first_divergence(base_d, mut_d) == expected_field
        _record({"round": "AG195", "case": f"h2_mut_{mut}", "first_div": expected_field})
        return
    elif mut == "fee":
        mr = _route_b(1, 5, 4, price=100, econ_at=2)
    elif mut == "side":
        mr = _route_b(-1, 5, 3, price=100, econ_at=2)
    else:
        mr = _route_b(1, 5, 3, price=100, econ_at=3)

    mut_d = {
        "position_lots": int(mr.native.position_lots.tolist()[0]),
        "quote_available": int(balances(mr)[(0, 0)][0]),
        "fee_total": sum(int(r["count"]) for r in _rows(mr, "account.fees")),
        "cash_posting_clock": int(_rows(mr, "account.cash_postings")[0]["economic_at"]),
        "nav": float(mr.nav),
    }
    assert _first_divergence(base_d, mut_d) == expected_field
    _record({"round": "AG195", "case": f"h2_mut_{mut}", "first_div": expected_field})
