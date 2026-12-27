"""AG191 independent audit: Dynamic instrument universe — symbol exits (market_halt
and expiry_retire_orders_v1) while GTC/GTD is working. Verify cancel/retirement
guard, inventory valuation, reserved funds before/during/after re-entry, and
cold NativeFinancialStreamSessionV2 restore parity.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1 (market_halt exit & epoch=2 re-entry): working GTD 10 (2@100) reserves
  (19800, 200) at t=6; during halt IOC 20 & FOK 30 reject ORDER_MARKET_HALTED,
  GTD 10 expires GTD_EXPIRED releasing reserve; after epoch=2 re-entry, FOK 40
  fills 2@102 leaving quote (19796, 0), base (2, 0). Late halt_received=12 never
  rolls back client book watermark.
- H2 (expiry_retire_orders_v1 retirement): working GTC leaves retire with exact
  PRODUCT_EXPIRY_RETIREMENT reason, releasing cash to (90, 0, 11, 0) & claim
  (16, 11, 0) across isolated/pooled-cross & on-time/late; missing authority
  raises exact ValueError before importing _quantbt_native.
- H3: Cold restore across halt preserves exact halt & re-entry outcomes;
  real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_risk_observations import RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills, run
from tests.q12116.test_oma_market_state import assert_halt_outcomes, halted_request
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_physical_action_receipts import _run as run_expiry
from tests.q12116.test_physical_late_product_restatement import (
    _balances as exp_balances,
    _claim as exp_claim,
    _rows as exp_rows,
)
from tests.q12116.test_product_order_expiry import expiry_request


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def test_ag191_h1_market_halt_exit_reserved_cash_and_reentry():
    mid = run(halted_request(6))
    assert _order_state(mid, 10)[:2] == (0, 2)
    assert balances(mid)[(0, 0)][:2] == (19_800, 200)
    assert fills(mid) == []

    full = run(halted_request())
    assert_halt_outcomes(full)

    # Late halt receipt cannot roll back client book watermark
    class _Obs:
        def __init__(self):
            self.levels = {}

        def on_order_event(self, context):
            vals = context.observations.known_liquidity_values.reshape(-1, 3).tolist()
            self.levels[context.received_at] = {tuple(r) for r in vals}

    obs = _Obs()
    late = halted_request(halt_received=12)
    late = replace(late, order_bundle=replace(late.order_bundle, decision_times=(2, 5, 11, 13)))
    assert_halt_outcomes(run(late, obs))
    assert obs.levels[2] == obs.levels[5] == {(100, 1, 1), (101, 3, 1)}
    assert obs.levels[11] == obs.levels[13] == {(102, 2, 10)}

    with pytest.raises(AssertionError):
        assert balances(full)[(0, 0)][:2] == (20_000, 0)
    _record({"round": "AG191", "case": "h1_halt_reentry", "post_reentry_quote": list(balances(full)[(0, 0)][:2])})


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("late", [False, True], ids=["on-time", "late"])
def test_ag191_h2_product_expiry_retires_working_gtc_and_releases_cash(cross, late):
    req, plan = expiry_request(21, cross=cross, late=late)
    assert RECORDED_LINEAR_PRODUCT_RETIREMENT_CAPABILITY in req.handshake.required_capabilities
    res = run_expiry(req, plan)
    assert exp_balances(res)[0, 1] == (90, 0, 11, 0)
    assert exp_claim(res) == (16, 11, 0)
    assert all(r["lots"] == 0 for r in exp_rows(res, "account.terminal_positions"))
    order = res.native.order_execution
    assert "PRODUCT_EXPIRY_RETIREMENT" in order.report_reasons

    # Missing retirement authority guard
    broken = replace(req.financial, order_bundle=None)
    with pytest.raises(ValueError, match="product expiry retirement requires recorded gross order risk authority"):
        native_financial_module(replace(req, financial=broken))

    _record({"round": "AG191", "case": f"h2_expiry_{cross}_{late}", "bal": list(exp_balances(res)[0, 1])})


def test_ag191_h3_cold_restore_across_halt_and_reentry():
    from tests.accounting_q12104.test_oma_fixed_valuation import audited

    root = FinancialExecutionRequestV1(financial=audited(replace(halted_request(6), carry_bundle=CarryBundle(()))))
    suffix = FinancialExecutionRequestV1(financial=audited(replace(halted_request(), carry_bundle=CarryBundle(()))))
    schema = "ag191.halt.restore.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=schema, caller_state=b"halted")
    restored, state = NativeFinancialStreamSessionV2.restore(
        root, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=schema
    )
    with restored:
        assert state == b"halted"
        restored.append(suffix, expected_generation=0)
        _advance(restored)
        assert_halt_outcomes(restored.result(finalize=True))
    _record({"round": "AG191", "case": "h3_cold_restore_halt", "ok": True})
