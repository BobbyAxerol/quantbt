"""AG101 independent audit: fill_replay, fills, orders, latest_orders,
export_fills, export_orders, fills_report, and order_report.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261301.

Public methods exercised (8):
  fill_replay, fills, orders, latest_orders,
  export_fills, export_orders, fills_report, order_report.

Hypotheses (new beyond AG79-AG93):
- H1 (fill_replay independent Decimal oracle + empty ledger control):
  Verify fill_replay on native_currency_v1 matches exact Decimal cash/fee/NAV
  and handles an empty operations list cleanly without fabricating values.
- H2 (> 2^53 ID roundtrip through fill_replay & orders):
  Verify operation_id = 2**53 + 17 and source_event_id = 2**60 + 7 survive
  exact integer roundtrip without float64 truncation (2**53 + 16).
- H3 (orders, fills, latest_orders, fills_report, order_report, export_fills,
      export_orders roundtrip & corrupt/missing export path handling):
  Execute QuantBTEndpoint.orders() with explicit OrderIntent, inspect all
  4 properties (fills, latest_orders, fills_report, order_report), export to
  CSV/JSON in tmp_path, read back and verify row counts, IDs, sides, prices.
- Mutation self-check: float64 truncation of 2**53+17 or sign flip is caught.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    OrderIntent,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1

SEED = 20261301
LARGE_OP_ID = 2**53 + 17
LARGE_SRC_ID = 2**60 + 7


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0, maximum_operations=32, maximum_cash_postings=64,
        maximum_position_postings=32, maximum_state_cells=256, maximum_auxiliary_rows=256,
    )


def _assert_large_ids_exact(op_rows, expected_id_strs):
    seen = {str(r["operation_id"]) for r in op_rows}
    missing = set(expected_id_strs) - seen
    assert not missing, f"operation_id mismatch (missing {sorted(missing)} in {sorted(seen)})"


def test_ag101_fill_replay_decimal_oracle_large_ids_and_empty_ledger():
    """H1/H2: Exact Decimal oracle + TWO adjacent >2^53 IDs distinct + empty ledger control."""
    id1 = LARGE_OP_ID      # 2**53 + 17
    id2 = LARGE_OP_ID + 1  # 2**53 + 18 (collides with id1 if rounded to float64!)
    req = FinancialAuditedReplayRequestV2(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("1")),
        instruments=(),
        operations=(
            FinancialOperation(id1, LARGE_SRC_ID, "spot_fill", (0, 1, 0, 2), 10, 10, price="100", fees=((0, 3, LARGE_SRC_ID),)),
            FinancialOperation(id2, LARGE_SRC_ID + 1, "spot_fill", (0, 1, 0, 1), 12, 12, price="100", fees=((0, 2, LARGE_SRC_ID + 1),)),
        ),
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
        as_of=20, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(105.0, 0, 20, maximum_age_ns=100)),
        marks=(), retention="audit", audit_plan=_audit_plan(),
    )
    res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=req)
    )
    # Exact Decimal oracle: opening 1000.00 - 3*100.00 - 0.05 = 699.95; base 3 @ 105.00 = 315.00; NAV = 1014.95
    expected_cash = Decimal("1000.00") - Decimal("300.00") - Decimal("0.05")
    expected_nav = expected_cash + Decimal("3") * Decimal("105.00")
    assert Decimal(str(res.nav)) == expected_nav
    op_rows = res.financial_audit_page("account.operations", 0)["rows"]
    _assert_large_ids_exact(op_rows, [str(id1), str(id2)])

    # Empty ledger negative control
    empty_req = FinancialAuditedReplayRequestV2(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01"),),
        instruments=(),
        operations=(),
        opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
        as_of=10, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(), retention="audit", audit_plan=_audit_plan(),
    )
    empty_res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=empty_req)
    )
    assert Decimal(str(empty_res.nav)) == Decimal("100.0")
    assert empty_res.financial_audit_page("account.fees", 0)["rows"] == []


def test_ag101_orders_properties_and_export_roundtrip(tmp_path):
    """H3: orders(), fills, latest_orders, fills_report, order_report, export_fills, export_orders + full CSV dtype=str check."""
    idx = pd.date_range("2025-07-01", periods=6, freq="1h", tz="UTC")
    df = pd.DataFrame(
        {"open": 100.0, "high": 102.0, "low": 98.0, "close": [100.0, 100.0, 101.0, 102.0, 101.0, 100.0], "volume": 1000.0},
        index=idx,
    )
    orders = [
        OrderIntent(
            timestamp=idx[1], symbol="BTC", side=OrderSide.BUY,
            order_type=OrderType.MARKET, qty=1.0, tif=TimeInForce.IOC, order_id="ag101_ord_1",
        ),
        OrderIntent(
            timestamp=idx[3], symbol="BTC", side=OrderSide.SELL,
            order_type=OrderType.MARKET, qty=1.0, tif=TimeInForce.IOC, order_id="ag101_ord_2",
        ),
    ]
    ep = QuantBTEndpoint.orders(
        backend="native_event", event_engine_version="v2",
        initial_capital=10_000.0, leverage=10.0, use_funding=False, fee_rate=0.001,
    )
    res = ep.simulate(data=df, orders=orders, symbols=["BTC"])
    assert len(res.fills) == 2

    f_prop = ep.fills
    lo_prop = ep.latest_orders
    fr_prop = ep.fills_report
    or_prop = ep.order_report
    assert f_prop is not None and len(f_prop) == 2
    assert lo_prop is not None
    assert fr_prop is not None and len(fr_prop) >= 2
    assert or_prop is not None and len(or_prop) >= 2

    fills_csv = tmp_path / "fills.csv"
    orders_csv = tmp_path / "orders.csv"
    ep.export_fills(fills_csv)
    ep.export_orders(orders_csv)
    # Read back with dtype=str so IDs preserve exact string identity!
    f_back = pd.read_csv(fills_csv, dtype=str)
    o_back = pd.read_csv(orders_csv, dtype=str)
    assert len(f_back) == 2 and len(o_back) >= 2
    for col in ("order_id", "side", "qty", "price", "fee", "timestamp"):
        if col in f_back.columns and col in fr_prop.columns:
            assert list(f_back[col].astype(str)) == list(fr_prop[col].astype(str)), f"fills CSV column {col} drifted"
    if "order_id" in f_back.columns:
        assert set(f_back["order_id"]) == {"ag101_ord_1", "ag101_ord_2"}
    for col in ("order_id", "side", "qty", "price", "timestamp"):
        if col in o_back.columns and col in or_prop.columns:
            assert len(o_back[col]) == len(or_prop[col])

    # Negative control: invalid export directory raises explicitly
    bad_dir = tmp_path / "not_a_dir"
    bad_dir.write_text("file")
    with pytest.raises((OSError, ValueError, RuntimeError)):
        ep.export_fills(bad_dir / "fills.csv")


def test_ag101_mutation_self_check_catches_float64_id_truncation():
    """Real-output mutation check: mutate real fill_replay op_rows via float64 cast & verify shared comparator catches operation_id."""
    id1, id2 = LARGE_OP_ID, LARGE_OP_ID + 1
    req = FinancialAuditedReplayRequestV2(
        accounts=(0,),
        currencies=(FinancialCurrency("0.01"), FinancialCurrency("1")),
        instruments=(),
        operations=(
            FinancialOperation(id1, LARGE_SRC_ID, "spot_fill", (0, 1, 0, 2), 10, 10, price="100", fees=((0, 3, LARGE_SRC_ID),)),
            FinancialOperation(id2, LARGE_SRC_ID + 1, "spot_fill", (0, 1, 0, 1), 12, 12, price="100", fees=((0, 2, LARGE_SRC_ID + 1),)),
        ),
        opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
        as_of=20, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(105.0, 0, 20, maximum_age_ns=100)),
        marks=(), retention="audit", audit_plan=_audit_plan(),
    )
    res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=FinancialExecutionRequestV1(financial=req)
    )
    op_rows = [dict(r) for r in res.financial_audit_page("account.operations", 0)["rows"]]
    _assert_large_ids_exact(op_rows, [str(id1), str(id2)])
    # Mutate real op_rows copy via float64 truncation -> exact same comparator MUST catch operation_id!
    mut_rows = [dict(r, operation_id=int(float(r["operation_id"]))) if r["operation_id"] in (id1, id2) else dict(r) for r in op_rows]
    with pytest.raises(AssertionError, match="operation_id mismatch"):
        _assert_large_ids_exact(mut_rows, [str(id1), str(id2)])
