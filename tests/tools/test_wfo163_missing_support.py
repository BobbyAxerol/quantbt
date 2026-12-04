"""Dictionary-only support reporting; no optimizer, account, or model execution."""
from copy import deepcopy
import json

import pytest

from tools.q121_runtime.wfo163_study_reporting import support_counts


def record(fold_id, *, learned=True):
    return dict(fold_id=fold_id, meta_proposal_uses_past_matured_forward=learned,
        matured_origins=12)


def observed(fold_id):
    observations = {name: dict(status="VALID", identity=name+"-identity",
        output_ref=name+"-output", raw_sharpe=-2., activity_count=1)
        for name in ("anchor_is", "selected_is", "anchor_forward", "selected_forward")}
    return dict(fold_id=str(fold_id), status="OBSERVED", origin="2022-01-01T00:00:00Z",
        policies={policy: dict(evaluation_id=policy+"-evaluation", measurement_status="VALID",
            missing_operands={}, observations=deepcopy(observations))
            for policy in ("native", "applied")})


def test_full_denominator_includes_roster_records_and_rows_without_mutation():
    detail = dict(payload=dict(roster=[dict(fold_id="0"), dict(fold_id="1")],
        rows=[observed(0), dict(fold_id="3", status="NOT_OBSERVED")]))
    records = [record(0), record(2, learned=False)]
    original = deepcopy((detail, records))

    result = support_counts(detail, records)

    assert (detail, records) == original
    assert result["total_fold_ids"] == ["0", "1", "2", "3"]
    assert result["total_folds"] == 4
    assert result["total_calendar_origins"] == 2
    assert result["paired_origins"] == 1
    assert result["paired_fold_ids"] == ["0"]
    assert result["missing_paired_origins"] == 3
    assert result["missing_paired_fold_ids"] == ["1", "2", "3"]
    missing = {r["fold_id"]: r for r in result["missing_paired_measurements"]}
    assert missing["1"]["row_status"] == missing["2"]["row_status"] == "MISSING_FOLD_RECORD"
    assert missing["3"]["row_status"] == "NOT_OBSERVED"
    for row in missing.values():
        for policy in row["policies"].values():
            assert policy["evaluation_id"] is None
            assert policy["measurement_status"] == "NONE"
            assert policy["reason"] == row["row_status"]
            for measurement in policy["measurements"].values():
                assert measurement == dict(identity=None, output_ref=None, status="NONE",
                    reason=row["row_status"], raw_sharpe=None)
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("status", ["NO_VARIANCE", "INSUFFICIENT_SAMPLE", "PENDING", "OUTCOME_FAILED"])
def test_undefined_pair_keeps_both_policy_and_measurement_identities(status):
    row = observed(8)
    applied = row["policies"]["applied"]
    applied.update(measurement_status="MISSING_OR_UNDEFINED",
        missing_operands=dict(selected_forward=status), measurement_reason="forward unavailable")
    applied["observations"]["selected_forward"].update(
        status=status, raw_sharpe=None, reason="original measurement reason")

    result = support_counts(dict(payload=dict(rows=[row])), [record(8)])

    assert result["total_folds"] == 1
    assert result["total_calendar_origins"] == 1
    assert result["paired_origins"] == result["paired_active_origins"] == 0
    assert result["missing_paired_fold_ids"] == ["8"]
    policies = result["missing_paired_measurements"][0]["policies"]
    assert policies["native"]["evaluation_id"] == "native-evaluation"
    assert policies["native"]["measurement_status"] == "VALID"
    assert policies["native"]["missing_operands"] == {}
    assert policies["applied"]["evaluation_id"] == "applied-evaluation"
    assert policies["applied"]["reason"] == "forward unavailable"
    assert policies["applied"]["missing_operands"] == dict(selected_forward=status)
    assert policies["applied"]["measurements"]["selected_forward"] == dict(
        identity="selected_forward-identity", output_ref="selected_forward-output",
        status=status, reason="original measurement reason", raw_sharpe=None)


@pytest.mark.parametrize("policy", ["native", "applied"])
def test_absent_policy_is_missing_not_a_zero_measurement(policy):
    row = observed(0)
    del row["policies"][policy]

    result = support_counts(dict(payload=dict(rows=[row])), [record(0)])

    assert result["paired_origins"] == 0
    missing = result["missing_paired_measurements"][0]["policies"][policy]
    assert missing["evaluation_id"] is None
    assert missing["measurement_status"] == "NONE"
    assert missing["reason"] == "MISSING_POLICY"
    assert missing["measurements"]["selected_forward"]["raw_sharpe"] is None


def test_null_policy_and_absent_row_status_use_none_labels():
    row = observed(0)
    row["policies"]["applied"] = None
    absent_status = dict(fold_id="1")

    result = support_counts(dict(payload=dict(rows=[row, absent_status])), [record(0), record(1)])

    assert result["paired_origins"] == 0
    missing = result["missing_paired_measurements"]
    assert missing[0]["policies"]["applied"]["measurement_status"] == "NONE"
    assert missing[1]["row_status"] == "NONE"
    assert all(p["measurement_status"] == "NONE" for p in missing[1]["policies"].values())


def test_missing_operand_retains_declared_status_and_fallback_reason():
    row = observed(0)
    applied = row["policies"]["applied"]
    applied.update(measurement_status="MISSING_OR_UNDEFINED",
        missing_operands=dict(selected_forward="MISSING_EXECUTION"))
    del applied["observations"]["selected_forward"]

    result = support_counts(dict(payload=dict(rows=[row])), [record(0)])

    measurement = result["missing_paired_measurements"][0]["policies"]["applied"][
        "measurements"]["selected_forward"]
    assert measurement == dict(identity=None, output_ref=None, status="MISSING_EXECUTION",
        reason="MISSING_EXECUTION", raw_sharpe=None)


def test_nonobserved_row_with_policy_data_stays_outside_pair_mask():
    row = observed(0)
    row["status"] = "NOT_OBSERVED"

    result = support_counts(dict(payload=dict(rows=[row])), [record(0)])

    assert result["paired_origins"] == 0
    assert result["missing_paired_fold_ids"] == ["0"]
    missing = result["missing_paired_measurements"][0]
    assert missing["row_status"] == "NOT_OBSERVED"
    assert all(p["reason"] == "NOT_OBSERVED" for p in missing["policies"].values())


def test_existing_support_metrics_and_keys_are_preserved():
    rows = [dict(observed(i), origin=f"2022-{i+1:02d}-01T00:00:00Z") for i in range(12)]
    rows.append(dict(observed(12), origin="2023-01-01T00:00:00Z"))
    result = support_counts(dict(payload=dict(rows=rows)), [record(i) for i in range(13)])
    added = {"total_fold_ids", "total_folds", "total_calendar_origins", "missing_paired_fold_ids",
        "missing_paired_origins", "missing_paired_measurements"}

    assert {k: v for k, v in result.items() if k not in added} == dict(
        status="SUPPORTED_DESCRIPTIVE_ONLY", shortfalls=[], learned_origins=13,
        minimum_actual_matured_before_fit=12, paired_origins=13, paired_origin_span_days=365.,
        paired_active_origins=13, paired_active_origin_span_days=365.,
        paired_fold_ids=[str(i) for i in range(13)], learned_paired_origins=13,
        learned_paired_origin_span_days=365., learned_paired_fold_ids=[str(i) for i in range(13)],
        learned_paired_active_origins=13, learned_paired_active_origin_span_days=365.,
        learned_paired_active_fold_ids=[str(i) for i in range(13)],
        uncertainty="NOT_ESTIMATED_NO_REGISTERED_CI_PROTOCOL")
    assert result["missing_paired_measurements"] == []


@pytest.mark.parametrize("activity", [None, 0])
def test_missing_activity_and_actual_zero_are_both_inactive_without_changing_pair_count(activity):
    row = observed(0)
    row["policies"]["applied"]["observations"]["selected_forward"]["activity_count"] = activity

    result = support_counts(dict(payload=dict(rows=[row])), [record(0)])

    assert result["paired_origins"] == 1
    assert result["paired_active_origins"] == 0
    assert result["missing_paired_measurements"] == []


def test_empty_support_has_zero_denominator_and_unavailable_fit():
    result = support_counts(dict(payload=dict(rows=[])), [])

    assert result["total_fold_ids"] == result["missing_paired_fold_ids"] == []
    assert result["total_folds"] == result["missing_paired_origins"] == 0
    assert result["total_calendar_origins"] == 0
    assert result["minimum_actual_matured_before_fit"] is None
    assert result["status"] == "INCONCLUSIVE"
