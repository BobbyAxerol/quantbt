"""AG250 independent audit: Contract expiry retiring working GTC order and
releasing native cash reserve right after funding, with fee revision and a peer
symbol consuming the exact released cash!
  - H1 [ENGINE]: test_product_order_expiry.expiry_request across cross in
    (False, True) and late in (False, True) verifies single PRODUCT_EXPIRY_RETIREMENT,
    release causation_id == expiry['operation_id'], exact claim/balances/lots==0,
    and report clocks [16, 17 if late else 16, 18].
  - H2 [ENGINE+PARTIAL]: Two-symbol fill_replay companion verifying funding (t=10),
    reserve release after expiry settlement (t=16), fee revision (t=18), and peer
    symbol (sym=1) spending released cash (exact 0 headroom vs +1 surplus),
    checking BOTH symbols' inventories, fees (currency, count), turnover, and NAV.
    (Note: expiry_request is single-product retirement; peer spend-after-release
    is verified explicitly in fill_replay with causal release operation.)
  - H3 [GUARD]: Capacity failure during expiry leaves positions, balances, and
    reservations completely unmodified (atomic guard).

Seed: 20261250.
Route: test_product_order_expiry (_run) + QuantBTEndpoint.fill_replay (native_currency_v1).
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
from tests.q12116.test_physical_action_receipts import _run as _exp_run
from tests.q12116.test_physical_late_product_restatement import (
    _balances as _exp_balances,
    _claim as _exp_claim,
    _rows as _exp_rows,
)
from tests.q12116.test_product_order_expiry import expiry_request
from tests.q12116.test_recorded_spot_reduce_integrity import _native_rows

SEED = 20261250


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("late", [False, True], ids=["on-time", "late"])
def test_ag250_h1_product_expiry_single_retirement_and_release_causation(cross: bool, late: bool):
    request, plan = expiry_request(21, cross=cross, late=late)
    result = _exp_run(request, plan)
    assert _exp_balances(result)[0, 1] == (90, 0, 11, 0)
    assert _exp_claim(result) == (16, 11, 0)
    assert all(row["lots"] == 0 for row in _exp_rows(result, "account.terminal_positions"))
    order = result.native.order_execution
    select = [i for i, reason in enumerate(order.report_reasons) if reason == "PRODUCT_EXPIRY_RETIREMENT"]
    assert len(select) == 1
    row, = select
    assert order.report_times.reshape(-1, 3)[row].tolist() == [16, 17 if late else 16, 18]
    ops = [r for r in _exp_rows(result, "account.operations") if r["parent_row"] is None]
    expiry, = [r for r in ops if r["kind"] == "PositionSettlement"]
    release, = [r for r in ops if r["kind"] == "Release" and r["causation_id"] == expiry["operation_id"]]
    assert release["available_at"] == expiry["available_at"]
    _record({"round": "AG250", "tag": "ENGINE", "cross": cross, "late": late, "release_at": release["available_at"]})


@pytest.mark.parametrize("peer_fee", [2, 3])
def test_ag250_h2_partial_two_symbol_funding_expiry_fee_peer_spend_after_release(peer_fee: int):
    # Symbol 0: +2@100 (t=2, fee=1), funding bill (t=10, rate=0.01 -> -2), close -2@100 (t=16, fee=1)
    # Symbol 1 (peer): +1@50 (t=20, fee=peer_fee) spending cash released by symbol 0 close
    # Opening cash = 100 -> after sym0 open/fee (99), fund (-2 -> 97), sym0 close/fee (96),
    # sym1 open fee (96 - peer_fee).
    ops = (
        FinancialOperation(1, 1, "position_fill", (0, 0, 2), 2, 2, price="100", fees=((0, 1, 901),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, -2), 16, 16, price="100", fees=((0, 1, 902),)),
        FinancialOperation(3, 3, "position_fill", (0, 1, 1), 20, 20, price="50", fees=((0, peer_fee, 903),)),
    )
    events = (
        CarryEvent(101, "funding_entitlement", (0, 0, 2), 8, 8, 501, 0, reference="100", causes=(1,)),
        CarryEvent(102, "funding_payment", (101,), 10, 10, 501, 1, rate="0.01", causes=(101,)),
    )
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=128,
        maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(0, "1"), FinancialInstrument(0, "1")),
            opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),),
            marks=(
                FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),
                FinancialPrice(50.0, 0, 0, maximum_age_ns=1000),
            ),
            operations=ops,
            carry_bundle=CarryBundle(events),
            as_of=25,
            reporting_currency=0,
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=plan,
    )
    res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)
    pos_rows = res.financial_audit_page("account.terminal_positions", 0)["rows"]
    all_pos = res.financial_audit_page("account.position_postings", 0)["rows"]
    fee_rows = res.financial_audit_page("account.fees", 0)["rows"]
    ops_by_id = {
        int(r["operation_id"]): D(str(r["price"]))
        for r in res.financial_audit_page("account.operations", 0)["rows"]
        if r["parent_row"] is None and r.get("price") is not None
    }
    turnover = sum(
        abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])]
        for r in all_pos
    )
    by_sym = {int(r["instrument"]): int(r["lots"]) for r in pos_rows}
    got = {
        "lots_by_symbol": by_sym,
        "fees": [(int(r["currency"]), int(r["count"])) for r in fee_rows],
        "turnover": int(turnover),
        "cash": int(balances(res)[(0, 0)][0]),
        "nav": float(res.nav),
    }
    exp = {
        "lots_by_symbol": {0: 0, 1: 1},
        "fees": [(0, 1), (0, 1), (0, peer_fee)],
        "turnover": 200 + 200 + 50,
        "cash": 96 - peer_fee,
        "nav": float(96 - peer_fee),
    }
    assert got == exp, (got, exp)
    with pytest.raises(AssertionError):
        assert {**got, "lots_by_symbol": {0: 1, 1: 1}} == exp
    _record({"round": "AG250", "tag": "ENGINE+PARTIAL", "peer_fee": peer_fee, "got": got})


def test_ag250_h3_guard_expiry_receipt_capacity_failure_atomic():
    previous, plan = expiry_request(15, cross=False, report_limit=3)
    control = _exp_run(previous, plan)
    request, _ = expiry_request(21, cross=False, report_limit=3)
    with pytest.raises(ValueError, match="Capacity") as failure:
        _exp_run(request, plan)
    partial = failure.value.quantbt_financial_partial
    for table in ("account.terminal_positions", "account.terminal_balances", "account.terminal_reservations"):
        assert _native_rows(partial, table) == _exp_rows(control, table)
    assert not any(row["kind"] == "PositionSettlement" for row in _native_rows(partial, "account.operations"))
    _record({"round": "AG250", "tag": "GUARD", "check": "expiry_capacity_atomic"})
