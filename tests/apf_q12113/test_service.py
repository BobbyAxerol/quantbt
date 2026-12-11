from copy import deepcopy
from dataclasses import asdict, replace
import math
import pickle

import pytest

from quantbt import APF, QuantBTDiagnostics
from quantbt.diagnostics.apf import (DirectoryEvidenceSource, EvidenceBudget, EvidenceBundle, EvidenceManifest,
    InMemoryEvidenceSource, LegacyEvidenceAdapter, ResourceLimit, evidence_from_backtest_result,
    resample_returns)
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.mode5.dossier.records import Record

from .fixtures import DAY, YEAR, bundle, manifest, plan, reseal


def service(*bundles, budget=None):
    return QuantBTDiagnostics(InMemoryEvidenceSource(bundles), budget=budget)


def test_service_and_apf_are_same_implementation_and_digest():
    b = bundle()
    s = service(b)
    assert APF is QuantBTDiagnostics
    a = s.qualify(runs=(b.manifest.key,),plan=plan())
    c = s.apf(runs=(b.manifest.key,),plan=plan())
    assert a.identity == c.identity
    assert s.work["normalizations"] == 1 and s.work["cache_hits"] == 1
    assert s.work["financial_replays"] == 0


def test_cache_is_bound_to_flow_fx_role_revision_and_plan():
    b = bundle()
    s = service(b)
    a = s.prepare_returns(runs=(b.manifest.key,),plan=plan())
    for p in (replace(plan(),risk_numeraire="USDT"),replace(plan(),allowed_roles=("retrospective",)),replace(plan(),year_days=366)):
        assert s.prepare_returns(runs=(b.manifest.key,),plan=p).identity != a.identity
    assert s.work["normalizations"] == 4
    s.clear()
    assert s.retained_cache_bytes == 0


def test_bounded_cache_and_no_partial_output_for_resource_limit():
    b = bundle()
    s = service(b,budget=EvidenceBudget(cache_bytes=1))
    s.apf(runs=(b.manifest.key,),plan=plan())
    assert s.retained_cache_bytes == 0
    with pytest.raises(ResourceLimit):
        service(b,budget=EvidenceBudget(max_total_bytes=1)).apf(runs=(b.manifest.key,),plan=plan())


def test_universe_and_common_sample_change_invalidates_sample_plan():
    a = bundle((100.,101.,102.),times=(0,DAY,YEAR))
    b = bundle((100.,100.,101.),times=(0,DAY,YEAR),meta=manifest(run="b"))
    c = bundle((100.,102.),times=(DAY,YEAR),meta=manifest(run="c"))
    s = service(a,b,c)
    first = s.apf(runs=(a.manifest.key,b.manifest.key),plan=plan()).to_dict()
    second = s.apf(runs=(a.manifest.key,b.manifest.key,c.manifest.key),plan=plan()).to_dict()
    assert len(first["comparability"]["sample_plan"]["joint_intervals"]) == 2
    assert len(second["comparability"]["sample_plan"]["joint_intervals"]) == 1
    assert first["snapshot_id"] != second["snapshot_id"]
    fresh = service(a,b,c).apf(runs=(a.manifest.key,b.manifest.key,c.manifest.key),plan=plan())
    assert fresh.to_dict() == second


def test_no_overlap_no_row_number_alignment():
    a = bundle()
    m = manifest(run="b",end=2*YEAR)
    m["clock"]["start_ns"] = YEAR
    b = bundle(times=(YEAR,2*YEAR),meta=m)
    r = service(a,b).apf(runs=(a.manifest.key,b.manifest.key),plan=plan(asof_ns=2*YEAR))
    pair = r.to_dict()["comparability"]["pairs"][0]
    assert pair["simple_overlap"] == 0
    assert pair["status"] == "INSUFFICIENT_OVERLAP"


def test_retrospective_role_stage_and_risk_mismatch_are_visible():
    a = bundle((100.,105.,110.),times=(0,DAY,YEAR))
    m = manifest(run="b",stage="live",evidence_role="full_sample_calibration")
    m["economics"]["fee_profile"] = "different"
    m["economics"]["risk_numeraire"] = "USDT"
    b = bundle((100.,102.,103.),times=(0,DAY,YEAR),meta=m)
    d = service(a,b).apf(runs=(a.manifest.key,b.manifest.key),plan=plan()).to_dict()
    pair = d["comparability"]["pairs"][0]
    assert pair["status"] == "DESCRIPTIVE_ONLY"
    assert "RETROSPECTIVE_OR_INELIGIBLE_ROLE_DESCRIPTIVE_ONLY" in pair["warnings"]
    d = service(a,b).apf(runs=(a.manifest.key,b.manifest.key),plan=plan(purpose="CONTRIBUTION")).to_dict()
    assert "EXECUTION_REPLAY_REQUIRED" in d["comparability"]["pairs"][0]["reasons"]


def test_report_copy_pickle_pages_and_public_disclosure(tmp_path):
    m = manifest()
    m["scope"]["scope_id"] = "private-account-731"
    b = bundle(meta=m)
    r = service(b).apf(runs=(b.manifest.key,),plan=plan())
    for copy in (deepcopy(r),pickle.loads(pickle.dumps(r))):
        d = copy.to_dict()
        d["series"][0]["panel"]["rows"][-1]["physical_equity"] = -100
        assert copy.identity == r.identity and copy.to_json() == r.to_json()
    page = r.page(asdict(b.manifest.key),limit=1).data
    assert page["total_rows"] == 2 and page["next_offset"] == 1
    assert "private-account-731" not in r.to_json(public=True)
    assert '"run_key"' not in r.to_json(public=True)
    target = r.export(tmp_path/"new-report")
    assert (target/"COMMITTED").exists()
    assert (target/"report.json").read_text() == r.to_json()
    with pytest.raises(FileExistsError):
        r.export(target)


def test_explicit_resampling_compounds_and_respects_gaps():
    p = normalize(bundle((100.,150.,75.),times=(0,DAY,2*DAY)),plan(asof_ns=2*DAY))
    c = resample_returns(p,(0,2*DAY)).data["rows"][0]
    assert c["simple_net_return"] == -.25
    assert math.expm1(c["log_net_return"]) == pytest.approx(-.25)
    missing = resample_returns(p,(0,3*DAY)).data["rows"][0]
    assert missing["simple_net_return"] is None
    assert "INCOMPLETE_CONTIGUOUS_COVERAGE" in missing["reasons"]


@pytest.mark.parametrize(
    "values, expected, expected_log",
    [((100., 110., 121.), .21, math.log(1.21)), ((100., 1e-18, 100.), 0., 0.),
     ((100., 110., 0.), -1., None), ((100., 110., -25.), -1.25, None)],
    ids=["ordinary", "positive-tail-recovery", "zero-nav", "negative-nav"],
)
def test_resample_uses_qualified_endpoint_nav(values, expected, expected_log):
    panel = normalize(bundle(values, times=(0, 10, 20)), plan(asof_ns=20))
    result = resample_returns(panel, (0, 20)).data["rows"][0]
    assert result["reasons"] == []
    assert result["available_at_ns"] == 20
    assert result["simple_net_return"] == pytest.approx(expected)
    if expected_log is None:
        assert result["log_net_return"] is None and result["log_reason"] is not None
    else:
        assert result["log_net_return"] == pytest.approx(expected_log)
    if values[1] < 1e-15:
        assert panel.data["rows"][1]["simple_net_return"] == -1.
        assert panel.data["rows"][1]["unit_nav"] > 0.


def test_resample_archive_preserves_late_source_and_opening_clocks(tmp_path):
    from .test_sources import _directory

    data = bundle((100., 110., 100.), times=(0, 10, 20)).record.data
    data["tables"]["economic_path"][0]["available_at_ns"] = 30
    evidence = reseal(data)
    path = tmp_path / "archive"
    _directory(path, evidence)
    for cutoff in (20, 29, 30):
        reader = QuantBTDiagnostics(DirectoryEvidenceSource(path))
        result = reader.prepare_returns(runs=(evidence.manifest.key,), plan=plan(asof_ns=cutoff))
        panel = Record.of(result.to_dict()["series"][0]["panel"])
        view = resample_returns(panel, (0, 10, 20)).data
        assert view["source_panel"] == panel.identity
        assert [row["available_at_ns"] for row in view["rows"]] == [30, 30]
        if cutoff < 30:
            assert all(row["simple_net_return"] is None for row in view["rows"])
        else:
            assert [row["simple_net_return"] for row in view["rows"]] == pytest.approx([.1, 100./110.-1.])
            assert resample_returns(panel, (0, 20)).data["rows"][0]["simple_net_return"] == 0.

    old_panel = panel.data
    for row, receipt in zip(old_panel["rows"], (30, 10, 20), strict=True):
        row.pop("valuation_available_at_ns")
        row["available_at_ns"] = receipt
    historical = resample_returns(Record.of(old_panel), (0, 20)).data["rows"][0]
    assert historical["available_at_ns"] is None
    assert historical["simple_net_return"] == 0.


def test_resample_keeps_segment_and_data_role_boundaries():
    m = manifest(end=20, evidence_role="mixed")
    m["data_role_intervals"] = [dict(start_ns=0, end_ns=10, role="IS"),
                               dict(start_ns=10, end_ns=20, role="strict_OOS")]
    source = bundle((100., 110., 121.), times=(0, 10, 20), meta=m)
    panel = normalize(source, plan(asof_ns=20))
    assert "SEGMENT_OR_DATA_ROLE_BOUNDARY" in resample_returns(panel, (0, 20)).data["rows"][0]["reasons"]
    second = resample_returns(panel, (10, 20)).data["rows"][0]
    assert second["simple_net_return"] == pytest.approx(.1)

    data = source.record.data
    data["tables"]["economic_path"][1]["segment_id"] = "restart"
    data["tables"]["economic_path"][2]["segment_id"] = "restart"
    panel = normalize(reseal(data), plan(asof_ns=20))
    assert resample_returns(panel, (0, 20)).data["rows"][0]["simple_net_return"] is None
    assert resample_returns(panel, (10, 20)).data["rows"][0]["simple_net_return"] == pytest.approx(.1)


def test_legacy_explicit_mapping_and_real_result_adapter():
    import pandas as pd
    from quantbt.core.types import BacktestResult
    frame = pd.DataFrame(dict(t=[0,YEAR],nav=[100.,110.],known=[0,YEAR],valid=["VALID","VALID"],seg=["s","s"]))
    b = LegacyEvidenceAdapter.from_frame(frame,manifest=manifest(),column_map={
        "time_ns":"t","equity":"nav","available_at_ns":"known","status":"valid","segment_id":"seg"})
    assert normalize(b,plan()).data["metrics"]["total_return"]["value"] == pytest.approx(.1)
    index = pd.to_datetime([YEAR],utc=True)
    result = BacktestResult(pd.Series([110.],index=index),pd.Series([.1],index=index),
        pd.DataFrame(index=index),pd.DataFrame(index=index),[],100.,1.)
    before = result.equity.copy()
    b = evidence_from_backtest_result(result,manifest=manifest())
    assert normalize(b,plan()).data["metrics"]["total_return"]["value"] == pytest.approx(.1)
    pd.testing.assert_series_equal(result.equity,before)


def test_mixed_data_roles_not_promoted_by_container_name():
    m = manifest(evidence_role="mixed")
    m["data_role_intervals"] = [dict(start_ns=0,end_ns=DAY,role="IS"),dict(start_ns=DAY,end_ns=YEAR,role="strict_OOS")]
    b = bundle((100.,101.,110.),times=(0,DAY,YEAR),meta=m)
    p = normalize(b,plan()).data
    assert [r["data_role"] for r in p["rows"]] == ["IS","IS","strict_OOS"]
