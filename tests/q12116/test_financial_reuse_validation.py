"""Reuse provenance validation; typed fixtures do not execute accounts."""
from dataclasses import replace

import pytest

from quantbt.metrics.work_capture import MetricWorkRecordV1, MetricWorkSnapshotV1
from quantbt.optimization.financial_work_ledger import build_financial_work_ledger
from quantbt.optimization.work_lineage import LogicalTask
from tests.q12116.test_financial_work_ledger import PREBUILT, REQUEST, REVISION, shared, snapshots


def changed(index, **fields):
    lineage, financial = shared()
    tasks = list(lineage.logical_tasks)
    tasks[index] = replace(tasks[index], **fields)
    return replace(lineage, logical_tasks=tuple(tasks)), financial


def metadata(lineage, financial):
    return build_financial_work_ledger(lineage, financial).metadata()


@pytest.mark.parametrize("index", [2, 3])
def test_every_declared_reuse_generation_requires_binding(index):
    result = metadata(*changed(index, generations_bound=False))
    assert f"generation_binding_missing:{index + 1}" in result["reasons"]
    assert not result["coverage_complete"]
    assert result["counters"]["fills"]["status"] == "UNAVAILABLE"
    assert result["work_units"][1]["counters"][2]["value"] == 3


@pytest.mark.parametrize("index,fields,reason", [
    (2, {"execution_key": "foreign"}, "alias execution key identity mismatch"),
    (2, {"reused_from_execution_attempt_id": "second"}, "alias reused attempt identity mismatch"),
    (2, {"request_contract": "f" * 64}, "reused task request identity mismatch"),
    (3, {"request_contract": "f" * 64}, "reused task request identity mismatch"),
    (1, {"execution_attempt_id": "first"}, "duplicate physical execution attempt ID"),
])
def test_supplied_foreign_reuse_or_duplicate_physical_identity_rejects(index, fields, reason):
    with pytest.raises(ValueError, match=reason):
        metadata(*changed(index, **fields))


@pytest.mark.parametrize("fields", [
    {}, {"execution_key": "exact"}, {"reused_from_execution_attempt_id": "first"},
    {"request_contract": REQUEST},
    {"execution_key": "exact", "reused_from_execution_attempt_id": "first", "request_contract": REQUEST},
])
def test_optional_matching_alias_claims_do_not_duplicate_actual_work(fields):
    result = metadata(*changed(2, **fields))
    assert result["coverage_complete"]
    assert result["generation_dispatches"] == 1 and result["native_invocations"] == 2
    assert result["counters"]["fills"]["value"] == 6


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("fields", [
    {"source_task_id": 1}, {"reused_from_execution_attempt_id": "first"}, {"outcome": "REUSED"},
])
def test_physical_rows_cannot_claim_reuse_disposition(index, fields):
    result = metadata(*changed(index, **fields))
    assert f"physical_task_disposition_mismatch:{index + 1}" in result["reasons"]
    assert not result["coverage_complete"]


@pytest.mark.parametrize("index", [2, 3])
@pytest.mark.parametrize("outcome", ["COMPLETE", "FAILED", "CANCELLED", "NOT_STARTED", "PARTIAL"])
def test_reuse_rows_need_reused_terminal_disposition(index, outcome):
    result = metadata(*changed(index, outcome=outcome))
    task = result["logical_tasks"][index]
    assert f"unresolved_{task['disposition'].lower()}:{index + 1}" in result["reasons"]
    assert not result["coverage_complete"]


@pytest.mark.parametrize("index", [2, 3])
@pytest.mark.parametrize("fields", [
    {"financial_span_id": 2}, {"window_outcome": "COMPLETE"},
    {"window_exception_type": "builtins.ValueError"}, {"account_entered": True},
    {"account_outcome": "COMPLETE"}, {"bridge_invocations": (1,)},
])
def test_reuse_rows_do_not_claim_fresh_account_window_or_bridge(index, fields):
    result = metadata(*changed(index, **fields))
    assert f"reused_task_fresh_account_claim:{index + 1}" in result["reasons"]
    assert not result["coverage_complete"]
    assert result["native_invocations"] == 2


@pytest.mark.parametrize("field,value", [
    ("execution_key", None), ("execution_key", "foreign"),
    ("reused_from_execution_attempt_id", None), ("reused_from_execution_attempt_id", "second"),
])
def test_cache_requires_exact_key_and_original_attempt(field, value):
    result = metadata(*changed(3, **{field: value}))
    assert "unresolved_cache_hit:4" in result["reasons"]
    assert not result["coverage_complete"]


def test_absent_physical_attempt_ids_remain_optional():
    lineage, financial = snapshots()
    assert lineage.logical_tasks[0].execution_attempt_id is None
    assert metadata(lineage, financial)["coverage_complete"]


def metric_for(task_id):
    row = MetricWorkRecordV1(1, None, "FinancialWfoResultV1.full_report", "report_read", None,
        (("source_span_id", None), ("task_ids", (task_id,))), outcome="COMPLETE")
    return MetricWorkSnapshotV1("cold", REVISION, None, 731, 100, (row,), True)


@pytest.mark.parametrize("index", [2, 3])
@pytest.mark.parametrize("fields", [
    {"outcome": "FAILED"}, {"outcome": "COMPLETE"}, {"financial_span_id": 2},
    {"window_outcome": "COMPLETE"}, {"window_exception_type": "builtins.ValueError"},
    {"account_entered": True}, {"account_outcome": "COMPLETE"}, {"bridge_invocations": (1,)},
])
def test_metric_reader_cannot_certify_contradictory_reuse(fields, index):
    lineage, financial = changed(index, **fields)
    with pytest.raises(ValueError, match="unresolved metric alias/cache origin|metric reused task claims fresh financial work"):
        build_financial_work_ledger(lineage, financial, metric=metric_for(index + 1))


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_new_generation_exact_request_reuse_reads_original_account(disposition):
    lineage, financial = snapshots()
    origin = replace(lineage.logical_tasks[0], execution_key="exact", execution_attempt_id="first")
    alias = LogicalTask(2, "candidate_is", (), (3,), disposition=disposition, outcome="REUSED",
        source_task_id=1, generations_bound=True, execution_key="exact", execution_attempt_id="reader",
        reused_from_execution_attempt_id="first", request_contract=REQUEST)
    lineage = replace(lineage, logical_tasks=(origin, alias),
        source_spans=(*lineage.source_spans, replace(lineage.source_spans[0], id=3)))
    result = build_financial_work_ledger(lineage, financial, metric=metric_for(2)).metadata()
    assert result["coverage_complete"] and result["external_metric_attribution_complete"]
    assert result["generation_dispatches"] == 2 and result["native_invocations"] == 1
    assert result["external_metric_source_join"][0]["attribution"] == "BOUND_REUSED_TASK_READ"
    assert result["external_metric_source_join"][0]["financial_bridge_invocations"] == [1]


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_prebuilt_without_strategy_generation_can_reuse_metric_owner(disposition):
    lineage, financial = snapshots()
    origin = replace(lineage.logical_tasks[0], role="selected_replay", labels=PREBUILT,
        generation_ids=(), generations_bound=False, financial_span_id=1,
        execution_key="exact", execution_attempt_id="first")
    row = replace(financial.records[0], source_span_id=1)
    alias = LogicalTask(2, "selected_replay", (), (), disposition=disposition, outcome="REUSED",
        source_task_id=1, execution_key="exact", reused_from_execution_attempt_id="first")
    lineage = replace(lineage, logical_tasks=(origin, alias),
        source_spans=(replace(lineage.source_spans[1], id=1),),
        physical_accounts=(replace(lineage.physical_accounts[0], source_span_id=1),))
    result = build_financial_work_ledger(lineage, replace(financial, records=(row,)), metric=metric_for(2)).metadata()
    assert result["coverage_complete"] and result["external_metric_attribution_complete"]
    assert result["generation_dispatches"] == 0 and result["native_invocations"] == 1
