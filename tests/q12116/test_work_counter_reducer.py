"""Source-only shared reducer contracts for a future sealed cold harness."""

from dataclasses import asdict, replace
import importlib.util
from pathlib import Path
import sys
from types import MappingProxyType

import pytest


SOURCE = Path(__file__).resolve().parents[2] / "src/quantbt/optimization/work_telemetry.py"
SPEC = importlib.util.spec_from_file_location("_q12116_work_counter_reducer_cold", SOURCE)
telemetry = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = telemetry
SPEC.loader.exec_module(telemetry)

CounterEvidence = telemetry.CounterEvidence
DEFINITIONS = telemetry.DEFINITIONS
InvocationIdentity = telemetry.InvocationIdentity
InvocationWork = telemetry.InvocationWork
WorkLedger = telemetry.WorkLedger
aggregate_work = telemetry.aggregate_work
reduce_counters = telemetry._reduce_counter_evidence


def evidence(name, status="MEASURED", value=2):
    source = (telemetry.SOURCES[name] if status == "MEASURED" else
              "missing_producer" if status == "UNAVAILABLE" else
              "execution_contract.not_applicable")
    return CounterEvidence(name, status, value if status == "MEASURED" else None,
                           source, "a" * 64, "" if status == "MEASURED" else "declared")


def counters(status="MEASURED", value=2):
    return tuple(evidence(name, status, value) for name in DEFINITIONS)


def leaf(invocation_id="one", *, observations=None, terminal=True, **kwargs):
    return InvocationWork(invocation_id, "candidate_is", "b" * 64, terminal,
                          counters() if observations is None else observations, **kwargs)


def inputs(work):
    return dict(enabled=work.enabled,
                expected_ids=tuple(r.invocation_id for r in work.expected),
                records={r.invocation_id: r.counters for r in work.leaves},
                incomplete_ids=frozenset(r.invocation_id for r in work.leaves
                                         if not r.terminal or not r.capture_complete))


def expected_counter(name, status, value, missing=()):
    return dict(definition=DEFINITIONS[name], status=status, value=value,
                missing_invocations=list(missing))


def assert_counters(work, expected):
    direct = reduce_counters(**inputs(work))
    assert direct == aggregate_work(work)["counters"] == expected
    assert tuple(direct) == tuple(DEFINITIONS)
    return direct


@pytest.mark.parametrize("status,value", [
    ("MEASURED", 0), ("MEASURED", 7), ("UNAVAILABLE", None),
    ("NOT_APPLICABLE", None),
])
def test_each_status_matches_legacy_reduction_without_zero_filling(status, value):
    record = leaf(observations=counters(status, value))
    work = WorkLedger(True, (record.identity,), (record,))
    assert_counters(work, {
        name: expected_counter(name, status, value,
                               ("one",) if status == "UNAVAILABLE" else ())
        for name in DEFINITIONS
    })


def test_disabled_legacy_schema_is_exact_and_not_a_measured_zero():
    expected = {name: expected_counter(name, "UNAVAILABLE", None) for name in DEFINITIONS}
    work = WorkLedger()
    assert_counters(work, expected)
    assert aggregate_work(work) == dict(
        schema="quantbt.actual_work.ledger.v1", enabled=False, scope="DISJOINT_LEAVES_ONLY",
        coverage_complete=False, counters_available=False, expected_invocations=0,
        invocations=0, missing_invocations=[], incomplete_invocations=[],
        outcomes={"COMPLETE": 0, "FAILED": 0, "CANCELLED": 0, "PARTIAL": 0},
        roles=[], counters=expected, historical_timing_gates_changed=False,
    )


def test_complete_legacy_schema_and_detached_metadata_are_unchanged():
    record = leaf(observations=counters(value=0))
    work = WorkLedger(True, (record.identity,), (record,))
    expected = {name: expected_counter(name, "MEASURED", 0) for name in DEFINITIONS}
    assert_counters(work, expected)
    result = dict(
        schema="quantbt.actual_work.ledger.v1", enabled=True, scope="DISJOINT_LEAVES_ONLY",
        coverage_complete=True, counters_available=True, expected_invocations=1,
        invocations=1, missing_invocations=[], incomplete_invocations=[],
        outcomes={"COMPLETE": 1, "FAILED": 0, "CANCELLED": 0, "PARTIAL": 0},
        roles=["candidate_is"], counters=expected, historical_timing_gates_changed=False,
    )
    assert aggregate_work(work) == result
    assert work.metadata() == {
        **result, "expected_leaves": [asdict(record.identity)],
        "leaves": [{**asdict(record.identity), "terminal": True, "outcome": "COMPLETE",
                    "capture_complete": True, "reason": "",
                    "counters": [asdict(c) for c in record.counters]}],
    }


def test_mixed_evidence_reduces_each_of_the_six_counters_independently():
    first_states = (("MEASURED", 0), ("MEASURED", 2), ("NOT_APPLICABLE", None),
                    ("UNAVAILABLE", None), ("MEASURED", 3), ("NOT_APPLICABLE", None))
    second_states = (("NOT_APPLICABLE", None), ("MEASURED", 5), ("NOT_APPLICABLE", None),
                     ("MEASURED", 4), ("MEASURED", 0), ("MEASURED", 0))
    first = leaf("first", observations=tuple(evidence(name, *state)
                 for name, state in zip(DEFINITIONS, first_states)))
    second = leaf("second", observations=tuple(evidence(name, *state)
                  for name, state in zip(DEFINITIONS, second_states)))
    work = WorkLedger(True, (first.identity, second.identity), (second, first))
    states = (("MEASURED", 0), ("MEASURED", 7), ("NOT_APPLICABLE", None),
              ("UNAVAILABLE", None), ("MEASURED", 3), ("MEASURED", 0))
    assert_counters(work, {
        name: expected_counter(name, status, value, ("first",) if name == "commands" else ())
        for name, (status, value) in zip(DEFINITIONS, states)
    })
    assert aggregate_work(work)["coverage_complete"] is True
    assert aggregate_work(work)["counters_available"] is False


@pytest.mark.parametrize("terminal", [False, True])
def test_missing_partial_and_unavailable_ids_keep_expected_not_record_order(terminal):
    unsupported = leaf("unsupported", observations=tuple(
        evidence(name, "UNAVAILABLE") if name == "fills" else evidence(name)
        for name in DEFINITIONS))
    partial = leaf("partial", terminal=terminal, outcome="PARTIAL", capture_complete=False,
                   reason="capture interrupted")
    captured = leaf("captured")
    missing = InvocationIdentity("missing", "deployment", "c" * 64)
    work = WorkLedger(True, (unsupported.identity, missing, partial.identity, captured.identity),
                      (captured, partial, unsupported))
    assert_counters(work, {
        name: expected_counter(name, "UNAVAILABLE", None,
                               ("unsupported", "missing", "partial") if name == "fills"
                               else ("missing", "partial"))
        for name in DEFINITIONS
    })
    result = aggregate_work(work)
    assert result["missing_invocations"] == ["missing"]
    assert result["incomplete_invocations"] == ["partial"]
    assert partial.counters[0].value == 2


def test_empty_observations_report_every_missing_id_in_roster_order():
    expected = tuple(InvocationIdentity(name, "deployment", "b" * 64)
                     for name in ("z", "a"))
    work = WorkLedger(True, expected)
    assert_counters(work, {name: expected_counter(name, "UNAVAILABLE", None, ("z", "a"))
                           for name in DEFINITIONS})


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
def test_complete_capture_counts_unsuccessful_work_but_incomplete_capture_blocks(outcome):
    record = leaf(outcome=outcome, reason="execution stopped")
    work = WorkLedger(True, (record.identity,), (record,))
    assert_counters(work, {name: expected_counter(name, "MEASURED", 2)
                           for name in DEFINITIONS})
    incomplete = replace(record, capture_complete=False)
    assert_counters(WorkLedger(True, work.expected, (incomplete,)), {
        name: expected_counter(name, "UNAVAILABLE", None, ("one",)) for name in DEFINITIONS
    })


def test_record_and_counter_permutations_preserve_totals_and_do_not_mutate_inputs():
    first, second = leaf("first"), leaf("second", observations=counters(value=5))
    work = WorkLedger(True, (first.identity, second.identity), (first, second))
    arguments = inputs(work)
    before = {**arguments, "records": dict(arguments["records"])}
    original = reduce_counters(**arguments)
    permuted = {**arguments, "records": {
        name: tuple(reversed(values))
        for name, values in reversed(tuple(arguments["records"].items()))
    }}
    assert reduce_counters(**permuted) == original == aggregate_work(work)["counters"]
    assert all(c["value"] == 7 for c in original.values())
    assert arguments == before
    assert tuple(arguments["records"]) == ("first", "second")
    assert arguments["records"]["first"] is first.counters
    original["fills"]["value"] = 999
    original["fills"]["missing_invocations"].append("invented")
    original["commands"]["status"] = "UNAVAILABLE"
    assert reduce_counters(**arguments) == aggregate_work(work)["counters"]
    assert arguments == before
    assert first.counters[2].value == 2


def test_roster_permutation_changes_only_missing_order_and_outputs_are_detached():
    record = leaf("observed", observations=counters("UNAVAILABLE"))
    arguments = dict(enabled=True, expected_ids=("z", "observed", "a"),
                     records={"observed": record.counters}, incomplete_ids=frozenset())
    first = reduce_counters(**arguments)
    second = reduce_counters(**{**arguments, "expected_ids": ("a", "observed", "z")})
    for name in DEFINITIONS:
        assert first[name] == expected_counter(name, "UNAVAILABLE", None,
                                               ("z", "observed", "a"))
        assert second[name] == expected_counter(name, "UNAVAILABLE", None,
                                                ("a", "observed", "z"))
    first["fills"]["missing_invocations"].clear()
    assert first["commands"]["missing_invocations"] == ["z", "observed", "a"]
    assert reduce_counters(**arguments)["fills"]["missing_invocations"] == ["z", "observed", "a"]


@pytest.mark.parametrize("enabled", [0, 1, None, "true", [], object()])
def test_enabled_requires_an_explicit_bool(enabled):
    with pytest.raises(ValueError, match="boolean"):
        reduce_counters(enabled=enabled, expected_ids=(), records={}, incomplete_ids=frozenset())


@pytest.mark.parametrize("expected_ids", [
    ["one"], {"one"}, "one", None, ("one", "one"), ("",), (" one",),
    ("one ",), ("\t",), (1,), (True,), ([],),
])
def test_expected_ids_require_unique_canonical_text_in_an_immutable_tuple(expected_ids):
    with pytest.raises(ValueError):
        reduce_counters(enabled=True, expected_ids=expected_ids, records={},
                        incomplete_ids=frozenset())


@pytest.mark.parametrize("records", [None, [], (), MappingProxyType({})])
def test_records_require_an_exact_dictionary(records):
    with pytest.raises(ValueError, match="dictionary"):
        reduce_counters(enabled=True, expected_ids=("one",), records=records,
                        incomplete_ids=frozenset())


@pytest.mark.parametrize("record_id", ["extra", " one", "", 1, None])
def test_records_cannot_add_unexpected_or_noncanonical_ids(record_id):
    with pytest.raises(ValueError):
        reduce_counters(enabled=True, expected_ids=("one",), records={record_id: counters()},
                        incomplete_ids=frozenset())


@pytest.mark.parametrize("observations", [
    None, [], list(counters()), counters()[:-1], (*counters(), counters()[0]),
    (*counters()[:-1], counters()[0]), (*counters()[:-1], object()),
    tuple(asdict(c) for c in counters()),
])
def test_each_record_requires_exactly_six_distinct_actual_counter_evidence(observations):
    with pytest.raises(ValueError, match="immutable evidence"):
        reduce_counters(enabled=True, expected_ids=("one",), records={"one": observations},
                        incomplete_ids=frozenset())


@pytest.mark.parametrize("incomplete_ids", [
    set(), {"one"}, (), ["one"], None, frozenset({"missing"}), frozenset({1}),
])
def test_incomplete_ids_require_an_immutable_subset_of_observed_records(incomplete_ids):
    with pytest.raises(ValueError):
        reduce_counters(enabled=True, expected_ids=("one", "missing"),
                        records={"one": counters()}, incomplete_ids=incomplete_ids)


def test_disabled_mode_does_not_bypass_evidence_validation():
    with pytest.raises(ValueError, match="immutable evidence"):
        reduce_counters(enabled=False, expected_ids=("one",), records={"one": ()},
                        incomplete_ids=frozenset())
