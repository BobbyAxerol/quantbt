"""AG-R003-T5: Protection under plain expiry, expiry retirement, and maintenance liquidation.

Scope note: External close via maintenance liquidation alongside protective algorithm
bundles is currently UNSUPPORTED and refused pre-mutation (verified below).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.protected_tape import book_event, external, restart, run, tape, view
from tests.q12116.test_product_order_expiry import expiry_request


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_expiry_retire_orders_refuses_missing_risk_authority_before_mutation(cross):
    req, _ = expiry_request(21, cross=cross)
    fin = req.financial
    broken = replace(fin, order_bundle=replace(fin.order_bundle, risk_observation_plan=None))
    message = (
        "cross gross order margin requires live V2 ordinary or depth orders"
        if cross
        else "product expiry retirement requires recorded gross order risk authority"
    )
    with pytest.raises(ValueError, match=message):
        native_financial_module(replace(req, financial=broken))


def test_maintenance_liquidation_refuses_unqualified_algorithm_bundle_pre_mutation():
    """Verify MaintenanceCheck cannot silently mix with an unqualified trailing bundle."""
    base = tape(1, "native", cut=40)
    fin = base.financial
    check = maintenance_check(
        event_id=700, source_id=9700, source_sequence=0, at=6,
        account=0, symbol=0, order_id=700, task_id=700, command_id=700,
        maximum_lots=5, limit_ticks=99,
    )
    with pytest.raises(
        ValueError,
        match="maintenance IOC requires static modeled incremental orders with live V2 gross risk",
    ):
        FinancialExecutionRequestV1(financial=replace(fin, carry_bundle=CarryBundle((check,))))


def test_expiry_retire_restore_parity_across_isolated_and_cross():
    from hashlib import sha256
    from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2

    for cross in (False, True):
        full, plan = expiry_request(21, cross=cross)
        pref, _ = expiry_request(14, cross=cross)
        schema = "quantbt.test.ag.r003.expiry.v1"
        with NativeFinancialStreamSessionV2(pref, execution_source="recorded_reports", outcome_plan=plan) as sess:
            while sess.advance_orders() is not None:
                sess.submit_orders(())
            pkt = sess.checkpoint(caller_schema=schema, caller_state=b"")
        cold, _ = NativeFinancialStreamSessionV2.restore(
            pref, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema,
            execution_source="recorded_reports", outcome_plan=plan,
        )
        with cold:
            cold.append(full, expected_generation=0)
            while cold.advance_orders() is not None:
                cold.submit_orders(())
            restored = cold.result(finalize=True)
        with NativeFinancialStreamSessionV2(full, execution_source="recorded_reports", outcome_plan=plan) as direct_s:
            while direct_s.advance_orders() is not None:
                direct_s.submit_orders(())
            direct = direct_s.result(finalize=True)
        assert view(restored) == view(direct)
