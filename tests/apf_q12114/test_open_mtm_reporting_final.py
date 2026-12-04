"""Bounded I72-19 public archived-NAV reporting; no execution or model fitting."""

from copy import deepcopy
import json
import pickle

import pytest

from quantbt.diagnostics.apf import EvidenceBundle, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.account import reduce_account
from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from quantbt.metrics.reporting.flow_units import (
    FlowAwareReportingContractV1, UNIT_DRAWDOWN_DETAIL_METRICS, reduce_unit_path,
)
from quantbt.metrics.reporting.inputs import AccountObservations

from tests.apf_q12113.fixtures import flow, flow_manifest, manifest, mark, plan


HOUR = 3_600_000_000_000


def _case(values, times, *, statuses=None, segments=None, frequency=None, meta=None, cashflows=None):
    metadata = manifest(end=times[-1]) if meta is None else deepcopy(meta)
    metadata["clock"]["frequency_ns"] = frequency
    points = [dict(mark(time, value), active_exposure=1., event_refs=["open-position"],
                   status="VALID" if statuses is None else statuses[index],
                   segment_id="s1" if segments is None else segments[index])
              for index, (time, value) in enumerate(zip(times, values))]
    tables = dict(economic_path=points)
    if cashflows is not None:
        tables["cashflows"] = cashflows
    evidence = EvidenceBundle.from_frames(metadata, **tables)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    options = dict(runs=(evidence.manifest.key,), plan=plan(asof_ns=times[-1], frequency_ns=frequency))
    return owner, owner.apf(**options), evidence, options


def _panel(result):
    return result.to_dict()["series"][0]["panel"]


def _canonical(times, nav):
    authority = FlowAwareReportingContractV1("USD", "USD", 365)
    contract = ReportingContractV1(scope="full", unit="account_period", currency="UNIT_NAV",
        baseline_equity=float(nav[0]), baseline_time_ns=int(times[0]), scope_end_ns=int(times[-1]),
        sampling="observed_bar", annual_periods=365., equity_clock="recorded_event",
        calendar_year_days=365., min_cagr_days=0.)
    coverage = ReportingCoverageV1(result_identity=authority.identity, producer="canonical_exact_unitization",
        profile="apf_unit_nav", ledger="unsupported", retained_rows=0, dropped_rows=0,
        reason="APF returns are not a closed-trade/action ledger")
    return reduce_account(AccountObservations(times_ns=times, equity=nav, coverage=coverage), contract,
                          backend="python", retain_episodes=True)


def test_irregular_exact_clocks_project_canonical_recovered_and_open_mtm_episodes():
    times = (0, 2*HOUR+7, 26*HOUR+11, 49*HOUR+19, 73*HOUR+23, 101*HOUR+29)
    _, result, _, _ = _case((100., 80., 90., 100., 75., 80.), times)
    panel = _panel(result)
    reporting = panel["drawdown_reporting"]
    segment = reporting["segments"][0]
    canonical = _canonical(times, [row["unit_nav"] for row in panel["unit_path"]])
    assert panel["status"] == "SUPPORTED_RETURN"
    assert reporting["status"] == "VALID" and reporting["duration_unit"] == "nanoseconds"
    assert segment["same_timestamp_policy"] == "STRICTLY_INCREASING"
    assert segment["episodes"] == canonical.episodes.to_rows()
    for name in UNIT_DRAWDOWN_DETAIL_METRICS:
        expected = canonical.metric(name).to_metadata()
        assert segment["metrics"][name] == expected
        assert panel["metrics"][name] == dict(value=expected["value"], status=expected["status"].upper(),
                                               reason=expected["reason"], unit=expected["unit"])
    recovered, opened = segment["episodes"]
    assert recovered["peak_time_ns"] == 0 and recovered["first_underwater_time_ns"] == times[1]
    assert recovered["trough_time_ns"] == times[1] and recovered["last_underwater_time_ns"] == times[2]
    assert recovered["recovery_time_ns"] == times[3] and recovered["elapsed_ns"] == times[3]
    assert opened["peak_time_ns"] == times[3] and opened["trough_time_ns"] == times[4]
    assert opened["end_time_ns"] == times[5] and opened["elapsed_ns"] == times[5]-times[3]
    assert opened["recovered"] is False and opened["recovery_time_ns"] is None
    assert panel["metrics"]["drawdown.current_open_duration_ns"]["value"] == times[5]-times[3]
    assert panel["metrics"]["drawdown.longest_duration_ns"]["value"] == times[5]-times[3]
    assert panel["metrics"]["drawdown.mean_recovered_duration_ns"]["value"] == times[3]
    assert panel["metrics"]["drawdown.episode_count"]["value"] == 2
    assert panel["worst_periods"]["rows"][0]["row_index"] == 4
    public = json.loads(result.to_json(public=True))["panels"][0]
    assert public["metrics"]["drawdown.current_open_duration_ns"] == panel["metrics"]["drawdown.current_open_duration_ns"]
    markdown = result.markdown()
    assert "Flow-adjusted unit NAV includes open MTM" in markdown
    assert "elapsed durations are UTC nanoseconds" in markdown
    assert str(times[5]-times[3]) in markdown and "Worst observed intervals: VALID" in markdown


def test_worst_period_top_ten_references_preserve_ties_population_and_original_rows():
    times = tuple(index*index*HOUR+index for index in range(14))
    values = tuple(float(2**(14-index)) for index in range(14))
    _, result, evidence, _ = _case(values, times)
    before = evidence.record.payload
    panel = _panel(result)
    worst = panel["worst_periods"]
    assert worst["status"] == "VALID" and worst["unit"] == "ratio"
    assert worst["population_count"] == worst["observed_period_count"] == 13
    assert worst["returned_count"] == worst["limit"] == 10
    assert worst["omitted_count"] == worst["cutoff_tie_omitted_count"] == 3
    assert worst["unqualified_period_count"] == 0
    assert worst["row_reference_basis"] == "ZERO_BASED_PANEL_ROWS"
    assert worst["tie_policy"] == "EXACT_RETURN_TIES_KEEP_SOURCE_CHRONOLOGY_NO_CUTOFF_EXPANSION"
    assert worst["period_basis"] == "OBSERVED_INTERVALS_NOT_RETROFILLED_CALENDAR_DAYS"
    assert [row["row_index"] for row in worst["rows"]] == list(range(1, 11))
    assert [row["period_end_ns"] for row in worst["rows"]] == list(times[1:11])
    for reference in worst["rows"]:
        original = panel["rows"][reference["row_index"]]
        assert set(reference) == {"row_index", "period_start_ns", "period_end_ns", "segment_id", "simple_net_return"}
        assert all(reference[key] == original[key] for key in reference if key != "row_index")
    assert len(panel["rows"]) == len(values) and panel["rows"][0]["simple_net_return"] is None
    assert [row["simple_net_return"] for row in panel["rows"][1:]] == [-.5]*13
    assert evidence.record.payload == before
    assert "10 displayed / 13 qualified; 0 unqualified, 3 omitted (3 tied at cutoff)" in result.markdown()


def test_fully_open_loss_reports_mtm_risk_without_inventing_closed_trade_outcomes():
    times = (0, 3*HOUR+1, 10*HOUR+7, 20*HOUR+17)
    _, result, evidence, _ = _case((100., 90., 70., 50.), times)
    panel = _panel(result)
    assert set(evidence.record.data["tables"]) == {"economic_path"}
    assert all(row["active_exposure"] == 1. for row in panel["rows"])
    assert panel["metrics"]["total_return"]["value"] == -.5
    assert panel["metrics"]["investment_max_drawdown"]["value"] == .5
    assert panel["metrics"]["drawdown.current_open_duration_ns"]["value"] == times[-1]
    assert panel["metrics"]["drawdown.recovered_episode_count"]["value"] == 0
    assert panel["metrics"]["drawdown.mean_recovered_duration_ns"]["value"] is None
    assert panel["metrics"]["worst_period_return"]["value"] == pytest.approx(50/70-1)
    assert panel["worst_periods"]["rows"][0]["row_index"] == 3
    episode = panel["drawdown_reporting"]["segments"][0]["episodes"][0]
    assert episode["depth"] == .5 and episode["recovery_time_ns"] is None
    for name, reason in (("closed_trade_profit_factor", "AUTHORITATIVE_CLOSED_TRADE_LEDGER_REQUIRED"),
                         ("closed_action_win_rate", "AUTHORITATIVE_ACTION_ATTRIBUTION_REQUIRED")):
        assert panel["metrics"][name] == dict(value=None, status="UNAVAILABLE", reason=reason, unit="ratio")
    assert result.to_dict(public=True)["panels"][0]["metrics"]["worst_period_return"] == panel["metrics"]["worst_period_return"]


def test_invalid_valuation_censors_elapsed_duration_at_the_qualified_prefix():
    times = (0, 2*HOUR+7, 5*HOUR+11, 9*HOUR+19)
    _, result, _, _ = _case((100., 80., 50., 100.), times, statuses=("VALID", "VALID", "STALE", "VALID"))
    panel = _panel(result)
    reporting = panel["drawdown_reporting"]
    segment = reporting["segments"][0]
    assert panel["status"] == "PARTIAL" and "VALUATION_STALE" in panel["reasons"]
    assert reporting["status"] == segment["scope_status"] == "OBSERVED_PREFIX_ONLY"
    assert segment["observed_end_ns"] == times[1] and segment["first_blocked_time_ns"] == times[2]
    assert segment["episodes"][0]["end_time_ns"] == times[1]
    assert segment["episodes"][0]["recovery_time_ns"] is None
    duration = panel["metrics"]["drawdown.current_open_duration_ns"]
    assert duration["value"] == times[1] and duration["status"] == "OBSERVED_PREFIX_ONLY"
    assert duration["reason"] == "COMPLETE_INVESTMENT_HORIZON_NOT_QUALIFIED"
    assert [row["simple_net_return"] for row in panel["rows"][2:]] == [None, None]
    assert panel["worst_periods"]["population_count"] == 1
    assert panel["worst_periods"]["unqualified_period_count"] == 2


def test_declared_frequency_gap_is_not_filled_or_presented_as_recovery():
    times = (0, HOUR, 3*HOUR)
    _, result, _, _ = _case((100., 80., 100.), times, frequency=HOUR)
    panel = _panel(result)
    assert "CALENDAR_GAP_OR_FREQUENCY_MISMATCH" in panel["reasons"]
    assert [row["period_end_ns"] for row in panel["rows"]] == list(times)
    assert [row["time_ns"] for row in panel["unit_path"]] == [0, HOUR]
    reporting = panel["drawdown_reporting"]
    assert reporting["missing_clock_policy"] == "OBSERVED_ONLY_NO_RETROFILL"
    assert reporting["status"] == "OBSERVED_PREFIX_ONLY"
    episode = reporting["segments"][0]["episodes"][0]
    assert episode["elapsed_ns"] == HOUR and episode["end_time_ns"] == HOUR
    assert episode["observed_underwater_marks"] == 1 and episode["recovered"] is False
    assert panel["metrics"]["drawdown.current_open_duration_ns"]["value"] == HOUR
    assert panel["worst_periods"]["population_count"] == 1
    assert panel["worst_periods"]["unqualified_period_count"] == 1


def test_recapitalized_segments_keep_crossing_loss_and_independent_episode_clocks():
    times = (0, HOUR+1, 3*HOUR+5, 4*HOUR+7, 7*HOUR+11)
    _, result, _, _ = _case((100., -50., 200., 180., 220.), times, segments=("s1", "s1", "s2", "s2", "s2"))
    panel = _panel(result)
    reporting = panel["drawdown_reporting"]
    assert reporting["status"] == "INDEPENDENT_SEGMENTS_ONLY"
    assert reporting["segment_policy"] == "INDEPENDENT_NO_STITCHING"
    assert panel["metrics"]["total_return"]["value"] is None
    assert panel["metrics"]["investment_max_drawdown"]["value"] == 1.5
    for name in UNIT_DRAWDOWN_DETAIL_METRICS:
        assert panel["metrics"][name]["value"] is None
        assert panel["metrics"][name]["reason"] == "CONTIGUOUS_SINGLE_SEGMENT_REQUIRED_FOR_ELAPSED_DRAWDOWN"
    first, second = reporting["segments"]
    assert [first["segment_id"], second["segment_id"]] == ["s1", "s2"]
    assert first["episodes"][0]["elapsed_ns"] == times[1] and first["episodes"][0]["recovered"] is False
    assert second["episodes"][0]["peak_time_ns"] == times[2]
    assert second["episodes"][0]["recovery_time_ns"] == times[4]
    assert second["episodes"][0]["elapsed_ns"] == times[4]-times[2]
    assert panel["worst_periods"]["rows"][0]["simple_net_return"] == -1.5
    assert panel["worst_periods"]["population_count"] == 3
    assert panel["rows"][2]["simple_net_return"] is None


def test_same_clock_nav_conflicts_withhold_duration_identical_marks_disclose_and_defaults_match():
    boundary, end = 5*HOUR+3, 10*HOUR+7
    cases = (
        ((100., 80.), flow(boundary, 20., 100., 80., kind="FEE", source="account", target="investor"), False),
        ((100., 130.), flow(boundary, 50., 80., 130.), True),
    )
    authority = FlowAwareReportingContractV1("USD", "USD", 365)
    legacy_names = {"account.total_return", "account.cagr_elapsed", "drawdown.max_depth"}
    for values, event, identical in cases:
        _, result, _, _ = _case(values, (0, end), meta=flow_manifest(end=end), cashflows=[event])
        panel = _panel(result)
        path = panel["unit_path"]
        times, nav = [row["time_ns"] for row in path], [row["unit_nav"] for row in path]
        default = reduce_unit_path(times, nav, authority)
        detailed = reduce_unit_path(times, nav, authority, include_drawdown_details=True)
        selected = [index for index in range(len(times)) if index == len(times)-1 or times[index+1] != times[index]]
        canonical = _canonical([times[index] for index in selected], [nav[index] for index in selected])
        expected = {name: canonical.metric(name).to_metadata() for name in legacy_names}
        expected["drawdown.max_depth"]["value"] = scan_ordered_mark_depth(times, nav)
        assert set(default) == legacy_names
        assert json.dumps(default, sort_keys=True) == json.dumps(expected, sort_keys=True)
        assert json.dumps(default, sort_keys=True) == json.dumps({name: detailed[name] for name in legacy_names}, sort_keys=True)
        for target, source in (("total_return", "account.total_return"), ("cagr", "account.cagr_elapsed"),
                               ("investment_max_drawdown", "drawdown.max_depth")):
            assert panel["metrics"][target]["value"] == default[source]["value"]
            assert panel["metrics"][target]["reason"] == default[source]["reason"]
        assert panel["metrics"]["investment_max_drawdown"]["value"] == pytest.approx(.2)
        segment = panel["drawdown_reporting"]["segments"][0]
        assert segment["ordered_mark_count"] == 4
        if identical:
            assert segment["status"] == "VALID"
            assert segment["same_timestamp_policy"] == "IDENTICAL_NAV_MARKS_COALESCED"
            assert segment["duration_mark_count"] == 3 and segment["coalesced_identical_marks"] == 1
            assert segment["episodes"] == canonical.episodes.to_rows()
            assert segment["episodes"][0]["observed_underwater_marks"] == 2
            assert panel["metrics"]["drawdown.current_open_duration_ns"]["value"] == end
        else:
            assert segment["status"] == panel["drawdown_reporting"]["status"] == "UNAVAILABLE"
            assert segment["same_timestamp_policy"] == "DISTINCT_NAV_DURATION_UNAVAILABLE"
            assert segment["duration_mark_count"] is None and segment["episodes"] is None
            assert segment["reason"] == "DISTINCT_NAV_AT_SAME_TIMESTAMP_ELAPSED_DRAWDOWN_UNAVAILABLE"
            for name in UNIT_DRAWDOWN_DETAIL_METRICS:
                assert segment["metrics"][name]["value"] is None
                assert segment["metrics"][name]["sample_count"] == 0
                assert "count" not in segment["metrics"][name]
                assert panel["metrics"][name]["value"] is None


def test_public_projection_snapshot_mutations_cannot_change_source_result_or_warm_cache():
    owner, result, evidence, options = _case((100., 80., 100., 75.), (0, HOUR+1, 4*HOUR+7, 8*HOUR+11))
    payload, identity, source = result.to_json(), result.identity, evidence.record.payload
    for copied in (deepcopy(result), pickle.loads(pickle.dumps(result))):
        detached = copied.to_dict()
        panel = detached["series"][0]["panel"]
        panel["worst_periods"]["rows"].clear()
        panel["drawdown_reporting"]["segments"][0]["episodes"].clear()
        panel["metrics"]["drawdown.current_open_duration_ns"]["value"] = -1
        panel["rows"].clear()
        assert copied.identity == identity and copied.to_json() == payload
    public = result.to_dict(public=True)
    public["panels"][0]["metrics"]["worst_period_return"]["value"] = 999
    warm = owner.apf(**options)
    assert warm.identity == identity and warm.to_json() == result.to_json() == payload
    assert owner.work["normalizations"] == owner.work["cache_hits"] == 1
    assert evidence.record.payload == source
    assert json.loads(payload) == result.to_dict()
