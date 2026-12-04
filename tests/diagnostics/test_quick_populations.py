"""Admission and isolation of original Reporting V1 populations in Quick."""

from dataclasses import replace

import pandas as pd
import pytest

from examples.regime_intelligence_quick import HOUR, completed_account, quick_request
from quantbt.core.results import BacktestResultV2
from quantbt.diagnostics import (
    InMemoryEvidenceSource, QuantBTDiagnostics, bind_regime_evidence_source, freeze_quick_report_populations,
)
from quantbt.diagnostics.apf import EvidenceError
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.execution import ExecutionObservations
from quantbt.metrics.reporting.request import ReportingRequest
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


def setup(*, original_stream_requests=None):
    bundle = completed_account()
    request = quick_request(bundle)
    request["outputs"] = ("STATE_NET_PNL", "REPORT_ACCOUNT_PERIOD", "REPORT_EXECUTION", "REPORT_CLOSED_ACTION")
    equity = pd.Series((100., 110., 88., 96.8), index=pd.date_range("1970", periods=4, freq="h", tz="UTC"))
    result = BacktestResultV2(equity, equity.pct_change(), equity.to_frame(), equity.to_frame(), ["USD"], 100.)
    contract = ReportingContractV1(scope="full", unit="account_period", currency="USD", baseline_equity=100.,
                                   baseline_time_ns=0, scope_end_ns=3*HOUR, sampling="observed_bar",
                                   annual_periods=8760, equity_clock="bar_close")
    coverage = ReportingCoverageV1(result_identity="recorded-result", producer="retained execution",
                                   profile="fixture", ledger="complete", retained_rows=3, dropped_rows=0)
    execution = ExecutionObservations(coverage=coverage, currency="USD", scope_start_ns=0, scope_end_ns=3*HOUR,
                                      witness="recorded aggregate", aggregates=(("fill_count", 3),))
    reporting = ReportingRequest(account=contract, result_identity="recorded-result", execution=execution)
    archive = freeze_quick_report_populations(result, bundle=bundle, reporting=reporting, ready_ns=3*HOUR,
                                              original_stream_requests=original_stream_requests)
    return QuantBTDiagnostics(InMemoryEvidenceSource((bundle,))), request, archive


def read(service, request, path, archive):
    path.write_text(archive.payload)
    witness = bind_regime_evidence_source(archive.identity, role="development", start_ns=0,
                                         end_ns=3*HOUR, ready_ns=archive.data["ready_ns"])
    access = replace(request["access"], manifests=(*request["access"].manifests, witness.manifest_id),
                     cutoff_ns=witness.ready_ns)
    catalog = EvidenceCatalog((Source("report", str(path), archive.identity, path.stat().st_size, witness),), access)
    return service.preflight_quick(**(request | dict(access=access)),
                                   population_catalog=catalog, population_ref=catalog.ref("report")).data


def test_static_reporting_inventory_refuses_original_stream_requests():
    with pytest.raises(EvidenceError, match="original stream requests require an exact V2"):
        setup(original_stream_requests=())


def test_optional_reporting_inventory_preserves_independent_outputs_and_warm_identity(tmp_path):
    service, options, archive = setup()
    separate = service.preflight_quick(**options).data
    first = read(service, options, tmp_path/"report.json", archive)
    assert separate["outputs"][0] == first["outputs"][0]
    assert first["populations"]["outputs"]["REPORT_EXECUTION"]["status"] == "compute_from_existing"
    assert first["populations"]["outputs"]["REPORT_CLOSED_ACTION"]["status"] == "missing_evidence"
    assert service.work["financial_replays"] == service.work["normalizations"] == 0

    data = archive.data
    data["groups"]["closed_action"] = data["groups"]["execution"]
    data["groups"]["execution"]["result_identity"] = "contradictory-result"
    aliased = read(service, options, tmp_path/"altered.json", Record.of(data))
    assert aliased["populations"]["outputs"]["REPORT_ACCOUNT_PERIOD"] == first["populations"]["outputs"]["REPORT_ACCOUNT_PERIOD"]
    assert [row["status"] for row in aliased["outputs"]] == [
        "compute_from_existing", "compute_from_existing", "invalid_evidence", "invalid_evidence"]
    assert aliased["usage_id"] != first["usage_id"]


def test_optional_reporting_inventory_gates_snapshot_cutoff_and_outer_account(tmp_path):
    service, options, archive = setup()
    late = archive.data | dict(ready_ns=3*HOUR + 1)
    with pytest.raises(PermissionError, match="snapshot cutoff"):
        read(service, options, tmp_path/"late.json", Record.of(late))
    wrong = archive.data
    wrong["binding"]["evidence_id"] = "other"
    with pytest.raises(ValueError, match="authorized account"):
        read(service, options, tmp_path/"wrong.json", Record.of(wrong))


def test_reporting_inventory_cannot_override_the_quick_account_scope(tmp_path):
    service, options, archive = setup()
    different_path = options | dict(path_kind="INDEPENDENT_FOLD_RESET")
    result = read(service, different_path, tmp_path/"reset.json", archive)
    assert result["populations"]["outputs"]["REPORT_ACCOUNT_PERIOD"] == {
        "status": "unsupported_tuple", "reason": "CONTINUOUS_PHYSICAL_ACCOUNT_REQUIRED"}

    corrupted = archive.data
    metric = corrupted["groups"]["execution"]["metrics"][0]
    metric.update(status="valid", value=None)
    result = read(service, options, tmp_path/"bad-metric.json", Record.of(corrupted))
    assert result["populations"]["outputs"]["REPORT_EXECUTION"]["status"] == "invalid_evidence"
    assert result["populations"]["outputs"]["REPORT_ACCOUNT_PERIOD"]["status"] == "compute_from_existing"
