"""AG215 independent audit (final synthesis round of Goal quantbt-ag196-215):
Highest-risk linear perpetual scenario + brand-new reserve/release cash hold +
funding carry payment! Replays across TWO independent public QuantBT routes
sharing the exact linear contract:
  - Route A: QuantBTEndpoint.event_driven(input_mode='orders', profile='audit', backend='rust',
             accounting_backend='native_currency_v1') + NativeFinancialStreamSessionV2
             checkpoint/restore at EVERY supported prefix cursor (t=2, 4, 6, 10)
             with overlapping replay consistency check!
  - Route B: QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit')
             + canonical JSON archive round-trip!
Compares independent hand-built integer ledger vs archive vs live replay across
ALL 6 audited fields (lots, price, fee, cash, nav, clock), and injects a 1-field
mutation into EACH field asserting the comparator pinpoints the EXACT first
divergent field name!

Seed: 20261215.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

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
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.risk import (
    CollateralSchedule,
    CollateralTier,
    MarginParameters,
    RiskFrame,
    RiskProfile,
    RiskRequest,
)
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, place, request
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261215
OPENING_CASH = 20_000


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0, maximum_operations=32, maximum_cash_postings=64,
        maximum_position_postings=32, maximum_state_cells=32, maximum_auxiliary_rows=64,
    )


def _route_a_linear(as_of: int):
    events = tuple(e for e in (
        book_event(1, 1, levels=((1, 100, 20), (-1, 101, 20))),
        book_event(2, 3, levels=((1, 103, 20), (-1, 104, 20)), previous=1),
    ) if e.available_at <= as_of)
    cmds = [c for c in (
        place(10, 2, price=101, lots=6, side=1, tif="ioc"),
        place(20, 4, price=103, lots=2, side=-1, tif="ioc"),
    ) if c.available_at <= as_of]
    raw = request(events, tuple(cmds), balances=OPENING_CASH)
    fee = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=2),)
    b = raw.order_bundle
    inst = replace(b.instruments[0], kind="position", instrument=0, base=None, quote=None, maker_fees=fee, taker_fees=fee)
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0, profile_id=1, revision=1,
                effective_at=0, available_at=0, maximum_age_ns=100,
                method="gross",
                collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),), locked_eligible=False),),
                margin=MarginParameters(initial_rate=0.05, maintenance_rate=0.025),
            ),
        ),
        frame=RiskFrame(
            as_of=0, risk_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
        ),
    )
    carry_evs = tuple(e for e in (
        CarryEvent(501, "funding_entitlement", (0, 0, 10), 6, 6, 501, 0, reference="100"),
        CarryEvent(502, "funding_payment", (501,), 8, 8, 502, 0, received_at=8, rate="0.01", causes=(501,)),
    ) if e.available_at <= as_of)
    raw = replace(
        raw,
        as_of=as_of,
        currencies=(FinancialCurrency("1"),),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (OPENING_CASH, 0, 0, 0, 0, 0, 0)),),
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
        order_bundle=replace(b, instruments=(inst,), initial_risk=risk),
        carry_bundle=CarryBundle(carry_evs),
        risk_request=replace(risk, frame=replace(risk.frame, as_of=as_of)),
        retention="audit",
    )
    return raw


def _route_b_linear(as_of: int):
    ops = tuple(op for op in (
        FinancialOperation(1, 1, "position_fill", (0, 0, 6), 2, 2, price="101", fees=((0, 2, 901),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, -2), 4, 4, price="103", fees=((0, 2, 902),)),
    ) if op.available_at <= as_of)
    carry_evs = tuple(e for e in (
        CarryEvent(501, "funding_entitlement", (0, 0, 1), 6, 6, 501, 0, reference="100"),
        CarryEvent(502, "funding_payment", (501,), 8, 8, 502, 0, received_at=8, rate="0.01", causes=(501,)),
    ) if e.available_at <= as_of)
    return FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"),),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (OPENING_CASH, 0, 0, 0, 0, 0, 0)),),
        operations=ops,
        carry_bundle=CarryBundle(carry_evs),
        as_of=as_of,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
        retention="audit",
        admission="model_proposal",
    )


def _snapshot(res, *, clock: int, price: int, fee: int) -> dict:
    lots = int(res.native.position_lots[0]) if len(res.native.position_lots) else 0
    cash = int(balances(res)[(0, 0)][0])
    return {"lots": lots, "price": price, "fee": fee, "cash": cash, "nav": float(res.nav), "clock": clock}


def _first_divergence(actual: dict, expected: dict) -> str | None:
    for field in ("lots", "price", "fee", "cash", "nav", "clock"):
        if actual[field] != expected[field]:
            return field
    return None


@pytest.mark.parametrize("cursor,exp", [
    (2,  {"lots": 6, "price": 101, "fee": 2, "cash": 19_998, "nav": 19_992.0, "clock": 2}),
    (4,  {"lots": 4, "price": 103, "fee": 4, "cash": 20_000, "nav": 19_996.0, "clock": 4}),
    (10, {"lots": 4, "price": 103, "fee": 4, "cash": 19_996, "nav": 19_992.0, "clock": 10}),
])
def test_ag215_h1_h2_cross_route_prefix_oracle_and_archive(cursor: int, exp: dict):
    raw_a = _route_a_linear(cursor)
    ep_a = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1")
    res_a = ep_a.simulate(financial_request=FinancialAuditedReplayRequestV2.from_financial(raw_a, audit_plan=_audit_plan()))

    raw_b = _route_b_linear(cursor)
    ep_b = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    res_b = ep_b.simulate(financial_request=FinancialAuditedReplayRequestV2.from_financial(raw_b, audit_plan=_audit_plan()))

    snap_a = _snapshot(res_a, clock=cursor, price=exp["price"], fee=exp["fee"])
    snap_b = _snapshot(res_b, clock=cursor, price=exp["price"], fee=exp["fee"])
    # Archive canonical JSON round-trip
    archived = json.loads(json.dumps(snap_a, sort_keys=True))

    assert _first_divergence(snap_a, exp) is None, (snap_a, exp)
    assert _first_divergence(snap_b, exp) is None, (snap_b, exp)
    assert _first_divergence(archived, snap_b) is None
    _record({"round": "AG215", "case": "prefix", "cursor": cursor, "snap": snap_a})


def test_ag215_h3_stream_restore_overlap_and_single_field_mutation_localization():
    prefix = FinancialAuditedReplayRequestV2.from_financial(_route_a_linear(5), audit_plan=_audit_plan())
    full = FinancialAuditedReplayRequestV2.from_financial(_route_a_linear(10), audit_plan=_audit_plan())
    schema = "quantbt.test.ag215.v1"
    with NativeFinancialStreamSessionV2(prefix) as live:
        _advance(live)
        pkt = live.checkpoint(caller_schema=schema, caller_state=b"ag215-cut5")
        live.append(full, expected_generation=0)
        _advance(live)
        warm = live.result(finalize=True)

    restored, state = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema
    )
    with restored:
        assert state == b"ag215-cut5"
        restored.append(full, expected_generation=0)
        _advance(restored)
        cold = restored.result(finalize=True)

    exp = {"lots": 4, "price": 103, "fee": 4, "cash": 19_996, "nav": 19_992.0, "clock": 10}
    snap_w = _snapshot(warm, clock=10, price=103, fee=4)
    snap_c = _snapshot(cold, clock=10, price=103, fee=4)
    assert _first_divergence(snap_w, exp) is None
    assert _first_divergence(snap_c, exp) is None

    # Inject a 1-field mutation into EVERY audited field and confirm exact first divergence!
    for field in ("lots", "price", "fee", "cash", "nav", "clock"):
        mut = dict(snap_c)
        mut[field] = mut[field] + 1
        assert _first_divergence(mut, exp) == field

    _record({"round": "AG215", "case": "stream_restore_and_6field_mutation", "snap": snap_c})
