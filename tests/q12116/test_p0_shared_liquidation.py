"""Check pooled IOC liquidation against integer books and corrupted posting streams."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio import _owned_readback as readback
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid
from tests.risk_q12107.test_joint_portfolio_margin import order_root

from .test_modeled_immediate_match_frontier import _quote
from .test_physical_action_durable_receipts import _advance
from .test_shared_owned_orders import fills, wallets
from .test_shared_reduction_authority import pool_summary, shared_stress, split_plan


def _plan(depth):
    body = shared_stress(fee=1).financial
    book = replace(body.order_bundle, opportunities=(_quote(1, 5, -1, depth, 100),))
    req = FinancialExecutionRequestV1(financial=replace(body, order_bundle=book))
    return split_plan(req, (), ((0, 0, "a", 6), (0, 0, "b", 4)), (50,), ((1, 1, "c"),))


@pytest.mark.parametrize("depth,a,b", [(1, 6, 3), (2, 5, 3), (3, 5, 2), (4, 4, 2)])
def test_joint_ioc_depth_controls_actual_shortfall_after_restore(depth, a, b):
    plan = _plan(depth)
    body = order_root(horizon=4).financial
    book = replace(body.order_bundle, instruments=plan.financial_request.financial.order_bundle.instruments)
    prefix = FinancialExecutionRequestV1(financial=replace(body, order_bundle=book))
    schema = "test.p0.liquidation"
    with NativeFinancialStreamSessionV2(prefix) as stream:
        _advance(stream)
        packet = stream.checkpoint(caller_schema=schema, caller_state=plan.identity.encode())
    owner, saved = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
    )
    with owner:
        owner.append(plan.financial_request, expected_generation=0)
        _advance(owner)
        cold = plan.reconcile(owner.result(finalize=True), expected_plan_identity=saved.decode())
    direct = plan.simulate()
    assert cold.receipts == direct.receipts
    for out in (cold, direct):
        (close,) = fills(out)
        assert close.forced and close.signed_lots == -depth and close.report.economic_at == 5
        assert sum(count for part in close.portions for _, count in part.fees) == 1
        assert wallets(out) == {(0, 1): (49, 0), (1, 1): (10, 0)}
        assert out.received_lots(7) == {(0, 0, "net", "a"): 6, (0, 0, "net", "b"): 4, (1, 1, "net", "c"): -6}
        assert out.received_lots(8) == {(0, 0, "net", "a"): a, (0, 0, "net", "b"): b, (1, 1, "net", "c"): -6}
        pool = pool_summary(out)
        mm = (a + b - 6) * (100 - 80)
        assert (pool["nav"], pool["maintenance_margin"], pool["maintenance_shortfall"]) == (59, mm, max(0, mm - 59))


@pytest.mark.parametrize("section,fault", [
    ("account.terminal_positions", "duplicate"),
    ("account.position_postings", "duplicate"),
    ("account.position_postings", "economic_at"),
    ("account.cash_postings", "available_at"),
    ("account.cash_postings", "source_event_id"),
])
def test_reconcile_rejects_inconsistent_physical_rows(monkeypatch, section, fault):
    plan = _plan(2)
    result = plan.simulate().physical
    identity, pages, clock = readback._audit(result, plan.financial_request)

    class Changed:
        def rows(self, name):
            rows = pages.rows(name)
            if name != section:
                return rows
            row = rows[0]
            if fault == "duplicate":
                return (row, *rows)
            return tuple({**entry, fault: entry[fault] + 1} for entry in rows)

    Changed.identity = pages.identity
    monkeypatch.setattr(readback, "_audit", lambda *_: (identity, Changed(), clock))
    with pytest.raises(OutcomeInvalid, match="duplicate|posting provenance"):
        plan.reconcile(result, expected_plan_identity=plan.identity)
