"""Cold signal batch wire contracts; no native imports or account execution."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
import json

import pytest

from quantbt.optimization.legacy_native_work import NativeWorkRow, ROUTE_UNITS
from quantbt.optimization.signal_wfo_work import (
    ExpectedSignalWfoWork, MAX_ROWS, PROBE_SCHEMA, SCHEMA, SCORING_UNIT,
    SignalWfoWorkSnapshot,
)
from quantbt.optimization.target_wfo_work import (
    ExpectedTargetWfoWork, TargetWfoWorkRow, TargetWfoWorkSnapshot,
)

from .test_target_wfo_work import work_fixture as target_fixture


def work_fixture(*, retention="score", roster=None, runtime_id=17, generation=4, call_id=71):
    roster = ((22, 20), (11, 20), (22, 10), (11, 10)) if roster is None else roster
    expected = ExpectedSignalWfoWork(runtime_id, generation, "a" * 64, "b" * 64,
                                     retention, "GENERIC_EXECUTION", roster)
    outputs = {key: i for i, key in enumerate(sorted(roster))}
    rows = [dict(
        input_ordinal=i, output_ordinal=outputs[(candidate, fold)], candidate_id=candidate,
        fold_id=fold, scenario_id=0, request_fingerprint="31" * 32, received=True,
        outcome="NATIVE_SUCCESS", native_work=dict(
            schema=PROBE_SCHEMA, route="GENERIC_EXECUTION", request_fingerprint="31" * 32,
            scoring_unit=SCORING_UNIT, status="COMPLETE", account_starts=1,
            entered_scoring_bars=2, scored_bars=2, opening_baseline_observations=1,
            commands=5, fills=3, last_entered_bar=1, last_completed_bar=1,
            progress_valid=True, capture_complete=True,
        ),
    ) for i, (candidate, fold) in enumerate(roster)]
    return dict(
        schema=SCHEMA, probe_schema=PROBE_SCHEMA, call_id=call_id, call_status="COMPLETE",
        runtime_id=runtime_id, runtime_generation=generation, plan_fingerprint="a" * 64,
        intent_fingerprint="b" * 64, retention=retention, route="GENERIC_EXECUTION",
        capture_complete=True, capture_status="COMPLETE", invalid_reason=None,
        expected_rows=len(roster), received_rows=len(roster), rows=rows,
    ), expected


def unknown_tail(payload, *, call_status="FAILED"):
    payload.update(call_status=call_status, received_rows=1,
                   capture_complete=False, capture_status="INCOMPLETE")
    for row in payload["rows"]:
        row["output_ordinal"] = None
    for row in payload["rows"][1:]:
        row.update(received=False, outcome=None, request_fingerprint=None, native_work=None)


@pytest.mark.parametrize("retention", ["score", "audit"])
def test_signal_wire_is_typed_detached_and_lossless(retention):
    payload, expected = work_fixture(retention=retention)
    before = deepcopy(payload)
    snapshot = SignalWfoWorkSnapshot.parse(payload, expected)
    assert type(snapshot) is SignalWfoWorkSnapshot
    assert type(snapshot.rows[0]) is TargetWfoWorkRow
    assert type(snapshot.rows[0].native_work) is NativeWorkRow
    assert ROUTE_UNITS[snapshot.route] == SCORING_UNIT
    assert [row.output_ordinal for row in snapshot.rows] == [3, 1, 2, 0]
    assert snapshot.rows[0].counts() == dict(account_starts=1, entered_scoring_bars=2,
        scored_bars=2, opening_baseline_observations=1, commands=5, fills=3)
    assert payload == before
    wire = json.loads(json.dumps(snapshot.metadata(), allow_nan=False))
    assert wire == payload
    assert SignalWfoWorkSnapshot.parse(wire, expected) == snapshot
    assert {field.name for field in fields(snapshot)} == set(payload)
    payload["rows"][0]["native_work"]["fills"] = 999
    wire["rows"][0]["candidate_id"] = 999
    assert snapshot.rows[0].counts()["fills"] == 3
    assert snapshot.rows[0].candidate_id == 22
    for value, name in ((snapshot, "call_id"), (snapshot.rows[0], "candidate_id"),
                        (snapshot.rows[0].native_work, "fills"), (expected, "runtime_id")):
        with pytest.raises(FrozenInstanceError):
            setattr(value, name, 1)


def test_target_and_signal_expected_types_cannot_be_substituted():
    signal, signal_expected = work_fixture()
    target, target_expected = target_fixture()
    for parser, payload, expected in (
        (SignalWfoWorkSnapshot, signal, target_expected),
        (TargetWfoWorkSnapshot, target, signal_expected),
        (SignalWfoWorkSnapshot, target, signal_expected),
        (TargetWfoWorkSnapshot, signal, target_expected),
    ):
        before = deepcopy(payload)
        with pytest.raises((TypeError, ValueError)):
            parser.parse(payload, expected)
        assert payload == before


@pytest.mark.parametrize("route", ["DIRECT_TARGET", "SHARED_PORTFOLIO_TARGET", "INTRABAR", None])
def test_signal_expected_route_authority_is_not_coerced(route):
    _, expected = work_fixture()
    with pytest.raises(ValueError, match="route"):
        replace(expected, route=route)


@pytest.mark.parametrize("outcome", ["QUEUED_CANCELED", "DEADLINE_EXCEEDED",
                                    "CONSTRUCTION_FAILED", "BUDGET_EXCEEDED"])
def test_attested_nonexecution_has_exact_zero_counts_and_no_request(outcome):
    payload, expected = work_fixture(roster=((11, 20),))
    payload["rows"][0].update(outcome=outcome, request_fingerprint=None, native_work=None)
    snapshot = SignalWfoWorkSnapshot.parse(payload, expected)
    assert snapshot.capture_complete and set(snapshot.rows[0].counts().values()) == {0}
    assert snapshot.metadata() == payload


def test_budget_nonexecution_does_not_expand_target_acceptance():
    payload, expected = target_fixture(roster=((11, 20),))
    payload["rows"][0].update(outcome="BUDGET_EXCEEDED", request_fingerprint=None, native_work=None)
    with pytest.raises(ValueError, match="outcome"):
        TargetWfoWorkSnapshot.parse(payload, expected)


@pytest.mark.parametrize("outcome", ["NATIVE_FAILED", "NATIVE_UNWOUND", "NATIVE_ABANDONED"])
def test_native_progress_retains_partial_bar_and_commits(outcome):
    payload, expected = work_fixture(roster=((11, 20),))
    status = outcome.removeprefix("NATIVE_")
    complete = status == "FAILED"
    payload.update(call_status=status, capture_complete=complete,
                   capture_status="COMPLETE" if complete else "INCOMPLETE")
    row = payload["rows"][0]
    row.update(outcome=outcome, output_ordinal=None)
    row["native_work"].update(status=status, capture_complete=complete,
                              scored_bars=1, last_completed_bar=0,
                              commands=5 if complete else None)
    snapshot = SignalWfoWorkSnapshot.parse(payload, expected)
    assert snapshot.capture_complete is complete
    assert snapshot.rows[0].counts()["fills"] == 3
    assert snapshot.rows[0].counts()["scored_bars"] == 1
    assert snapshot.metadata() == payload


def test_recovered_worker_unwind_retains_mapping_in_a_returned_complete_batch():
    payload, expected = work_fixture(roster=((11, 20),))
    payload.update(capture_complete=False, capture_status="INCOMPLETE")
    row = payload["rows"][0]
    row["outcome"] = "NATIVE_UNWOUND"
    row["native_work"].update(status="UNWOUND", capture_complete=False, commands=None,
        scored_bars=1, last_completed_bar=0)
    snapshot = SignalWfoWorkSnapshot.parse(payload, expected)
    assert snapshot.call_status == "COMPLETE" and not snapshot.capture_complete
    assert snapshot.rows[0].output_ordinal == 0 and snapshot.rows[0].counts()["commands"] is None
    assert snapshot.rows[0].counts()["scored_bars"] == 1
    assert snapshot.metadata() == payload


@pytest.mark.parametrize("call_status", ["FAILED", "UNWOUND", "ABANDONED"])
def test_unknown_worker_tail_never_invents_nonexecution(call_status):
    payload, expected = work_fixture()
    unknown_tail(payload, call_status=call_status)
    snapshot = SignalWfoWorkSnapshot.parse(payload, expected)
    assert snapshot.rows[0].counts()["fills"] == 3
    assert set(snapshot.rows[1].counts().values()) == {None}
    assert snapshot.received_rows == 1 and not snapshot.capture_complete
    assert snapshot.metadata() == payload


def test_invalid_progress_and_poison_retain_raw_facts_without_certification():
    payload, expected = work_fixture(roster=((11, 20),))
    payload.update(capture_complete=False, capture_status="INVALID", invalid_reason="LOCK_POISONED")
    payload["rows"][0]["native_work"].update(progress_valid=False, capture_complete=False,
                                            entered_scoring_bars=None, commands=None)
    snapshot = SignalWfoWorkSnapshot.parse(payload, expected)
    assert not snapshot.capture_complete and snapshot.capture_status == "INVALID"
    assert snapshot.rows[0].counts()["commands"] is None
    assert snapshot.rows[0].counts()["fills"] == 3
    assert snapshot.metadata() == payload


def test_checked_progress_overflow_remains_unknown_instead_of_wrapping():
    payload, expected = work_fixture(roster=((11, 20),))
    payload.update(call_status="UNWOUND", capture_complete=False, capture_status="INCOMPLETE")
    row = payload["rows"][0]
    row.update(output_ordinal=None, outcome="NATIVE_UNWOUND")
    row["native_work"].update(status="UNWOUND", capture_complete=False, commands=None,
        entered_scoring_bars=None, scored_bars=(1 << 64) - 1,
        last_entered_bar=(1 << 64) - 1, last_completed_bar=(1 << 64) - 2)
    snapshot = SignalWfoWorkSnapshot.parse(payload, expected)
    assert snapshot.rows[0].counts()["entered_scoring_bars"] is None
    assert snapshot.rows[0].counts()["scored_bars"] == (1 << 64) - 1
    assert not snapshot.capture_complete and snapshot.metadata() == payload


@pytest.mark.parametrize("field,value", [
    ("schema", TargetWfoWorkSnapshot.SCHEMA), ("schema", SCHEMA + ".other"),
    ("probe_schema", "other"), ("runtime_id", True), ("runtime_id", 18),
    ("runtime_generation", 5), ("call_id", 0), ("call_id", True),
    ("plan_fingerprint", "c" * 64), ("intent_fingerprint", "c" * 64),
    ("retention", "audit"), ("route", "DIRECT_TARGET"), ("call_status", "CANCELLED"),
    ("expected_rows", 3), ("received_rows", 3), ("capture_complete", 1),
    ("capture_status", "INCOMPLETE"), ("invalid_reason", "UNSUPPORTED"),
])
def test_foreign_header_is_rejected_without_mutation(field, value):
    payload, expected = work_fixture()
    payload[field] = value
    before = deepcopy(payload)
    with pytest.raises(ValueError):
        SignalWfoWorkSnapshot.parse(payload, expected)
    assert payload == before


@pytest.mark.parametrize("field,value", [
    ("route", "DIRECT_TARGET"), ("route", "SHARED_PORTFOLIO_TARGET"),
    ("scoring_unit", TargetWfoWorkSnapshot.SCORING_UNIT), ("scoring_unit", "bars_ge_one"),
    ("schema", "other"), ("request_fingerprint", "ff" * 32), ("status", "FAILED"),
    ("account_starts", 2), ("fills", True), ("commands", -1), ("scored_bars", 1),
    ("last_completed_bar", 0), ("last_entered_bar", 3), ("opening_baseline_observations", 0),
    ("progress_valid", 1), ("capture_complete", 1),
])
def test_probe_units_progress_and_strict_types_are_not_inferred(field, value):
    payload, expected = work_fixture()
    payload["rows"][0]["native_work"][field] = value
    before = deepcopy(payload)
    with pytest.raises(ValueError):
        SignalWfoWorkSnapshot.parse(payload, expected)
    assert payload == before


@pytest.mark.parametrize("mutation", ["duplicate", "foreign_fold", "ordinal", "scenario",
    "missing", "extra", "duplicate_mapping", "private_unknown", "fake_nonexecution",
    "missing_probe", "row_extra", "probe_extra", "header_extra", "tuple_rows"])
def test_exact_roster_mapping_and_nonexecution_negatives(mutation):
    payload, expected = work_fixture()
    row = payload["rows"][1]
    if mutation == "duplicate": row["candidate_id"] = 22
    elif mutation == "foreign_fold": row["fold_id"] = 99
    elif mutation == "ordinal": row["input_ordinal"] = 0
    elif mutation == "scenario": row["scenario_id"] = 1
    elif mutation == "missing": payload["rows"].pop()
    elif mutation == "extra": payload["rows"].append(deepcopy(row))
    elif mutation == "duplicate_mapping": row["output_ordinal"] = 3
    elif mutation == "private_unknown": row["received"] = False
    elif mutation == "fake_nonexecution": row["outcome"] = "BUDGET_EXCEEDED"
    elif mutation == "missing_probe": row["native_work"] = None
    elif mutation == "row_extra": row["extra"] = None
    elif mutation == "probe_extra": row["native_work"]["extra"] = None
    elif mutation == "header_extra": payload["extra"] = None
    else: payload["rows"] = tuple(payload["rows"])
    with pytest.raises(ValueError):
        SignalWfoWorkSnapshot.parse(payload, expected)


@pytest.mark.parametrize("field,value", [
    ("runtime_id", 0), ("runtime_generation", True), ("plan_fingerprint", "A" * 64),
    ("intent_fingerprint", "x"), ("retention", "other"), ("roster", []), ("roster", ()),
    ("roster", ((11, 20), (11, 20))), ("roster", ((True, 20),)),
    ("roster", ((11, 1 << 32),)), ("roster", ((1 << 64, 20),)),
    ("roster", tuple((i, 0) for i in range(MAX_ROWS + 1))),
])
def test_expected_contract_has_bounded_exact_immutable_identity(field, value):
    _, expected = work_fixture()
    with pytest.raises(ValueError):
        replace(expected, **{field: value})


def test_expected_subclasses_are_not_authority_and_selected_roster_is_exact():
    class Derived(ExpectedSignalWfoWork):
        pass

    payload, expected = work_fixture(retention="audit", roster=((22, 20), (22, 10)))
    derived = Derived(expected.runtime_id, expected.runtime_generation, expected.plan_fingerprint,
                      expected.intent_fingerprint, expected.retention, expected.route, expected.roster)
    with pytest.raises(TypeError, match="typed signal-WFO"):
        SignalWfoWorkSnapshot.parse(payload, derived)
    assert len(SignalWfoWorkSnapshot.parse(payload, expected).rows) == 2
    with pytest.raises(ValueError, match="retention mismatch"):
        SignalWfoWorkSnapshot.parse(payload, replace(expected, retention="score"))
    assert ExpectedTargetWfoWork is not ExpectedSignalWfoWork
