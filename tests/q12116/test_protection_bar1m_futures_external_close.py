"""AG-R003-T4: Linear futures BAR1M external close, reopen, OHLC/OLHC, and restore."""
from __future__ import annotations

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_active_maintenance import (
    ENTRY,
    MARK_AT,
    ORDINARY,
    RiskActor,
    active_request,
    execute,
    maintenance_inputs,
)
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import PRE_RECEIPT, RECEIPT, SECOND
from tests.q12116.test_oma_bar1m_multi_close import END
from tests.q12116.test_oma_bar1m_public_close import C2, C3
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_market, cor12_request


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", (0, 4), ids=("no-quote", "external-liq-4"))
def test_bar1m_futures_active_maintenance_releases_protected_lots_only(feedback, depth):
    inputs = maintenance_inputs(depth=depth, future_high="130" if depth else "120")
    result, _ = execute(active_request(), inputs, feedback)
    pos, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert pos["lots"] == (6 if depth else 10)
    fill_rows = fills(result)
    assert fill_rows[0]["order_id"] == ENTRY
    assert fill_rows[0]["fill_delta_lots"] == 10
    if depth:
        assert fill_rows[1]["fill_delta_lots"] == 4
        assert fill_rows[1]["side"] == -1
        assert fill_rows[1]["fill_price_ticks"] == 66
    else:
        assert len(fill_rows) == 1
    assert all(r["order_id"] != ORDINARY for r in fill_rows)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (C3 - 1, PRE_RECEIPT))
def test_bar1m_futures_restore_preserves_maintenance_and_protection_state(feedback, cutoff):
    req = active_request()
    inputs = maintenance_inputs(depth=4, future_high="130")
    expected, _ = execute(req, inputs, feedback)
    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)

    actor = RiskActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as stream:
        stream.drain(actor)
        caller = actor.caller()
        cp = stream.checkpoint(caller_schema=CALLER, caller_state=caller)
        stream.append(END, expected_generation=0)
        stream.drain(actor)
        assert facts(stream.result(finalize=True)) == facts(expected)

    packet = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    restored, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=cp.fingerprint, caller_schema=CALLER
    )
    with restored:
        assert state == caller
        actor2 = RiskActor.restore(state)
        restored.append(END, expected_generation=0)
        restored.drain(actor2)
        outcome = restored.result(finalize=True)
        assert facts(outcome) == facts(expected)
        assert [r["fill_delta_lots"] for r in fills(outcome)] == [
            r["fill_delta_lots"] for r in fills(expected)
        ]
        assert (
            outcome.native.modeled_bar_path_fills_v1()
            == expected.native.modeled_bar_path_fills_v1()
        )
        assert [r["economic_at"] for r in reports(outcome) if r["order_id"] == ENTRY] == [
            r["economic_at"] for r in reports(expected) if r["order_id"] == ENTRY
        ]
        assert MARK_AT < RECEIPT
        assert PRE_RECEIPT < RECEIPT
        assert C2 + 20 * SECOND == MARK_AT


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,expected_exits", (
    ("OHLC", [(-1, 106, 4), (-1, 91, 6)]),
    ("OLHC", [(-1, 91, 10)]),
))
def test_bar1m_ohlc_vs_olhc_external_close_and_reopen_do_not_revive_protection(feedback, path, expected_exits):
    """Differentiates OHLC (TP@106 then SL@91) vs OLHC (SL@91 for all 10) on the same bar
    with an external close/reopen lifecycle command sharing the ledger."""
    req = cor12_request()
    ext_buy = place(400, 0, side=1, price=90, lots=2).command
    market = replace(cor12_market(path=path, volume="22"), modeled_lifecycle_policy="native_limit_lifecycle_v1")
    from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
    from tests.q12116.test_oma_bar1m_public_close import endpoint
    actor = TimedActor((C3 + 1, ext_buy))
    res = endpoint().simulate(
        financial_request=req,
        market_inputs=market,
        strategy=actor,
        feedback_policy=feedback,
    )
    prot_exits = [
        (r["side"], r["fill_price_ticks"], r["fill_delta_lots"])
        for r in fills(res)
        if r["order_id"] < 400 and r["side"] == -1
    ]
    assert prot_exits == expected_exits
