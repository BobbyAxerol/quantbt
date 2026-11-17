"""Cold scalar target-WFO goldens; no native imports or account execution."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json

import pytest

from quantbt.optimization.target_wfo_work import (
    ExpectedTargetWfoWork, PROBE_SCHEMA, SCHEMA, SCORING_UNIT, TargetWfoWorkSnapshot,
)


def work_fixture(*, retention="score", route="DIRECT_TARGET", roster=None):
    roster = ((22, 20), (11, 20), (22, 10), (11, 10)) if roster is None else roster
    expected = ExpectedTargetWfoWork(17, 4, "a" * 64, "b" * 64, retention, route, roster)
    outputs = {key: i for i, key in enumerate(sorted(roster))}
    rows = []
    for ordinal, (candidate, fold) in enumerate(roster):
        rows.append(dict(
            input_ordinal=ordinal, output_ordinal=outputs[(candidate, fold)],
            candidate_id=candidate, fold_id=fold, scenario_id=0,
            request_fingerprint="31" * 32, received=True, outcome="NATIVE_SUCCESS",
            native_work=dict(
                schema=PROBE_SCHEMA, route=route, request_fingerprint="31" * 32,
                scoring_unit=SCORING_UNIT, status="COMPLETE", account_starts=1,
                entered_scoring_bars=2, scored_bars=2, opening_baseline_observations=1,
                commands=5, fills=3, last_entered_bar=1, last_completed_bar=1,
                progress_valid=True, capture_complete=True,
            ),
        ))
    return dict(
        schema=SCHEMA, probe_schema=PROBE_SCHEMA, call_id=71, call_status="COMPLETE",
        runtime_id=17, runtime_generation=4, plan_fingerprint="a" * 64,
        intent_fingerprint="b" * 64, retention=retention, route=route,
        capture_complete=True, capture_status="COMPLETE", invalid_reason=None,
        expected_rows=len(roster), received_rows=len(roster), rows=rows,
    ), expected


@pytest.mark.parametrize("route", ["DIRECT_TARGET", "SHARED_PORTFOLIO_TARGET"])
def test_physical_roster_and_opening_scoring_contract_are_preserved(route):
    payload, expected = work_fixture(route=route)
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    assert [row.output_ordinal for row in result.rows] == [3, 1, 2, 0]
    assert result.rows[0].counts() == dict(account_starts=1, entered_scoring_bars=2,
        scored_bars=2, opening_baseline_observations=1, commands=5, fills=3)
    payload["rows"][0]["native_work"]["fills"] = 999
    assert result.rows[0].counts()["fills"] == 3
    with pytest.raises(FrozenInstanceError):
        result.call_id = 5


@pytest.mark.parametrize("outcome", ["CONSTRUCTION_FAILED", "QUEUED_CANCELED", "DEADLINE_EXCEEDED"])
def test_known_nonexecution_has_no_request_probe_and_exact_zero_work(outcome):
    payload, expected = work_fixture(roster=((11, 20),))
    payload["rows"][0].update(request_fingerprint=None, outcome=outcome, native_work=None)
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    assert result.capture_complete
    assert set(result.rows[0].counts().values()) == {0}


def test_unreturned_tail_is_unknown_and_does_not_erase_received_work():
    payload, expected = work_fixture()
    payload.update(call_status="FAILED", received_rows=1, capture_complete=False, capture_status="INCOMPLETE")
    for row in payload["rows"]:
        row["output_ordinal"] = None
    for row in payload["rows"][1:]:
        row.update(received=False, outcome=None, request_fingerprint=None, native_work=None)
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    assert result.rows[0].counts()["fills"] == 3
    assert result.rows[0].native_work.native_status == "COMPLETE"
    assert set(result.rows[1].counts().values()) == {None}
    assert result.received_rows == 1 and not result.capture_complete


def test_failed_native_account_preserves_entered_but_incomplete_bar_and_commits():
    payload, expected = work_fixture(roster=((11, 20),))
    row = payload["rows"][0]
    row.update(outcome="NATIVE_FAILED")
    row["native_work"].update(status="FAILED", scored_bars=1, last_completed_bar=0)
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    assert result.capture_complete and result.rows[0].native_work.native_status == "FAILED"
    assert result.rows[0].counts()["fills"] == 3
    assert result.rows[0].counts()["entered_scoring_bars"] == 2
    assert result.rows[0].counts()["scored_bars"] == 1


def test_unwind_and_overflow_preserve_partial_probe_without_certifying_it():
    payload, expected = work_fixture(roster=((11, 20),))
    payload.update(call_status="UNWOUND", capture_complete=False, capture_status="INCOMPLETE")
    row = payload["rows"][0]
    row.update(output_ordinal=None, outcome="NATIVE_UNWOUND")
    row["native_work"].update(status="UNWOUND", capture_complete=False, commands=None,
                              scored_bars=1, last_completed_bar=0)
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    assert result.rows[0].counts()["commands"] is None
    assert result.rows[0].counts()["fills"] == 3
    assert not result.capture_complete


def test_selected_audit_identity_cannot_alias_the_scored_retention():
    payload, expected = work_fixture(retention="audit", roster=((22, 20), (22, 10)))
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    assert result.retention == "audit" and len(result.rows) == 2
    with pytest.raises(ValueError, match="retention mismatch"):
        TargetWfoWorkSnapshot.parse(payload, replace(expected, retention="score"))


@pytest.mark.parametrize("field,value", [
    ("schema", "quantbt.target_wfo.actual_work_capture.v2"),
    ("runtime_id", True), ("runtime_id", 18), ("runtime_generation", 5),
    ("plan_fingerprint", "c" * 64), ("intent_fingerprint", "c" * 64),
    ("expected_rows", 3), ("received_rows", 3), ("capture_complete", 1),
    ("capture_status", "INCOMPLETE"), ("invalid_reason", "UNKNOWN_REASON"),
])
def test_header_foreign_or_malformed_authority_is_rejected(field, value):
    payload, expected = work_fixture()
    payload[field] = value
    with pytest.raises(ValueError):
        TargetWfoWorkSnapshot.parse(payload, expected)


@pytest.mark.parametrize("mutation", ["duplicate", "foreign", "missing", "extra", "bad_mapping",
                                       "private_unknown", "fake_nonexecution", "missing_probe"])
def test_roster_and_nonexecution_negatives(mutation):
    payload, expected = work_fixture()
    row = payload["rows"][1]
    if mutation == "duplicate": row.update(candidate_id=22)
    elif mutation == "foreign": row.update(fold_id=99)
    elif mutation == "missing": payload["rows"].pop()
    elif mutation == "extra": payload["rows"].append(deepcopy(row))
    elif mutation == "bad_mapping": row.update(output_ordinal=3)
    elif mutation == "private_unknown": row.update(received=False)
    elif mutation == "fake_nonexecution": row.update(outcome="QUEUED_CANCELED")
    else: row.update(native_work=None)
    with pytest.raises(ValueError):
        TargetWfoWorkSnapshot.parse(payload, expected)


@pytest.mark.parametrize("field,value", [("route", "SHARED_PORTFOLIO_TARGET"),
    ("request_fingerprint", "ff" * 32), ("scoring_unit", "bars_ge_one"),
    ("scored_bars", 1), ("opening_baseline_observations", 0), ("fills", True),
    ("capture_complete", True), ("schema", "other")])
def test_native_probe_contract_is_not_inferred_from_score_rows(field, value):
    payload, expected = work_fixture(roster=((11, 20),))
    if field == "capture_complete":
        payload["rows"][0]["native_work"]["progress_valid"] = False
    payload["rows"][0]["native_work"][field] = value
    with pytest.raises(ValueError):
        TargetWfoWorkSnapshot.parse(payload, expected)


def test_metadata_is_a_detached_copy():
    payload, expected = work_fixture()
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    metadata = result.metadata()
    metadata["rows"][0]["native_work"]["fills"] = 777
    assert result.rows[0].native_work.fills == 3
    assert result.metadata() == payload


def test_metadata_roundtrip_retains_the_versioned_native_wire_schema():
    payload, expected = work_fixture()
    result = TargetWfoWorkSnapshot.parse(payload, expected)
    wire = json.loads(json.dumps(result.metadata(), allow_nan=False))
    assert wire == payload
    assert TargetWfoWorkSnapshot.parse(wire, expected) == result
