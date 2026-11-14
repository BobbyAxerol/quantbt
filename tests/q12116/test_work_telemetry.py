"""Cold actual-work ledger contracts; no financial/native execution."""

from dataclasses import FrozenInstanceError, replace
import importlib.util
import json
from pathlib import Path
import sys

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src/quantbt/optimization/work_telemetry.py"
SPEC = importlib.util.spec_from_file_location("_q12116_work_telemetry_cold", SOURCE)
telemetry = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = telemetry
SPEC.loader.exec_module(telemetry)

CounterEvidence = telemetry.CounterEvidence
DEFINITIONS = telemetry.DEFINITIONS
InvocationWork = telemetry.InvocationWork
ROLES = telemetry.ROLES
SOURCES = telemetry.SOURCES
WorkLedger = telemetry.WorkLedger
aggregate_work = telemetry.aggregate_work
deduplicate_work = telemetry.deduplicate_work


def counter(name="fills", value=2):
    return CounterEvidence(name, "MEASURED", value, SOURCES[name], "a" * 64)


def leaf(invocation_id="first", role="candidate_is", value=2, **kwargs):
    return InvocationWork(invocation_id, role, "b" * 64, True,
                          tuple(counter(name, value) for name in DEFINITIONS), **kwargs)


def ledger(*records, expected=None):
    return WorkLedger(True, tuple(r.identity for r in records) if expected is None else expected,
                      tuple(records))


def with_counter(record, evidence):
    return replace(record, counters=tuple(evidence if c.name == evidence.name else c
                                          for c in record.counters))


def unavailable(name="fills", status="UNAVAILABLE"):
    source = ("missing_producer" if status == "UNAVAILABLE"
              else "execution_contract.not_applicable")
    return CounterEvidence(name, status, None, source, "a" * 64, "declared contract")


def test_definitions_and_authorities_match_source_preparation_contract():
    from tools.q121_runtime import sourceprep_contracts as original

    assert dict(DEFINITIONS) == original.DEFINITIONS
    assert dict(SOURCES) == original.SOURCES
    assert ROLES == original.ROLES
    assert len(DEFINITIONS) == 6


@pytest.mark.parametrize("value", [-1, True, False, 1.0, "1", None])
def test_measured_values_are_nonnegative_actual_integer_counts(value):
    with pytest.raises(ValueError, match="nonnegative integer"):
        counter(value=value)


@pytest.mark.parametrize("source", ["len(result.fills)", "target_changes", "report_rows",
                                     "prepared_window.native_calls", ""])
def test_inferred_fills_requested_work_and_subpath_counts_are_not_authorities(source):
    with pytest.raises(ValueError, match="execution authority|source"):
        replace(counter(), source=source)


@pytest.mark.parametrize("name", ["fees", "notional", "sampler_proposals", "unknown"])
def test_no_monetary_or_proposal_counters(name):
    with pytest.raises(ValueError, match="unknown counter"):
        replace(counter(), name=name)


@pytest.mark.parametrize("revision", ["v1.2.1", "a" * 40, "A" * 64, "g" * 64, None])
def test_exact_source_revision_required(revision):
    with pytest.raises(ValueError, match="producer_revision.*SHA256"):
        replace(counter(), producer_revision=revision)


def test_counter_and_leaf_state_are_frozen_and_export_is_detached():
    record = leaf()
    work = ledger(record)
    for obj, attribute, value in ((counter(), "value", 99), (record, "role", "deployment"),
                                  (record.identity, "request_contract", "c" * 64),
                                  (work, "enabled", False)):
        with pytest.raises(FrozenInstanceError):
            setattr(obj, attribute, value)
    with pytest.raises(TypeError):
        DEFINITIONS["fills"] = "report rows"
    exported = work.metadata()
    assert json.loads(json.dumps(exported, allow_nan=False)) == exported
    exported["leaves"][0]["counters"][0]["value"] = 999
    exported["expected_leaves"][0]["role"] = "deployment"
    assert work.leaves[0].counters[0].value == 2
    assert work.expected[0].role == "candidate_is"


@pytest.mark.parametrize("status", ["UNAVAILABLE", "NOT_APPLICABLE"])
def test_missing_and_not_applicable_are_null_with_explicit_authority(status):
    evidence = unavailable(status=status)
    assert evidence.value is None
    for change in ({"value": 0}, {"reason": ""}, {"source": SOURCES["fills"]}):
        with pytest.raises(ValueError):
            replace(evidence, **change)


def test_unknown_status_and_reason_on_measured_evidence_are_rejected():
    with pytest.raises(ValueError, match="status"):
        replace(counter(), status="ESTIMATED")
    with pytest.raises(ValueError, match="execution authority"):
        replace(counter(), reason="probably measured")


@pytest.mark.parametrize("change", [{"status": []}, {"source": []}, {"reason": []}])
def test_mutable_counter_fields_cannot_enter_frozen_evidence(change):
    with pytest.raises(ValueError):
        replace(counter(), **change)


@pytest.mark.parametrize("change", [
    {"invocation_id": ""}, {"invocation_id": " first"}, {"role": "public_parent_total"},
    {"request_contract": "same-account"}, {"request_contract": "B" * 64},
    {"terminal": 1}, {"capture_complete": 1}, {"outcome": "PRUNED"},
    {"outcome": []}, {"reason": []},
])
def test_invalid_identity_parent_rows_and_implicit_state_rejected(change):
    with pytest.raises(ValueError):
        replace(leaf(), **change)


def test_all_six_unique_immutable_counters_required_on_every_leaf():
    record = leaf()
    for counters in (list(record.counters), record.counters[:-1],
                     (*record.counters[:-1], record.counters[0]),
                     (*record.counters[:-1], object())):
        with pytest.raises(ValueError, match="immutable evidence"):
            replace(record, counters=counters)


def test_opt_in_is_explicit_and_disabled_is_not_a_measured_zero():
    result = aggregate_work(WorkLedger())
    assert not result["enabled"] and not result["coverage_complete"]
    assert not result["counters_available"]
    assert all(c["status"] == "UNAVAILABLE" and c["value"] is None
               for c in result["counters"].values())
    with pytest.raises(ValueError, match="opt-in"):
        WorkLedger(expected=(leaf().identity,), leaves=(leaf(),))
    with pytest.raises(ValueError, match="boolean"):
        WorkLedger(enabled=1)
    with pytest.raises(ValueError, match="independent expected"):
        WorkLedger(enabled=True)
    with pytest.raises(ValueError, match="WorkLedger"):
        aggregate_work((leaf(),))


def test_expected_roster_must_be_immutable_unique_and_identity_only():
    record = leaf()
    for expected in ([record.identity], (record,), (record.identity, record.identity)):
        with pytest.raises(ValueError):
            WorkLedger(True, expected, (record,))
    with pytest.raises(ValueError, match="leaf tuple"):
        WorkLedger(True, (record.identity,), [record])


def test_all_roles_and_observed_zeros_aggregate_without_proposal_counts():
    records = tuple(leaf(f"invocation-{i}", role, i) for i, role in enumerate(sorted(ROLES)))
    result = aggregate_work(ledger(*records))
    assert result["coverage_complete"] and result["invocations"] == 6
    assert result["counters_available"]
    assert result["roles"] == sorted(ROLES)
    assert result["outcomes"]["COMPLETE"] == 6
    assert all(c["status"] == "MEASURED" and c["value"] == 15
               for c in result["counters"].values())
    assert aggregate_work(ledger(leaf(value=0)))["counters"]["fills"]["value"] == 0
    assert not result["historical_timing_gates_changed"]


def test_expected_but_missing_failure_leaf_invalidates_every_total():
    first, failed = leaf(), leaf("failed", outcome="FAILED", reason="callback raised")
    result = aggregate_work(ledger(first, expected=(first.identity, failed.identity)))
    assert not result["coverage_complete"]
    assert result["missing_invocations"] == ["failed"]
    for evidence in result["counters"].values():
        assert evidence["status"] == "UNAVAILABLE" and evidence["value"] is None
        assert evidence["missing_invocations"] == ["failed"]


def test_no_observations_still_discloses_full_missing_expected_roster():
    result = aggregate_work(WorkLedger(True, (leaf().identity,)))
    assert result["invocations"] == 0 and result["missing_invocations"] == ["first"]
    assert all(c["value"] is None for c in result["counters"].values())


@pytest.mark.parametrize("change", [{"role": "selected_replay"}, {"request_contract": "c" * 64}])
def test_invocation_id_alone_is_not_coverage(change):
    record = leaf()
    with pytest.raises(ValueError, match="role/request identity mismatch"):
        ledger(replace(record, **change), expected=(record.identity,))


def test_unexpected_and_duplicate_ids_fail_instead_of_silently_dropping_work():
    record = leaf()
    with pytest.raises(ValueError, match="unexpected"):
        ledger(record, leaf("extra"), expected=(record.identity,))
    with pytest.raises(ValueError, match="double count"):
        WorkLedger(True, (record.identity,), (record, record))


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
def test_fully_captured_unsuccessful_work_is_retained_and_counted(outcome):
    record = leaf("stopped", outcome=outcome, reason="owner observed execution stop")
    work = ledger(leaf(), record)
    result = aggregate_work(work)
    assert result["coverage_complete"] and result["outcomes"][outcome] == 1
    assert result["counters"]["strategy_evaluations"]["value"] == 4
    assert work.metadata()["leaves"][1]["reason"] == record.reason


@pytest.mark.parametrize("terminal", [True, False])
def test_partial_prefix_is_preserved_but_never_reported_as_complete_work(terminal):
    record = replace(leaf("partial", outcome="PARTIAL", capture_complete=False,
                          reason="native capture interrupted"), terminal=terminal)
    work = ledger(leaf(), record)
    result = aggregate_work(work)
    assert result["incomplete_invocations"] == ["partial"]
    assert not result["coverage_complete"] and result["outcomes"]["PARTIAL"] == 1
    assert all(c["status"] == "UNAVAILABLE" and c["value"] is None
               for c in result["counters"].values())
    assert work.leaves[1].counters[0].value == 2


def test_financial_completion_does_not_imply_capture_completion():
    record = leaf(capture_complete=False, reason="capture could not be drained")
    result = aggregate_work(ledger(record))
    assert result["outcomes"]["COMPLETE"] == 1
    assert not result["coverage_complete"]
    assert all(c["value"] is None for c in result["counters"].values())


@pytest.mark.parametrize("change", [
    {"outcome": "PARTIAL", "reason": "interrupted"},
    {"terminal": False}, {"outcome": "FAILED"},
    {"outcome": "CANCELLED"}, {"capture_complete": False},
])
def test_partial_and_failure_states_cannot_hide_missing_capture_or_reason(change):
    with pytest.raises(ValueError):
        replace(leaf(), **change)


def test_one_unavailable_producer_invalidates_only_its_counter_total():
    record = with_counter(leaf("unsupported"), unavailable())
    result = aggregate_work(ledger(leaf(), record))
    assert result["coverage_complete"]
    assert not result["counters_available"]
    assert result["counters"]["fills"] == dict(definition=DEFINITIONS["fills"],
        status="UNAVAILABLE", value=None, missing_invocations=["unsupported"])
    assert result["counters"]["commands"]["value"] == 4


def test_all_not_applicable_stays_null_and_mixed_observed_zero_stays_measured():
    record = with_counter(leaf(), unavailable(status="NOT_APPLICABLE"))
    assert aggregate_work(ledger(record))["counters"]["fills"]["status"] == "NOT_APPLICABLE"
    result = aggregate_work(ledger(record, leaf("observed", value=0)))
    assert result["counters"]["fills"]["status"] == "MEASURED"
    assert result["counters"]["fills"]["value"] == 0


def test_explicit_deduplication_only_merges_identical_delivery_copies():
    first, second = leaf(), leaf("second")
    records = deduplicate_work((first, second, replace(first), second))
    assert records == (first, second)
    assert aggregate_work(ledger(*records))["counters"]["fills"]["value"] == 4
    assert deduplicate_work(()) == ()
    with pytest.raises(ValueError, match="leaf tuple"):
        deduplicate_work([first])


@pytest.mark.parametrize("change", [
    {"role": "history_label"}, {"request_contract": "c" * 64},
    {"outcome": "FAILED", "reason": "retry is separate work"},
    {"capture_complete": False, "reason": "earlier snapshot"},
])
def test_conflicting_duplicates_never_hide_retries_or_changed_lineage(change):
    record = leaf()
    with pytest.raises(ValueError, match="conflicting duplicate"):
        deduplicate_work((record, replace(record, **change)))


def test_duplicate_with_different_producer_revision_is_not_lossless_dedup():
    record = leaf()
    changed = with_counter(record, replace(counter(), producer_revision="c" * 64))
    with pytest.raises(ValueError, match="conflicting duplicate"):
        deduplicate_work((record, changed))


def test_duplicate_with_changed_counts_or_status_is_never_a_delivery_copy():
    record = leaf()
    for evidence in (counter(value=3), unavailable(), unavailable(status="NOT_APPLICABLE")):
        with pytest.raises(ValueError, match="conflicting duplicate"):
            deduplicate_work((record, with_counter(record, evidence)))


def test_multiple_missing_sources_are_reported_in_expected_roster_order():
    first, second = leaf(), leaf("second", "observer_forward")
    missing = leaf("missing", "selected_replay").identity
    first = with_counter(first, unavailable())
    second = with_counter(second, unavailable())
    result = aggregate_work(ledger(second, first,
                                  expected=(first.identity, missing, second.identity)))
    assert result["counters"]["fills"]["missing_invocations"] == ["first", "missing", "second"]
    assert result["counters"]["commands"]["missing_invocations"] == ["missing"]
