"""Bound hedge audit rows and client-cutoff APF readback."""
import pickle

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_actual_clock import METADATA_KEY
from quantbt.core.financial_outcome_pages import (
    FinancialAuditPagesV1, _encode, collect_bound_hedge_audit_pages,
)
from quantbt.core.outcome_source import OutcomeInvalid
from quantbt.diagnostics.apf import ExecutionEvidence, reconcile_execution
from quantbt.diagnostics.apf.execution_adapters import financial_execution_evidence
from quantbt.diagnostics.apf.execution_capture import capture_financial_execution
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.quick_native_cash import native_closed_action
from tests.apf_q12114.test_bridge import bindings, evidence

from .test_hedge_funding_liquidation import _funded_case, _maintenance_case
from .test_hedge_order_lifecycle import run_hedge


def test_bound_audit_preserves_side_fee_and_funding_receipts(monkeypatch):
    result = run_hedge(_funded_case())

    def unexpected(*args, **kwargs):
        pytest.fail("retained hedge audit invoked the execution owner")

    monkeypatch.setattr(QuantBTEndpoint, "simulate", unexpected)
    pages = collect_bound_hedge_audit_pages(result)
    restored = pickle.loads(pickle.dumps(pages))
    assert restored == pages
    result.metadata[METADATA_KEY].clock.bind_pages(restored)

    fills = {row["operation_id"]: row for row in restored.rows("account.operations")
             if row["kind"] == "PositionFillBySide"}
    postings = restored.rows("account.position_postings")
    assert [
        (row["account"], row["instrument"], row["position_side"], row["after_lots"])
        for row in postings
    ] == [(0, 0, "long", 10), (0, 0, "short", -6), (0, 0, "long", 6), (0, 0, "short", -4)]
    assert [fills[row["operation_id"]]["position_side"] for row in postings] == [
        "long", "short", "long", "short",
    ]
    assert [row["count"] for row in restored.rows("account.fees")] == [100] * 4
    entitlements = restored.rows("carry.entitlements")
    payments = restored.rows("carry.funding_payments")
    sides = {row["entitlement_id"]: row["position_side"] for row in entitlements}
    assert {sides[row["entitlement"]]: row["amount"] for row in payments} == {
        "long": -1000, "short": 600,
    }
    assert restored.rows("account.terminal_balances")[0]["available"] == 101_600

    invalid = tuple((name, (_encode({**postings[0], "position_side": "net"}), *rows[1:]))
                    if name == "account.position_postings" else (name, rows)
                    for name, rows in restored.section_rows)
    with pytest.raises(OutcomeInvalid, match="unknown native audit tag"):
        FinancialAuditPagesV1(restored.metadata_json, invalid)
    assert "physical hedge positions" in result.closed_outcomes()["reason"]
    with pytest.raises(EvidenceError, match="original audited V4 owned-spot package result required"):
        native_closed_action(result, manifest={}, points=(), reporting=None)


def test_apf_hedge_receipt_uses_client_cutoff_and_canonical_side(monkeypatch):
    endpoint = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", accounting_backend="native_currency_v1", profile="audit",
    )
    prefix = capture_financial_execution(
        endpoint, _maintenance_case("long", -1, 65, 60, horizon=16, feedback=3)
    )
    request = _maintenance_case("long", -1, 65, 60, horizon=17, feedback=3)
    witness = capture_financial_execution(endpoint, request)
    pages = collect_bound_hedge_audit_pages(witness.result)
    operations = {row["operation_id"]: row for row in pages.rows("account.operations")}
    (link,) = [row for row in pages.rows("carry.execution_links")
               if row["order_id"] == 301
               and operations.get(row["operation_id"], {}).get("kind") == "PositionFillBySide"]
    (posted,) = [row for row in pages.rows("account.position_postings")
                 if row["operation_id"] == link["operation_id"]]
    assert (posted["economic_at"], posted["available_at"], posted["position_side"]) == (14, 14, "long")

    def unexpected(*args, **kwargs):
        pytest.fail("APF readback invoked the execution owner")

    monkeypatch.setattr(QuantBTEndpoint, "simulate", unexpected)
    scope = bindings(scope_id="hedge-audit-readback", execution_fidelity="MODELED_NATIVE_FINANCIAL_HEDGE")
    options = dict(
        bindings=scope, mode="observed_record", currency_names=("0",),
        source_revisions=evidence().record.data["source_revisions"],
    )
    observed = financial_execution_evidence(witness, artifact_refs=(pages.identity,), **options)
    original = observed.record.data
    receipt_id = f"report:{link['report_id']}"
    (receipt,) = [row for row in original["events"] if row["event_id"] == receipt_id]
    prefix_pages = collect_bound_hedge_audit_pages(prefix.result)
    assert prefix_pages.rows("account.terminal_balances")[0]["available"] == 2700
    pending = financial_execution_evidence(prefix, artifact_refs=(prefix_pages.identity,), **options)
    assert receipt_id not in {row["event_id"] for row in pending.record.data["events"]}
    assert (receipt["instrument_id"], receipt["position_side"], receipt["economic_at_ns"],
            receipt["available_at_ns"], receipt["quantity"], receipt["fill_price"], receipt["fee"]) == (
        "0", "long", 14, 17, -2, 65, 1,
    )
    scoped = {**original, "events": [receipt]}
    observed = ExecutionEvidence.from_dict(scoped)
    planned = ExecutionEvidence.from_dict({**scoped, "kind": "observed_intent_execution"})
    early = reconcile_execution(planned, observed, mode="observed_intent_execution", asof_ns=16).data
    known = reconcile_execution(planned, observed, mode="observed_intent_execution", asof_ns=17).data
    assert (early["observed_events_retained"], known["observed_events_retained"]) == (0, 1)
    assert early["blockers"] == ["EVIDENCE_VINTAGE_NOT_AVAILABLE"]
    assert not known["discrepancies"] and not known["blockers"]

    wrong = ExecutionEvidence.from_dict({**scoped, "events": [{**receipt, "position_side": "short"}]})
    mismatch = reconcile_execution(planned, wrong, mode="observed_intent_execution", asof_ns=17).data
    assert mismatch["blockers"] == ["EVENT_POSITION_SIDE_MISMATCH"]
    assert mismatch["first_divergence"]["event_id"] == receipt_id
    assert not mismatch["claims"]["financial_reconciliation"]
