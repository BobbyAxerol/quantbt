"""Literal source-only A121-03/A121-06 controls; main owns cold bootstrap."""

from copy import deepcopy
from dataclasses import asdict
import json
import math

import pytest

from quantbt.diagnostics.apf.contracts import EvidenceBudget, EvidenceBundle
from quantbt.diagnostics.apf.models import covariance, risk_components
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
from quantbt.mode5.diagnostics.identity import digest
from tests.apf_q12113.fixtures import DAY, bundle, manifest, mark, plan


def _capture(case, result, **observed):
    canonical = result.to_dict()
    print(json.dumps(dict(case=case, canonical=canonical, **observed),
                     sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    return canonical


def test_a121_03_alias_dollar_economics_and_whole_capital_scaling():
    times = (0, DAY, 2 * DAY, 3 * DAY)
    values = (128., 160., 80., 144.)
    meta = manifest(run="a121-03-original", end=times[-1])
    meta["scope"] = dict(scope_id="original-sleeve", kind="SLEEVE", members=[],
                         attribution="RECONCILED_SLEEVE")
    meta["economics"]["capital_basis"] = "FULL_FUNDED_SCOPE"
    original = bundle(values, times=times, meta=meta)
    aliases = []
    for name in ("left", "right"):
        alias_meta = deepcopy(meta)
        alias_meta["key"]["run_id"] = "a121-03-alias-" + name
        alias_meta["scope"]["scope_id"] = "alias-" + name
        aliases.append(bundle(tuple(v / 2 for v in values), times=times, meta=alias_meta))
    scaled_meta = deepcopy(meta)
    scaled_meta["key"]["run_id"] = "a121-03-double-capital"
    scaled = bundle(tuple(2 * v for v in values), times=times, meta=scaled_meta)
    budget = EvidenceBudget(max_runs=4, max_rows=32, max_total_bytes=128 * 1024,
                            cache_bytes=128 * 1024)
    service = QuantBTDiagnostics(
        InMemoryEvidenceSource((original, *aliases, scaled), budget=budget), budget=budget)
    request_plan = plan(asof_ns=times[-1])
    base = _capture("A121-03/original", service.prepare_returns(
        runs=(original.manifest.key,), plan=request_plan))
    split = _capture("A121-03/two-half-capital-aliases", service.prepare_returns(
        runs=tuple(a.manifest.key for a in aliases), plan=request_plan))
    double = _capture("A121-03/all-capital-doubled", service.prepare_returns(
        runs=(scaled.manifest.key,), plan=request_plan), work=dict(service.work))

    base_panel = base["series"][0]["panel"]
    alias_panels = [s["panel"] for s in split["series"]]
    double_panel = double["series"][0]["panel"]
    panels = [base_panel, *alias_panels, double_panel]
    expected_intervals = [[0, DAY], [DAY, 2 * DAY], [2 * DAY, 3 * DAY]]
    for report, inputs in ((base, (original,)), (split, aliases), (double, (scaled,))):
        assert report["status"] == "QUALIFIED_LEVEL_R"
        assert report["field_manifest"]["first_row"] == "BASELINE_NOT_A_RETURN"
        assert [s["manifest"]["key"] for s in report["series"]] == [
            asdict(b.manifest.key) for b in inputs]
        assert report["comparability"]["sample_plan"]["joint_intervals"] == expected_intervals
        for entry, evidence in zip(report["series"], inputs):
            assert entry["manifest"]["alpha"] == original.manifest.record.data["alpha"]
            assert entry["manifest"]["research_attempt"] == meta["research_attempt"]
            assert entry["manifest"]["table_digest"] == evidence.manifest.record.data["table_digest"]
            assert entry["panel"]["evidence_id"] == evidence.identity
    assert base["comparability"]["counts"] == dict(
        runs=1, families=1, lineages=1, research_attempts=1)
    assert split["comparability"]["counts"] == dict(
        runs=2, families=1, lineages=1, research_attempts=1)
    assert double["comparability"]["counts"] == base["comparability"]["counts"]
    assert len(split["comparability"]["pairs"]) == 1
    pair = split["comparability"]["pairs"][0]
    assert pair["status"] == "DESCRIPTIVE_ONLY"
    assert "SHARED_LINEAGE_NOT_INDEPENDENT_EVIDENCE" in pair["warnings"]
    assert pair["simple_overlap"] == pair["log_overlap"] == 3

    for panel in panels:
        assert panel["status"] == "SUPPORTED_RETURN" and panel["reasons"] == []
        assert panel["qualified_intervals"] == panel["observed_intervals"] == 3
        assert [r["period_end_ns"] for r in panel["rows"]] == list(times)
        assert panel["rows"][0]["net_pnl"] is None
        assert [r["simple_net_return"] for r in panel["rows"]] == [
            r["simple_net_return"] for r in base_panel["rows"]]
        assert [r["log_net_return"] for r in panel["rows"]] == [
            r["log_net_return"] for r in base_panel["rows"]]
        assert all(r["normalization"] == "EXACT" and not r["reasons"] for r in panel["rows"])
        for name in ("total_return", "cagr", "investment_max_drawdown",
                     "physical_funds_growth", "physical_funds_max_drawdown"):
            assert panel["metrics"][name] == base_panel["metrics"][name]
    assert base_panel["rows"][0]["simple_net_return"] is None
    assert base_panel["rows"][0]["log_net_return"] is None
    assert [r["simple_net_return"] for r in base_panel["rows"][1:]] == pytest.approx([.25, -.5, .8])
    assert [r["log_net_return"] for r in base_panel["rows"][1:]] == pytest.approx(
        [math.log(1.25), math.log(.5), math.log(1.8)])
    base_pnl = [r["net_pnl"] for r in base_panel["rows"][1:]]
    split_pnl = [sum(p["rows"][i]["net_pnl"] for p in alias_panels) for i in range(1, 4)]
    doubled_pnl = [r["net_pnl"] for r in double_panel["rows"][1:]]
    assert base_pnl == [32., -80., 64.]
    assert split_pnl == base_pnl
    assert sum(split_pnl) == sum(base_pnl) == 16.
    for panel in alias_panels:
        assert [r["net_pnl"] for r in panel["rows"][1:]] == [v / 2 for v in base_pnl]
    assert doubled_pnl == [2 * v for v in base_pnl]
    assert sum(doubled_pnl) == 2 * sum(base_pnl) == 32.
    assert sum(doubled_pnl) != sum(base_pnl)
    for i, value in enumerate(values):
        assert base_panel["rows"][i]["physical_equity"] == value
        assert sum(p["rows"][i]["physical_equity"] for p in alias_panels) == value
        assert double_panel["rows"][i]["physical_equity"] == 2 * value
    assert service.work["normalizations"] == 4
    assert service.work["financial_replays"] == service.work.get("analysis_runs", 0) == 0


def test_a121_06_declared_cash_holdings_reconcile_and_zero_variance_is_undefined():
    times = (0, DAY, 2 * DAY, 3 * DAY)
    meta = manifest(run="a121-06-declared-cash-only", end=times[-1])
    meta["source_revisions"].append(dict(source_id="cash-capital", revision="1",
        kind="capital", depends_on=[], independent=True))
    tables = dict(
        economic_path=[dict(mark(t, 100.), active_exposure=0.) for t in times],
        cashflows=[],
        capital=[dict(time_ns=t, sequence=2, available_at_ns=t, scope_id="account",
            currency="USD", cash=100., noncash_assets=0., debt=0., other_liabilities=0.,
            economic_nav=100., source_id="cash-capital", revision="1") for t in times],
        exposure=[dict(time_ns=t, sequence=2, available_at_ns=t, scope_id="account",
            cash_holdings=[dict(currency="USD", quantity=100., reporting_value=100.)],
            noncash_holdings=[], debt_balances=[], positions=[], active_exposure=0.,
            source_id="cash-capital", revision="1") for t in times])
    evidence = EvidenceBundle.from_frames(meta, **tables)
    sealed_payload = evidence.record.payload
    expected_digest = digest(tables)
    budget = EvidenceBudget(max_runs=1, max_rows=16, max_total_bytes=64 * 1024,
                            cache_bytes=64 * 1024)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,), budget=budget), budget=budget)
    report = _capture("A121-06/declared-cash-only", service.prepare_returns(
        runs=(evidence.manifest.key,), plan=plan(asof_ns=times[-1])), work=dict(service.work))
    retained = service.catalog(asof_ns=times[-1]).snapshot((evidence.manifest.key,))[0]
    panel = report["series"][0]["panel"]
    zero_covariance = covariance([[r["simple_net_return"]] for r in panel["rows"][1:]], 0.)
    zero_risk = risk_components(zero_covariance["matrix"], [1.])
    print(json.dumps(dict(case="A121-06/retained-input-and-zero-variance",
        retained=retained.record.data, covariance=zero_covariance, risk=zero_risk),
        sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)

    assert evidence.record.payload == sealed_payload
    assert retained.identity == evidence.identity
    assert retained.record.data["tables"] == tables
    assert retained.manifest.record.data["table_digest"] == expected_digest
    assert report["series"][0]["manifest"] == evidence.manifest.record.data
    assert report["series"][0]["manifest"]["table_digest"] == expected_digest
    assert panel["evidence_id"] == evidence.identity
    assert panel["manifest_id"] == evidence.manifest.identity
    inventory = report["input_inventory"][0]
    assert inventory["retained_tables"] == ["capital", "cashflows", "economic_path", "exposure"]
    assert inventory["exposure_status"] == "RETURNED_OBSERVATIONS_ONLY_NOT_LEVEL_E_CERTIFICATION"
    assert inventory["runtime_status"] == "UNAVAILABLE_NOT_INFERRED"
    assert report["series"][0]["manifest"]["observation_status"] == "modeled"
    assert report["series"][0]["manifest"]["economics"] == meta["economics"]
    assert meta["economics"]["flow_contract"] == "ATTESTED_NONE"
    assert meta["economics"]["execution_profile"] == "synthetic"
    assert meta["economics"]["account_profile"] == "netting"
    assert report["status"] == "QUALIFIED_LEVEL_R"
    assert panel["status"] == "SUPPORTED_RETURN"
    assert panel["reasons"] == panel["invalidity"] == []
    assert panel["qualified_intervals"] == panel["observed_intervals"] == 3
    assert [r["period_end_ns"] for r in panel["rows"]] == list(times)
    assert [r["time_ns"] for r in retained.record.data["tables"]["capital"]] == list(times)
    assert [r["time_ns"] for r in retained.record.data["tables"]["exposure"]] == list(times)
    for t, capital, exposure, row in zip(times, tables["capital"], tables["exposure"], panel["rows"]):
        assert capital["time_ns"] == exposure["time_ns"] == row["period_end_ns"] == t
        assert capital["available_at_ns"] == exposure["available_at_ns"] == t
        assert capital["noncash_assets"] == capital["debt"] == capital["other_liabilities"] == 0.
        assert exposure["noncash_holdings"] == exposure["debt_balances"] == exposure["positions"] == []
        assert exposure["cash_holdings"] == [dict(currency="USD", quantity=100., reporting_value=100.)]
        cash = sum(h["reporting_value"] for h in exposure["cash_holdings"])
        assert cash == capital["cash"] == capital["economic_nav"] == 100.
        assert capital["economic_nav"] == (
            cash + capital["noncash_assets"] - capital["debt"] - capital["other_liabilities"])
        assert row["native_equity"] == row["physical_equity"] == capital["economic_nav"]
        assert row["active_exposure"] == exposure["active_exposure"] == 0.
        assert row["unit_nav"] == 1. and row["external_flow"] == 0.
        assert row["normalization"] == "EXACT" and row["log_reason"] is None
    assert report["field_manifest"]["first_row"] == "BASELINE_NOT_A_RETURN"
    for field in ("simple_net_return", "log_net_return", "net_pnl"):
        assert panel["rows"][0][field] is None
        assert [r[field] for r in panel["rows"][1:]] == [0., 0., 0.]
    for name in ("total_return", "cagr", "investment_max_drawdown",
                 "physical_funds_growth", "physical_funds_max_drawdown"):
        metric = panel["metrics"][name]
        assert metric["value"] == 0. and metric["status"] == "VALID" and metric["reason"] is None
    for name, reason in (("closed_trade_profit_factor", "AUTHORITATIVE_CLOSED_TRADE_LEDGER_REQUIRED"),
                         ("closed_action_win_rate", "AUTHORITATIVE_ACTION_ATTRIBUTION_REQUIRED")):
        metric = panel["metrics"][name]
        assert metric["value"] is None and metric["status"] == "UNAVAILABLE"
        assert metric["reason"] == reason
    assert panel["fields_available"] == dict(returns=True, physical_equity=True, exposure=True,
        exposure_table_present_unqualified=True, replay=False)
    assert zero_covariance["observations"] == 3
    assert zero_covariance["matrix"] == [[0.]] and zero_covariance["eigenvalues"] == [0.]
    assert zero_covariance["status"] == "PSD_SINGULAR_NO_INVERSE_CLAIM"
    assert zero_covariance["condition"] is None
    assert zero_risk["variance"] == 0. and zero_risk["variance_components"] == [0.]
    assert zero_risk["status"] == "UNDEFINED_ZERO_VARIANCE"
    assert zero_risk["volatility"] is None and zero_risk["volatility_components"] is None
    assert service.work["normalizations"] == 1
    assert service.work["financial_replays"] == service.work.get("analysis_runs", 0) == 0
