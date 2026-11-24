"""Original-entity completion is not a successful-child or closed-trade rate."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from quantbt.backends._completion_reporting import completion_summary
from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult


def task(identity, target, filled, unit="lots", status="INCOMPLETE"):
    return dict(policy_id=identity, task_id=77, quantity_unit=unit,
        counts=dict(original_target_count=target, actual_filled_count=filled),
        actual_entry_task_status=status, reason="DEADLINE_INCOMPLETE")


def report(*tasks, status="COMPLETE"):
    return dict(financial_status=status, algorithms=dict(schema_version=1, tasks=list(tasks)))


def package(identity=10, target=10, matched=5, quantity=False, lifecycle=False):
    return dict(package_id=identity, target_units=target, actual_matched_units=matched,
        quantity_complete=quantity, lifecycle_complete=lifecycle)


def parent(identity=10, original=10, accepted=8, matched=5):
    return dict(package_id=identity, original_target_units=original,
        accepted_target_units=accepted, actual_matched_units=matched, canceled=True, terminal=True)


def with_packages(packages, parents):
    value = report()
    value["packages"] = dict(schema_version=1, packages=packages,
        parent_control=dict(schema_version=1, parents=parents),
        legs=[{"child_retry": 1}] * 50)
    return value


def test_partial_canceled_unfilled_and_success_stay_in_denominator():
    source = report(task(1, 5, 1), task(2, 10, 0), task(3, 10, 10, status="COMPLETE"))
    source["orders"] = dict(order_count=999, original_fill_count=200)
    value = completion_summary(source)["entry_tasks"]
    assert value["denominator"] == value["observed_entity_count"] == 3
    assert value["support"]["quantity"] == dict(complete=1, incomplete=2, unknown=0)
    assert value["quantity_completion_rate"] == pytest.approx(1 / 3)
    assert value["original_macro_completion"] == .4
    assert value["support"]["lifecycle"] == dict(complete=0, incomplete=0, unknown=3)
    assert value["lifecycle_completion_rate"] is None
    assert value["rows"][0]["original_completion"] == .2


def test_equal_entity_ratios_not_mixed_units_or_gross_quantities():
    value = completion_summary(report(task(1, 10, 5), task(2, 100000, 200000, "quote_budget")))["entry_tasks"]
    assert value["original_macro_completion"] == 1.25
    assert value["quantity_completion_rate"] == .5
    assert value["rows"][1]["original_completion"] == 2


def test_unknown_target_kept_with_null_not_excluded_or_zero():
    value = completion_summary(report(task(1, 0, 0), task(2, 10, 10)))["entry_tasks"]
    assert value["denominator"] == 2
    assert value["support"]["quantity"] == dict(complete=1, incomplete=0, unknown=1)
    assert value["original_macro_completion"] is value["quantity_completion_rate"] is None


@pytest.mark.parametrize("status", ["INCOMPLETE", "UNKNOWN_FUTURE_STATUS"])
def test_partial_execution_does_not_certify_full_population(status):
    value = completion_summary(report(task(1, 5, 5), status=status))["entry_tasks"]
    assert value["status"] == "PARTIAL_EXECUTION"
    assert value["observed_entity_count"] == 1
    assert value["denominator"] is value["quantity_completion_rate"] is None
    assert value["original_macro_completion"] is None


def test_unpriceable_execution_population_is_not_valuation_certification():
    value = completion_summary(report(task(1, 5, 1), status="UNPRICEABLE"))
    assert value["execution_complete"] is True
    assert value["financial_status"] == "UNPRICEABLE"
    assert value["entry_tasks"]["denominator"] == 1
    assert "nav" not in value


def test_empty_known_and_missing_rosters_are_distinct():
    known = completion_summary(report())["entry_tasks"]
    missing = completion_summary(dict(financial_status="COMPLETE"))["entry_tasks"]
    assert (known["status"], known["denominator"]) == ("EMPTY", 0)
    assert (missing["status"], missing["denominator"]) == ("UNAVAILABLE", None)
    assert known["quantity_completion_rate"] is missing["quantity_completion_rate"] is None


def test_duplicate_original_policy_rejected_not_counted_as_retry():
    with pytest.raises(ValueError, match="duplicate original entity"):
        completion_summary(report(task(1, 5, 1), task(1, 5, 1)))


@pytest.mark.parametrize("bad", [True, -1, 1., "1", None])
@pytest.mark.parametrize("field", ["original_target_count", "actual_filled_count"])
def test_quantities_fail_closed_on_invalid_canonical_fact(field, bad):
    row = task(1, 5, 1)
    row["counts"][field] = bad
    with pytest.raises(ValueError, match="nonnegative integer"):
        completion_summary(report(row))


@pytest.mark.parametrize("bad", [True, -1, 1., "1", None])
def test_identity_is_not_coerced_from_float_or_bool(bad):
    row = task(bad, 5, 1)
    with pytest.raises(ValueError, match="nonnegative integer"):
        completion_summary(report(row))


@pytest.mark.parametrize("bad", [True, 2, None])
def test_unknown_population_schema_is_not_silently_accepted(bad):
    value = report()
    value["algorithms"]["schema_version"] = bad
    with pytest.raises(ValueError, match="schema"):
        completion_summary(value)


def test_packages_keep_native_lifecycle_separate_from_quantity():
    value = completion_summary(with_packages([package(quantity=True)], []))
    population = value["packages"]
    assert population["denominator"] == 1
    assert population["quantity_completion_rate"] == 1
    assert population["lifecycle_completion_rate"] == 0
    assert population["original_macro_completion"] is None
    assert value["package_parents"]["denominator"] == 0


@pytest.mark.parametrize("accepted,expected,accepted_complete", [(10, .5, False), (8, .625, False), (5, 1., True)])
def test_parent_original_target_survives_cancel_and_amend(accepted, expected, accepted_complete):
    value = completion_summary(with_packages([package()], [parent(accepted=accepted)]))
    population = value["package_parents"]
    assert population["denominator"] == 1
    row = population["rows"][0]
    assert row["original_completion"] == .5
    assert row["accepted_completion"] == expected
    assert row["accepted_quantity_complete"] is accepted_complete
    assert population["quantity_completion_rate"] == 0
    assert population["lifecycle_completion_rate"] is None
    assert row["canceled"] is row["terminal"] is True


@pytest.mark.parametrize("mutation", ["foreign", "mismatched_target", "mismatched_fill", "duplicate_parent", "duplicate_package"])
def test_parent_join_requires_same_original_package(mutation):
    value = with_packages([package()], [parent()])
    if mutation == "foreign":
        value["packages"]["parent_control"]["parents"][0]["package_id"] = 11
    elif mutation == "mismatched_target":
        value["packages"]["parent_control"]["parents"][0]["original_target_units"] = 11
    elif mutation == "mismatched_fill":
        value["packages"]["parent_control"]["parents"][0]["actual_matched_units"] = 4
    elif mutation == "duplicate_parent":
        value["packages"]["parent_control"]["parents"] *= 2
    else:
        value["packages"]["packages"] *= 2
    with pytest.raises(ValueError, match="completion|duplicate"):
        completion_summary(value)


def test_output_detached_and_json_finite():
    source = report(task(1, 5, 1))
    before = deepcopy(source)
    view = completion_summary(source)
    assert source == before
    view["entry_tasks"]["rows"][0]["identity"]["policy_id"] = 100
    assert source == before
    json.dumps(view, allow_nan=False)


def result():
    native = SimpleNamespace(nav=100., collateral_adjusted_value=100., status="COMPLETE",
        lifecycle_status="NO_OUTSTANDING_OBLIGATIONS", carry_visited=0, carry_shortfalls=0,
        carry_rejected=0, carry_outstanding=[])
    return NativeFinancialReplayResult(native, {})


def test_public_opt_in_is_additive_and_default_is_unchanged():
    value = result()
    default = value.summary()
    explicit = value.summary(include_completion=False)
    opted = value.summary(include_completion=True)
    assert default == explicit
    assert "completion_v1" not in default
    assert opted.pop("completion_v1")["entry_tasks"]["status"] == "UNAVAILABLE"
    assert opted == default


@pytest.mark.parametrize("bad", [0, 1, None, "true", []])
def test_public_opt_in_requires_bool(bad):
    with pytest.raises(TypeError, match="exact Python bool"):
        result().summary(include_completion=bad)
