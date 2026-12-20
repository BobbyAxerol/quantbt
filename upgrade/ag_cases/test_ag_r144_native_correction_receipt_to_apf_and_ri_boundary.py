"""AG144 independent audit: Trace REAL native receipts of a late fee correction and recorded
order report (distinct economic_at < available_at < received_at) through the real APF execution
bridge (capture_financial_execution -> financial_execution_evidence -> reconcile_execution),
verify warm == cold restore clocks and cutoff enforcement, and document the EXACT stopping
boundaries where no direct native-correction -> BacktestResult / ResearchDecisionReport bridge exists.

Goal: quantbt-ag-a535935-r142-r147 (GOAL_AG142_147_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261144.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionInstrument,
    OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from quantbt.diagnostics import ResearchDecisionReport
from quantbt.diagnostics.apf.adapters import evidence_from_backtest_result
from quantbt.diagnostics.apf.bridge import ExecutionEvidence, reconcile_execution
from quantbt.diagnostics.apf.execution_adapters import financial_execution_evidence
from quantbt.diagnostics.apf.execution_capture import capture_financial_execution
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261144


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _bindings(*, currency: str = "USDT") -> dict[str, str]:
    return {
        "alpha_code_digest": "a" * 64,
        "parameter_digest": "b" * 64,
        "opening_state_digest": "c" * 64,
        "capital_policy_digest": "d" * 64,
        "market_snapshot_digest": "e" * 64,
        "scope_id": "ag144-acct0",
        "risk_numeraire": currency,
        "currency": currency,
        "execution_fidelity": "native_audit_v1",
    }


def _revs() -> list[dict]:
    return [{"source_id": "ag144-native", "revision": "1" * 64, "kind": "fill", "depends_on": [], "independent": True}]


def _correction_req(*, as_of: int = 30):
    """Fill +2 @ 100 (econ=2, avail=2, fee=10), close -2 @ 105 (econ=6, avail=6),
    late fee correction (corr econ=20, avail=20, rev=1; replacement retains econ=2, avail=20, fee 10 -> 4 -> +6 minor restored)."""
    open_fill = FinancialOperation(1, 1, "position_fill", (0, 0, 2), 2, 2, price="100", fees=((0, 10, 9201),))
    close_fill = FinancialOperation(2, 2, "position_fill", (0, 0, -2), 6, 6, price="105")
    rep = replace(open_fill, revision=1, economic_at=2, available_at=20, fees=((0, 4, 9201),))
    corr = FinancialOperation(3, 1, "correction", (1,), 20, 20, revision=1, replacement=rep)
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("0.01"),),
            instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
            opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
            operations=(open_fill, close_fill, corr), as_of=as_of, reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(105.0, 0, 0, maximum_age_ns=100),),
            carry_bundle=CarryBundle(()),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=32, maximum_state_cells=64, maximum_auxiliary_rows=128,
        ),
    )


def _recorded_order_req(*, as_of: int = 30):
    """Recorded order report with STRICTLY DISTINCT economic_at=10 < available_at=15 < received_at=25."""
    op = FinancialOperation(10, 10, "position_fill", (0, 0, 1), 10, 15, price="100",
                            fees=((0, 5, 9210),), correlation_id=10, definition_revision=1)
    cmd = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
            account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
            demand_unit="lots", demand_count=1, post_only=False, reduce_only=False,
        ),
        event_id=101, source_id=101, source_sequence=0, economic_at=1, available_at=1, received_at=1,
    )
    rpt = OrderExecutionRecordedReport(
        event_id=201, source_id=201, source_sequence=0,
        economic_at=10, available_at=15, received_at=25,
        order_id=10, report_id=501, order_revision_id=1, mode="incremental",
        quantity_lots=1, fill_id=501, price_ticks=100, operation=op,
    )
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=100),)
    rp = RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=100,
        method="gross",
        collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),)),),
        margin=MarginParameters(initial_rate=0.1, maintenance_rate=0.05),
    )
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("1"),), instruments=(FinancialInstrument(0, "1"),),
            as_of=as_of, reporting_currency=0, fx=fx, marks=marks,
            opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),), operations=(),
            carry_bundle=CarryBundle(()),
            risk_request=RiskRequest(profiles=(rp,), frame=RiskFrame(as_of=as_of, risk_currency=0, fx=fx, marks=marks)),
            order_bundle=OrderExecutionBundle(
                profile=OrderExecutionProfile(
                    revision=1, maximum_orders=4, maximum_reports_per_order=4, maximum_commands_per_callback=2,
                    submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=5,
                ),
                instruments=(OrderExecutionInstrument(
                    symbol=0, definition_revision=1, kind="position", base=None, quote=None, instrument=0,
                    price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=10,
                    minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000,
                ),),
                initial_risk=RiskRequest(profiles=(rp,), frame=RiskFrame(as_of=0, risk_currency=0, fx=fx, marks=marks)),
                scheduled_commands=(cmd,), recorded_reports=(rpt,),
            ),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=32, maximum_state_cells=64, maximum_auxiliary_rows=128,
        ),
    )


def test_ag144_h1_native_correction_distinct_clocks_and_cold_restore():
    """H1: Native correction preserves distinct economic_at=12 vs available_at=20 across warm/cold restore;
    recorded order report preserves economic_at=10 < available_at=15 < received_at=25."""
    req = _correction_req(as_of=30)
    env = FinancialExecutionRequestV1(financial=req)
    with NativeFinancialStreamSessionV2(env) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema="ag144.corr.v1", caller_state=b"ag144")
        warm = owner.result(finalize=True)
    restored, st = NativeFinancialStreamSessionV2.restore(
        env, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema="ag144.corr.v1"
    )
    assert st == b"ag144"
    with restored:
        cold = restored.result(finalize=True)

    w_ops = warm.financial_audit_page("account.operations", 0)["rows"]
    c_ops = cold.financial_audit_page("account.operations", 0)["rows"]
    assert w_ops == c_ops
    (corr,) = [r for r in w_ops if r["kind"] == "Correction"]
    (repl,) = [r for r in w_ops if r["kind"] == "PositionFill" and int(r["revision"]) == 1]
    assert (int(corr["economic_at"]), int(corr["available_at"]), int(corr["revision"])) == (20, 20, 1)
    assert (int(repl["economic_at"]), int(repl["available_at"]), int(repl["revision"])) == (2, 20, 1)
    assert int(warm.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]) == 10_996

    # Check recorded order report distinct 3-clock tuple
    ep_ord = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1")
    ord_req = _recorded_order_req(as_of=30)
    ord_res = ep_ord.simulate(financial_request=ord_req)
    ord_ops = ord_res.financial_audit_page("account.operations", 0)["rows"]
    assert (int(ord_ops[0]["economic_at"]), int(ord_ops[0]["available_at"])) == (10, 15)
    rpt_times = ord_res.native.order_execution.report_times.reshape(-1, 3)
    fill_times = [tuple(int(x) for x in row) for row in rpt_times if int(row[0]) == 10]
    assert fill_times == [(10, 15, 25)], f"expected (10, 15, 25), got {fill_times}"

    _record({"round": "AG144", "case": "h1_distinct_clocks_warm_eq_cold", "corr_clocks": [20, 20, 1], "repl_clocks": [2, 20, 1], "ord_clocks": fill_times[0]})


def test_ag144_h2_apf_execution_bridge_vintage_cutoff_and_mutation():
    """H2: Real APF execution bridge (capture_financial_execution -> financial_execution_evidence -> reconcile_execution)
    blocks strictly before as_of cutoff with EVIDENCE_VINTAGE_NOT_AVAILABLE, reconciles AT cutoff,
    and detects mutated observed NAV/fee through the SAME reconcile_execution comparator."""
    ep_fill = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    witness_corr = capture_financial_execution(ep_fill, _correction_req(as_of=30))
    ev_corr = financial_execution_evidence(
        witness_corr, bindings=_bindings(), mode="recorded_fill_accounting",
        source_revisions=_revs(), artifact_refs=["ag144:corr"], currency_names=("USDT",),
    )
    # Direct assertion on real terminal NAV & clocks (not just self-compare!)
    (term_ev,) = ev_corr.record.data["events"]
    assert term_ev["event_id"] == "terminal_native_nav"
    assert float(term_ev["nav"]) == pytest.approx(109.96, abs=1e-9)
    assert (term_ev["economic_at_ns"], term_ev["available_at_ns"]) == (30, 30)

    # Before available_at_ns (30) -> MUST carry EVIDENCE_VINTAGE_NOT_AVAILABLE
    rec_early = reconcile_execution(ev_corr, ev_corr, mode="recorded_fill_accounting", asof_ns=29).data
    assert "EVIDENCE_VINTAGE_NOT_AVAILABLE" in rec_early["blockers"]
    # At cutoff (30) -> reconciled cleanly with exact terminal NAV 109.96
    rec_at = reconcile_execution(ev_corr, ev_corr, mode="recorded_fill_accounting", asof_ns=30).data
    assert rec_at["blockers"] == []
    # Real-output mutation (alter terminal_native_nav 109.96 -> 109.90 pre-correction) through SAME comparator
    d_mut = dict(ev_corr.record.data)
    d_mut["events"] = [
        dict(row, nav=109.90) if row["event_id"] == "terminal_native_nav" else dict(row)
        for row in d_mut["events"]
    ]
    ev_mut = ExecutionEvidence.from_dict(d_mut)
    rec_mut = reconcile_execution(ev_corr, ev_mut, mode="recorded_fill_accounting", asof_ns=30).data
    assert rec_mut["status"] != rec_at["status"] or rec_mut["discrepancies"], f"mutation went undetected: {rec_mut}"

    # Observed order execution with economic_at=10 < available_at=15 < received_at=25
    ep_ord = QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1")
    witness_ord = capture_financial_execution(ep_ord, _recorded_order_req(as_of=30))
    ev_ord = financial_execution_evidence(
        witness_ord, bindings=_bindings(), mode="observed_intent_execution",
        source_revisions=_revs(), artifact_refs=["ag144:ord"], currency_names=("USDT",),
    )
    fill_ev = [r for r in ev_ord.record.data["events"] if r.get("decision") == "Filled"]
    assert len(fill_ev) == 1
    # APF execution_adapters collapses (available_at=15, received_at=25) -> max(15, 25)=25
    assert (fill_ev[0]["economic_at_ns"], fill_ev[0]["available_at_ns"]) == (10, 25)
    assert float(fill_ev[0]["fee"]) == pytest.approx(5.0, abs=1e-12)

    _record({
        "round": "AG144", "case": "h2_apf_execution_bridge",
        "corr_event_ids": [r["event_id"] for r in ev_corr.record.data["events"]],
        "early_blockers": rec_early["blockers"],
        "at_status": rec_at["status"],
        "mut_status": rec_mut["status"],
        "ord_fill_clocks": [fill_ev[0]["economic_at_ns"], fill_ev[0]["available_at_ns"]],
    })


def test_ag144_h3_explicit_stopping_boundaries_no_direct_native_ri_bridge():
    """H3: Explicitly prove where native correction -> APF/RI direct bridges STOP (zero fabricated clocks!):
      1. evidence_from_backtest_result rejects NativeFinancialReplayResult (TypeError)
      2. ResearchDecisionReport.from_result rejects NativeFinancialReplayResult (no native correction -> RI adapter)
      3. financial_execution_evidence(recorded_fill_accounting) retains ONLY terminal_native_nav at request.as_of
         (no per-correction operation rows emitted)."""
    ep_fill = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    res = ep_fill.simulate(financial_request=_correction_req(as_of=30))

    with pytest.raises(TypeError, match="BacktestResult"):
        evidence_from_backtest_result(res, manifest={})

    with pytest.raises((AttributeError, TypeError, ValueError)):
        ResearchDecisionReport.from_result(res, access=SimpleNamespace(cutoff_ns=30), source_ref="ag144", role="synthetic")

    witness = capture_financial_execution(ep_fill, _correction_req(as_of=30))
    ev = financial_execution_evidence(
        witness, bindings=_bindings(), mode="recorded_fill_accounting",
        source_revisions=_revs(), artifact_refs=["ag144:boundary"], currency_names=("USDT",),
    )
    event_ids = [r["event_id"] for r in ev.record.data["events"]]
    assert event_ids == ["terminal_native_nav"]

    _record({
        "round": "AG144", "case": "h3_explicit_stopping_boundaries",
        "evidence_from_backtest_result_refused": "TypeError",
        "ri_from_native_refused": True,
        "recorded_fill_accounting_emits_only": event_ids,
        "observed_intent_clock_collapse": "max(available_at, received_at)",
    })
