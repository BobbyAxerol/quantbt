"""RI receives the admitted owned-spot population without rerunning Q121."""

from dataclasses import replace
from types import MappingProxyType

import pytest

from examples.regime_intelligence_quick import completed_account
from quantbt import QuantBTEndpoint
from quantbt.core.package_execution import PackageCashBudgetV1, PackageExecutionBundleV3
from quantbt.diagnostics import (
    APFPlan, EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics, bind_regime_evidence_source,
    freeze_quick_report_populations,
)
from quantbt.diagnostics.quick_context import QuickContextV1, QuickSourceAccessV1
from quantbt.diagnostics.regime_native_mechanism import native_close_account_bundle
from quantbt.metrics.report_contracts import ReportingContractV1
from quantbt.metrics.reporting.request import ReportingRequest
from quantbt.mode5.diagnostics.access import AccessPolicy
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from tests.q12116.test_financial_owned_spot_packages_native import request, simulate


def account_review(result, horizon, owner):
    source = owner["source"]
    contract = ReportingContractV1.from_metadata(owner["contract"])
    reporting = ReportingRequest(account=replace(contract, unit="account_period", matching="none",
                                                  grouping="none", ledger_scope="none"),
                                 result_identity=owner["result_identity"])
    manifest = completed_account().manifest.record.data
    del manifest["table_digest"]
    manifest["scope"].update(members=["7"])
    manifest["clock"].update(end_ns=horizon, available_at_ns=horizon, watermark_ns=horizon,
                             frequency_ns=horizon)
    manifest["economics"].update(native_currency="currency:0", risk_numeraire="currency:0",
                                 flow_attestation=source["audit_identity"],
                                 execution_profile=source["net_pnl_authority"])
    manifest["source_revisions"] = [dict(source_id="native-cash", revision=owner["source_identity"],
                                          kind="fill", depends_on=[], independent=True)]
    marks = [dict(time_ns=time, sequence=2, available_at_ns=time, equity=equity, status="VALID",
                  segment_id="native-account", active_exposure=None, event_refs=[])
             for time, equity in ((0, contract.baseline_equity), (horizon, result.nav))]
    return EvidenceBundle.from_frames(manifest, economic_path=marks), reporting


def deny_replay(*args, **kwargs):
    pytest.fail("retained population reads must not call the producer")


@pytest.mark.parametrize("horizon,nets,posted,allocated", [
    (17, (None, None), 3, 0),
    (18, (18, None), 3, 2),
    (21, (18, None), 4, 2),
    (23, (18, None), 4, 2),
    (24, (18, -22), 4, 4),
])
def test_native_cash_populates_quick_at_original_receipt_cutoff(monkeypatch, horizon, nets, posted, allocated):
    result = simulate(request(as_of=horizon))
    owner = result.closed_outcomes()["closed_action"]
    bundle, reporting = account_review(result, horizon, owner)
    monkeypatch.setattr(QuantBTEndpoint, "simulate", deny_replay)
    sealed = freeze_quick_report_populations(result, bundle=bundle, reporting=reporting, ready_ns=horizon)
    assert tuple(sealed.data["groups"]) == ("closed_action",)
    group = sealed.data["groups"]["closed_action"]
    assert group["source_identity"] == owner["source_identity"]
    assert group["metrics"] == owner["metrics"]
    witness = group["original_native_cash"]
    assert (witness["observation_cutoff_ns"], witness["denomination"], witness["quantum"]) == (
        horizon, "currency:0", "1")
    assert witness["request_identity"] == owner["source"]["request_identity"]
    assert witness["audit_identity"] == owner["source"]["audit_identity"]
    assert witness["posted_fee_basis"] == "AUDITED_NATIVE_POSTINGS_INDEPENDENT_OF_CLIENT_RECEIPT"
    members = witness["members"]
    assert [member["package_id"] for member in members] == [91, 92]
    assert tuple(member["reporting_net_count"] for member in members) == nets
    assert sum(member["posted_fee_count"] for member in members) == posted
    fees = next(metric["value"] for metric in group["metrics"] if metric["metric_id"].endswith(".allocated_fee"))
    assert fees == allocated
    assert [member["completion"]["terminal_at_ns"] for member in members] == [
        18 if horizon >= 18 else None, 24 if horizon >= 24 else None]
    received_sales = [fill for fill in members[1]["received_fills"] if fill["economic_at_ns"] == 21]
    assert not {"quote_cash_count", "physical_observed_at_ns", "fills"} & members[1].keys()
    assert all("physical_at" not in node for node in members[1]["nodes"])
    if horizon >= 21:
        cash = owner["source"]["actions"][1]["native_net_counts"]
        assert cash[0] == -22
        operations = result.financial_audit_page("account.operations", 0)["rows"]
        assert any(row["kind"] == "SpotFill" and row["economic_at"] == 21 for row in operations)
    if horizon < 24:
        assert received_sales == []
    else:
        (sale,) = received_sales
        assert (sale["economic_at_ns"], sale["available_at_ns"], sale["received_at_ns"]) == (21, 21, 24)
        assert sale["report_id"] == members[1]["terminal_fill_receipt"][1]
    if 21 <= horizon < 24:
        assert any(reason.startswith("fill-receipt:") for reason in members[1]["completion"]["pending_obligation_ids"])


def test_native_cash_refuses_other_results_manifests_and_account_routes(monkeypatch):
    earlier = simulate(request(as_of=21))
    result = simulate(request(as_of=24))
    owner = result.closed_outcomes()["closed_action"]
    bundle, reporting = account_review(result, 24, owner)
    foreign = simulate(request(shared=False, as_of=24))
    monkeypatch.setattr(QuantBTEndpoint, "simulate", deny_replay)

    with pytest.raises(ValueError, match="scope, currency, cutoff or source revision"):
        freeze_quick_report_populations(earlier, bundle=bundle, reporting=reporting, ready_ns=24)
    with pytest.raises(ValueError, match="scope, currency, cutoff or source revision"):
        freeze_quick_report_populations(foreign, bundle=bundle, reporting=reporting, ready_ns=24)
    metadata = MappingProxyType({**earlier.metadata, "financial_action_binding_v1":
                                 result.metadata["financial_action_binding_v1"]})
    with pytest.raises(ValueError, match="execution binding mismatch"):
        freeze_quick_report_populations(replace(earlier, metadata=metadata), bundle=bundle,
                                        reporting=reporting, ready_ns=24)
    with pytest.raises(TypeError, match="original V2 result"):
        native_close_account_bundle(result, manifest=bundle.manifest)
    manifest = bundle.manifest.record.data
    del manifest["table_digest"]
    start, end = bundle.record.data["tables"]["economic_path"]
    with_extra_mark = EvidenceBundle.from_frames(manifest, economic_path=[
        start, start | dict(time_ns=12, available_at_ns=12), end])
    with pytest.raises(ValueError, match="reviewed valuation"):
        freeze_quick_report_populations(result, bundle=with_extra_mark, reporting=reporting, ready_ns=24)


def test_quick_archive_preserves_cash_capped_member_and_publication_cutoff(monkeypatch, tmp_path):
    request_value = request(as_of=24)
    orders = request_value.order_bundle
    cap = PackageCashBudgetV1(scope_id=9, account=7, currency=0, maximum_count=300, package_ids=(91, 92))
    packages = PackageExecutionBundleV3(plans=orders.package_bundle.plans, cash_budgets=(cap,))
    result = simulate(replace(request_value, order_bundle=replace(orders, package_bundle=packages)))
    owner = result.closed_outcomes()["closed_action"]
    assert "PACKAGE_INTERNAL_CASH_LIMIT" in result.native.order_execution.report_reasons
    bundle, reporting = account_review(result, 24, owner)
    monkeypatch.setattr(QuantBTEndpoint, "simulate", deny_replay)
    sealed = freeze_quick_report_populations(result, bundle=bundle, reporting=reporting, ready_ns=25)
    path = tmp_path / "native-cash.json"
    path.write_text(sealed.payload)
    role = "development"
    witness = bind_regime_evidence_source(sealed.identity, role=role, start_ns=0, end_ns=24, ready_ns=25)
    dependency = QuickSourceAccessV1.bind(bundle.manifest.identity, "native-cash", owner["source_identity"],
                                         role=role, start_ns=0, end_ns=24, ready_ns=24)
    access = AccessPolicy("native-cash-review", (role,), (bundle.manifest.identity,
                          dependency.witness.manifest_id, witness.manifest_id), 25, "diagnostic")
    plan = APFPlan(asof_ns=25, reporting_currency="currency:0", risk_numeraire="currency:0",
                   calendar="UTC_24x7", frequency_ns=24, allowed_roles=("IS",))
    catalog = EvidenceCatalog((Source("native-cash", str(path), sealed.identity, path.stat().st_size, witness),), access)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    arguments = dict(run=bundle.manifest.key, access=access, source_dependencies=(dependency,),
                     context=QuickContextV1("test-axis", "test-scope", ()),
                     path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION",
                     outputs=("REPORT_CLOSED_ACTION", "REPORT_ACCOUNT_PERIOD", "REPORT_CLOSED_TRADE"),
                     population_catalog=catalog, population_ref=catalog.ref("native-cash"))
    with pytest.raises(PermissionError, match="snapshot cutoff"):
        service.preflight_quick(plan=replace(plan, asof_ns=24), **arguments)
    output = service.preflight_quick(plan=plan, **arguments).data
    assert [row["status"] for row in output["outputs"]] == [
        "compute_from_existing", "missing_evidence", "missing_evidence"]
    witness = output["populations"]["outputs"]["REPORT_CLOSED_ACTION"]["metric_group"]["original_native_cash"]
    closed, rejected = witness["members"]
    assert (closed["package_id"], closed["reporting_net_count"], closed["posted_fee_count"]) == (91, 18, 2)
    assert (rejected["package_id"], rejected["reporting_net_count"], rejected["posted_fee_count"]) == (92, None, 0)
    assert rejected["completion"]["status"] == "open"
    assert rejected["nodes"][0]["disposition"] == "REJECTED_OR_UNFILLED"
    assert service.work["financial_replays"] == service.work["normalizations"] == 0
    altered = sealed.data
    altered["groups"]["closed_action"]["original_native_cash"]["members"][0]["reporting_net_count"] += 1
    changed = Record.of(altered)
    path.write_text(changed.payload)
    with pytest.raises(ValueError, match="source changed"):
        service.preflight_quick(plan=plan, **arguments)

    witness = bind_regime_evidence_source(changed.identity, role=role, start_ns=0, end_ns=24, ready_ns=25)
    changed_access = replace(access, manifests=(*access.manifests, witness.manifest_id))
    changed_catalog = EvidenceCatalog(
        (Source("native-cash", str(path), changed.identity, path.stat().st_size, witness),), changed_access)
    invalid = service.preflight_quick(plan=plan, **(arguments | dict(
        access=changed_access, population_catalog=changed_catalog,
        population_ref=changed_catalog.ref("native-cash")))).data
    assert invalid["populations"]["outputs"]["REPORT_CLOSED_ACTION"]["status"] == "invalid_evidence"
