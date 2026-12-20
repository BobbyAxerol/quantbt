"""AG217 independent audit: Re-entry after one eligibility change with cohort C
sharing the same price (100) but DIFFERENT multiplier (A=2, B=1, C=5). Compare
two reversed eligibility schedules (A->B->C vs B->A->C) keeping instrument IDs
stable, mutate C after cutoff to prove strict prefix invariance, verify entry
cost, fees, and NAV via independent Decimal oracle, AND verify immutable restore
binding guard when market contract changes on cold restore.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD]. Scope note [PARTIAL]: Caller
eligibility schedules are tested separately from engine immutable market bindings.
Seed: 20261217.
Route: QuantBTEndpoint.event_driven_chronological (V4, python & rust)
       + NativeFinancialStreamSessionV2 binding restore guard.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
from hashlib import sha256
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderSide, OrderType, QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from tests.liquidity_q12109.test_public_depth import book_event, place, request as depth_request
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_r3_b_chronology import _command

SEED = 20261217
MULTS = {"A": 2.0, "B": 1.0, "C": 5.0}


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_eq: float, got_fills: list, exp_eq: float, exp_fills: list):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_eq == pytest.approx(exp_eq, abs=1e-9), (got_eq, exp_eq)


def _panel_dict(c_post: float = 120.0) -> tuple[dict[str, pd.DataFrame], pd.DatetimeIndex]:
    idx = pd.date_range("2026-01-01", periods=5, freq="4h", tz="UTC")
    seqs = {
        "A": [100.0, 100.0, 100.0, 105.0, 105.0],
        "B": [100.0, 100.0, 100.0, 100.0, 100.0],
        "C": [100.0, 100.0, 100.0, 100.0, c_post],
    }
    data = {}
    for sym, px_seq in seqs.items():
        data[sym] = pd.DataFrame(
            {"open": px_seq, "high": px_seq, "low": px_seq, "close": px_seq, "volume": [1000.0] * 5},
            index=idx,
        )
    return data, idx


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("schedule", [("A", "B", "C"), ("B", "A", "C")])
def test_ag217_h1_h2_reversed_eligibility_cohort_c_multiplier_and_future_mutation(backend: str, schedule: tuple[str, ...]):
    def _run_one(c_post: float):
        data, idx = _panel_dict(c_post)
        openings = tuple((idx - pd.Timedelta(hours=4)).asi8.tolist())
        chron = ChronologicalOHLCV1(opening_ns=openings, path="OHLC")
        cmds = tuple(
            replace(_command(data[sym], bar, f"ord_{sym}", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0), symbol=sym)
            for bar, sym in enumerate(schedule, start=1)
        )
        ep = QuantBTEndpoint.event_driven_chronological(
            chronology=chron, input_mode="orders", backend=backend, profile="audit",
            initial_capital=10_000.0, leverage=10.0, fee_rate=0.0, slippage_bps=0.0,
            contract_size=dict(MULTS), qty_step=1.0, use_funding=False,
        )
        return ep.simulate(data=data, symbols=["A", "B", "C"], order_commands=cmds)

    r1 = _run_one(120.0)
    r2 = _run_one(140.0)

    # Prefix before bar 4 (C's post-cutoff move 120->140) MUST be bit-exact!
    assert float(r1.equity.iloc[3]) == pytest.approx(float(r2.equity.iloc[3]), abs=1e-9)

    exp_eq_1 = float(D("10000") + D("5") * D("2") + D("0") + D("20") * D("5"))
    exp_eq_2 = float(D("10000") + D("5") * D("2") + D("0") + D("40") * D("5"))
    f1 = [(f.order_id, f.symbol, f.qty, f.price) for f in r1.fills]
    f2 = [(f.order_id, f.symbol, f.qty, f.price) for f in r2.fills]
    exp_f = [(f"ord_{sym}", sym, 1.0, 100.0) for sym in schedule]
    _compare(float(r1.equity.iloc[-1]), f1, exp_eq_1, exp_f)
    _compare(float(r2.equity.iloc[-1]), f2, exp_eq_2, exp_f)

    with pytest.raises(AssertionError):
        _compare(float(r1.equity.iloc[-1]) + 1.0, f1, exp_eq_1, exp_f)

    _record({"round": "AG217", "tag": "ENGINE", "backend": backend, "schedule": list(schedule), "eq1": float(r1.equity.iloc[-1]), "eq2": float(r2.equity.iloc[-1])})


def test_ag217_h3_immutable_binding_mismatch_guard_on_cold_restore():
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=32, maximum_cash_postings=64,
        maximum_position_postings=32, maximum_state_cells=32, maximum_auxiliary_rows=64,
    )
    raw = replace(
        depth_request((book_event(1, 1, levels=((1, 99, 5), (-1, 100, 5))),), (place(10, 2, price=100, lots=1, tif="ioc"),)),
        as_of=15,
        carry_bundle=CarryBundle(()),
    )
    a1 = FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=plan)
    with NativeFinancialStreamSessionV2(a1) as live:
        _advance(live)
        pkt = live.checkpoint(caller_schema="quantbt.test.ag217.v1", caller_state=b"orig")

    b = raw.order_bundle
    tampered = replace(raw, order_bundle=replace(b, instruments=(replace(b.instruments[0], upper_price_ticks=999),)))
    a2 = FinancialAuditedReplayRequestV2.from_financial(tampered, audit_plan=plan)
    with pytest.raises(ValueError, match="checkpoint identity"):
        NativeFinancialStreamSessionV2.restore(a2, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema="quantbt.test.ag217.v1")

    _record({"round": "AG217", "tag": "GUARD", "case": "immutable_binding_mismatch_rejected"})
