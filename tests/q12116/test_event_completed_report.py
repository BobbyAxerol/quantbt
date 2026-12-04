"""Actual event source through the official reducer, without account execution."""
from copy import deepcopy
import importlib

import pytest

from .test_event_outcomes import cold, liquidation, recorded, round_trip


def report(cold, monkeypatch, result):
    prefix=cold.source.__name__.split(".")[0]
    module=importlib.import_module(prefix+".metrics.reporting.completed_outcomes")
    assert ("quantbt.core.event_outcome_source","EventOutcomeSourceV1") in module._SOURCES
    monkeypatch.setattr(module,"_SOURCES",tuple((name.replace("quantbt.",prefix+".",1),kind)
        for name,kind in module._SOURCES))
    monkeypatch.setattr(module,"_PRODUCER_MODULE",cold.dispatcher.__name__)
    return module.completed_outcome_metrics(result)


def metrics(group):
    return {item["metric_id"].removeprefix("reporting.closed_trade."):item for item in group["metrics"]}


def test_real_event_source_reaches_official_completed_report(cold,monkeypatch):
    result,_=round_trip(cold)
    group=report(cold,monkeypatch,result)
    assert group["status"]=="available" and group["population"]=="closed_position_episode"
    assert group["source_identity"]==result.metadata["executed_outcome_source_v1"].result_identity
    values=metrics(group)
    assert values["closed_count"]["value"]==1 and values["win_rate"]["value"]==1.
    assert values["net_pnl"]["value"]==pytest.approx(19.58)
    assert group["provenance"]["executed_account_reconciliation"]["terminal_equity"]==pytest.approx(1019.58)


def test_real_event_source_reports_empty_denominator_as_undefined(cold,monkeypatch):
    result,_=recorded(cold)
    group=report(cold,monkeypatch,result)
    assert group["status"]=="available"
    values=metrics(group)
    assert values["closed_count"]["value"]==0
    assert values["win_rate"]["status"]=="undefined" and values["win_rate"]["value"] is None


def test_real_event_non_fill_liquidation_retains_source_and_whole_unavailable_reason(cold,monkeypatch):
    result,_=liquidation(cold)
    group=report(cold,monkeypatch,result)
    assert group["status"]=="unavailable" and group["metrics"]==[]
    assert "non-fill liquidation reconciled" in group["reason"]
    assert group["source_identity"]==result.metadata["executed_outcome_source_v1"].result_identity


def test_real_event_corrupted_result_reports_invalid_not_unavailable(cold,monkeypatch):
    result,_=round_trip(cold)
    result.equity=result.equity.copy();result.equity.iloc[-1]+=1
    group=report(cold,monkeypatch,result)
    assert group["status"]=="invalid" and group["metrics"]==[]
    assert "paths" in group["reason"]
