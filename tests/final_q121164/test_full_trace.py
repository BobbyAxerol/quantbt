"""Synthetic controls and parent-run read-only saved-U07 cold checks.

Collection performs no packet read, numerical run, native import or execution.
The saved fixture never calls a financial endpoint, restores a wheel or writes
an archive. Synthetic mappings below are separately authored, not constructed
by copying the comparator's expected fields into an alleged actual result.
"""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import sys

import pytest

from tools.q121_runtime import final164_trace as trace


@pytest.fixture
def synthetic():
    expected = (
        trace.Event("accept", "reports", 0, 1, "place W", (
            trace.Field("economic_at", 1, "ns"), trace.Field("side", 1, "signed_side"),
            trace.Field("side.valid", True, "bool"))),
        trace.Event("fill", "reports", 1, 5, "opportunity 712", (
            trace.Field("economic_at", 5, "ns"), trace.Field("command_id", 10001, "id"),
            trace.Field("revision_id", 1, "revision_id"), trace.Field("side", 1, "signed_side"),
            trace.Field("side.valid", True, "bool"), trace.Field("fill_delta_lots", 1, "lots"),
            trace.Field("fill_price_ticks", 100, "price_ticks"),
            trace.Field("fill_price_ticks.valid", True, "bool"),
            trace.Field("fee_currencies", (0,), "currency_id"),
            trace.Field("fee_counts", (100,), "native_counts[0.01]"))),
        trace.Event("fee-posting", "postings", 0, 5, "one-lot fee", (
            trace.Field("economic_at", 5, "ns"), trace.Field("before_count", 2500, "native_counts[0.01]"),
            trace.Field("after_count", 2400, "native_counts[0.01]"))),
        trace.Event("risk", "terminal", 0, 8, "profile update 701", (
            trace.Field("nav", Fraction(25) - 1, "reporting_currency", True),
            trace.Field("initial_margin", Fraction("0.12") * 100, "reporting_currency", True),
            trace.Field("initial_shortfall", 0, "reporting_currency", True))),
    )
    actual = dict(reports=[
        dict(economic_at=1, available_at=1, received_at=1, side=1, **{"side.valid": True}),
        dict(economic_at=5, available_at=5, received_at=5, command_id=10001, revision_id=1,
            side=1, fill_delta_lots=1, fill_price_ticks=100, fee_currencies=(0,), fee_counts=(100,),
            raw_ids=dict(report_id=4, order_id=10000),
            **{"side.valid": True, "fill_price_ticks.valid": True}),
    ], postings=[dict(economic_at=5, available_at=5, before_count=2500, after_count=2400,
                     raw_ids=dict(operation_id=900, source_event_id=900))],
        terminal=[dict(nav=24., initial_margin=12., initial_shortfall=0.)])
    return actual, expected


def test_independent_synthetic_common_contract(synthetic):
    actual, expected = synthetic
    result = trace.compare_streams(actual, expected)
    assert result["status"] == "PASS_COMMON_CONTRACT"
    assert result["first_divergence"] is None
    assert [row["event"] for row in result["matched_prefix"]] == ["accept", "fill", "fee-posting", "risk"]
    assert all(value.startswith("NOT_ASSERTED") for value in result["not_asserted"].values())


@pytest.mark.parametrize("stream,index,field,value,event,units", [
    ("reports", 1, "fill_price_ticks", 101, "fill", "price_ticks"),
    ("reports", 1, "side", -1, "fill", "signed_side"),
    ("reports", 1, "side.valid", False, "fill", "bool"),
    ("reports", 1, "fill_price_ticks.valid", False, "fill", "bool"),
    ("reports", 1, "fee_counts", (101,), "fill", "native_counts[0.01]"),
    ("reports", 1, "fee_currencies", (1,), "fill", "currency_id"),
    ("reports", 1, "command_id", 10000, "fill", "id"),
    ("reports", 1, "revision_id", 2, "fill", "revision_id"),
    ("reports", 1, "economic_at", 6, "fill", "ns"),
    ("postings", 0, "after_count", 2399, "fee-posting", "native_counts[0.01]"),
    ("terminal", 0, "initial_margin", 24., "risk", "reporting_currency"),
    ("terminal", 0, "initial_shortfall", 2., "risk", "reporting_currency"),
])
def test_synthetic_corruption_retains_first_field_and_prefix(synthetic, stream, index, field, value, event, units):
    actual, expected = synthetic
    positive = trace.compare_streams(actual, expected)
    mutated = deepcopy(actual)
    mutated[stream][index][field] = value
    result = trace.compare_streams(mutated, expected)
    failure = result["first_divergence"]
    assert result["status"] == "FAIL_FIRST_DIVERGENCE"
    assert (failure["event"], failure["field"], failure["units"]) == (event, field, units)
    assert failure["actual"] == (list(value) if isinstance(value, tuple) else value)
    assert failure["cause"] and failure["cause_dag"] == "NOT_ASSERTED"
    stop = next(i for i, row in enumerate(positive["matched_prefix"]) if row["event"] == event)
    assert result["matched_prefix"] == positive["matched_prefix"][:stop]
    assert trace.compare_streams(actual, expected) == positive


def test_synthetic_price_diagnostic_has_both_clocks_raw_ids_and_equal_field_prefix(synthetic):
    actual, expected = synthetic
    actual["reports"][1]["fill_price_ticks"] = 99
    failure = trace.compare_streams(actual, expected)["first_divergence"]
    assert failure["expected"] == 100 and failure["actual"] == 99
    assert failure["expected_clocks"] == dict(economic_at=5, available_at=5, received_at=5)
    assert failure["actual_clocks"] == dict(economic_at=5, available_at=5, received_at=5)
    assert failure["raw_ids"] == dict(report_id=4, order_id=10000)
    assert failure["matched_fields"]["fill_delta_lots"] == 1
    assert "fill_price_ticks" not in failure["matched_fields"]


def test_missing_and_reordered_events_are_not_sorted_or_skipped(synthetic):
    actual, expected = synthetic
    missing = deepcopy(actual)
    missing["reports"].pop()
    failure = trace.compare_streams(missing, expected)["first_divergence"]
    assert (failure["event"], failure["field"], failure["actual"]) == ("fill", "event", "MISSING")
    reordered = deepcopy(actual)
    reordered["reports"].reverse()
    failure = trace.compare_streams(reordered, expected)["first_divergence"]
    assert (failure["event"], failure["field"], failure["expected"], failure["actual"]) == (
        "accept", "economic_at", 1, 5)


def test_integer_fields_are_exact_and_floats_use_only_existing_component_tolerance(synthetic):
    actual, expected = synthetic
    actual["reports"][1]["fill_price_ticks"] = 100.
    assert trace.compare_streams(actual, expected)["first_divergence"]["field"] == "fill_price_ticks"
    actual["reports"][1]["fill_price_ticks"] = 100
    actual["reports"][1]["side.valid"] = 1
    assert trace.compare_streams(actual, expected)["first_divergence"]["field"] == "side.valid"
    actual["reports"][1]["side.valid"] = True
    actual["terminal"][0]["nav"] += 1e-9
    assert trace.compare_streams(actual, expected)["status"] == "PASS_COMMON_CONTRACT"
    actual["terminal"][0]["nav"] += 1e-6
    assert trace.compare_streams(actual, expected)["first_divergence"]["field"] == "nav"


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), None, True])
def test_unavailable_or_nonfinite_risk_is_not_zero(synthetic, value):
    actual, expected = synthetic
    actual["terminal"][0]["initial_shortfall"] = value
    result = trace.compare_streams(actual, expected)
    assert result["first_divergence"]["field"] == "initial_shortfall"
    assert result["status"] == "FAIL_FIRST_DIVERGENCE"


def test_expected_u07_is_independent_and_retains_rejected_amend_provenance():
    expected = trace.expected_u07()
    reports = [e for e in expected if e.stream == "reports"]
    rejected_x = {f.name: f.expected for f in reports[1].fields}
    assert (rejected_x["accepted_count"], rejected_x["working_count"],
            rejected_x["terminal_unfilled_count"]) == (0, 0, 1)
    fill = {f.name: f.expected for f in reports[3].fields}
    assert (fill["command_id"], fill["revision_id"], fill["order_id"]) == (10001, 1, 10000)
    assert fill["fill_price_ticks"] == 100 and fill["fee_counts"] == (100,)
    terminal = next(e for e in expected if e.key == "terminal:account-risk")
    risk = {f.name: f.expected for f in terminal.fields}
    assert (risk["risk.nav"], risk["risk.initial_margin"], risk["risk.maintenance_margin"]) == (24, 12, 5)
    assert risk["risk.initial_shortfall"] == risk["risk.maintenance_shortfall"] == 0
    assert trace.expected_u07() == expected


@pytest.fixture(scope="module")
def saved():
    # This is the sole packet read. A parent must actually run this fixture.
    before = {name for name in sys.modules if name.startswith("_quantbt_native")}
    case, result, expected = trace.read_saved_u07()
    assert {name for name in sys.modules if name.startswith("_quantbt_native")} == before
    return case, result, expected


@pytest.fixture(scope="module")
def saved_positive(saved):
    case, result, expected = saved
    report = trace.audit_u07(case, result, expected=expected)
    assert report["status"] == "PASS_COLD_BOUNDED_FULL_COMMON_CONTRACT"
    assert report["history_oracle"]["status"] == "PASS"
    return report


@pytest.fixture(scope="module")
def modeled_u07_trace():
    from hashlib import sha256

    from quantbt.contracts._shared import canonical_json
    from tests.tools.u04_u07_literal import array, literal
    from tools.q121_runtime.pilot164.u07 import archived_request_bytes
    from tools.q121_runtime.u07164 import successor, validate_successor

    original, result = literal(trace.CASE)
    candidate = successor(original)
    request, _ = validate_successor(original, candidate)
    # The current typed envelope serializes the absent business response plan.
    encoded = canonical_json(request)
    assert sha256(encoded.encode()).hexdigest() == (
        "0ca1d64d054f1d21cf5f7a5d5c19cc457828ce7810d64ad67c7bf405a4809824")
    assert sha256(archived_request_bytes(request)).hexdigest() == trace.BINDING["request_sha256"]
    assert sha256(candidate.expected_json.encode()).hexdigest() == trace.BINDING["expected_sha256"]

    native = result.native
    order = native.order_execution
    # Five authored reports on the one account/symbol. The rejected total amend
    # remains the latest command, but the fill and cancel keep order revision 1.
    ids = order.report_ids.reshape(-1, 6)
    ids[3:, 3] = 10001
    ids[3:, 5] = 4
    order.report_ids_valid.reshape(-1, 6)[:3, 5] = False
    order.report_codes_valid.reshape(-1, 2)[:, 1] = order.report_fill_price_valid
    order.report_fill_price_ticks[~order.report_fill_price_valid] = 0
    order.report_quantities = array([
        (2, 0, 2, 0, 0), (0, 0, 0, 1, 0), (2, 0, 2, 0, 0),
        (2, 1, 1, 0, 1), (2, 1, 0, 1, 1),
    ]).ravel()
    order.report_keys = array([(0, 0)] * 5, "uint32").ravel()
    for name, columns, values in (
        ("report_keys_valid", ("symbol", "account"), [True] * 10),
        ("report_sides_valid", ("side",), [True] * 5),
        ("report_fill_price_valid", ("fill_price_ticks",), order.report_fill_price_valid),
    ):
        order.array_schema.append((name, "bool", len(columns), columns))
        setattr(order, name, array(values, "bool"))
    # At each release the native journal debits the reserved bucket first.
    release_order = [0, 1, 3, 2, 4, 5, 6, 8, 7]
    native.posting_metadata = native.posting_metadata.reshape(-1, 7)[release_order].ravel()
    native.posting_counts = native.posting_counts.reshape(-1, 2)[release_order].ravel()
    native.risk_summary.update(execution_integration_pending=True, planner={"status": "NotRequested"})

    expected = trace.expected_u07()
    positive = trace.audit_u07(candidate, result, expected=expected)
    assert positive["status"] == "PASS_COLD_BOUNDED_FULL_COMMON_CONTRACT", (
        positive["first_divergence"], positive["history_oracle"])
    return candidate, result, expected, positive


def test_u07_archive_rejects_an_explicit_business_response_plan(modeled_u07_trace):
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.order_business import OrderBusinessResponsePlan
    from tools.q121_runtime.pilot164.u07 import archived_request_bytes
    from tools.q121_runtime.request164.preflight import validate_case

    case, _, _, _ = modeled_u07_trace
    request = validate_case(case)
    orders = replace(
        request.financial.order_bundle, business_response_plan=OrderBusinessResponsePlan(responses=()),
    )
    changed = FinancialExecutionRequestV1(financial=replace(request.financial, order_bundle=orders))
    with pytest.raises(ValueError, match="sealed U07 request cannot carry"):
        archived_request_bytes(changed)


def test_saved_packet_full_positive_is_cold_and_input_bound(saved, saved_positive):
    case, result, expected = saved
    assert case.key == trace.CASE
    assert len([e for e in expected if e.stream == "reports"]) == 5
    assert len([e for e in expected if e.stream == "postings"]) == 9
    proof = saved_positive["history_oracle"]
    assert (proof["snapshots_checked"], proof["posting_rows_checked"]) == (34, 9)
    assert proof["nav"] == "24" and proof["paid_fee_counts"] == 100
    assert proof["risk_status"] == "SolventAndLiquid"
    assert "NOT_UNEXPOSED_PARENT_CAUSE_DAG" in proof["causation_scope"]
    before = {name for name in sys.modules if name.startswith("_quantbt_native")}
    assert trace.audit_u07(case, result, expected=expected) == saved_positive
    assert {name for name in sys.modules if name.startswith("_quantbt_native")} == before


@pytest.mark.parametrize("buffer,index,value,event,field,at", [
    ("report_fill_price_ticks", 3, 101, "report:4", "fill_price_ticks", 5),
    ("report_sides", 3, -1, "report:4", "side", 5),
    ("report_sides_valid", 3, False, "report:4", "side.valid", 5),
    ("report_fill_price_valid", 3, False, "report:4", "fill_price_ticks.valid", 5),
    ("report_ids_valid", 3 * 6 + 4, False, "report:4", "revision_id.valid", 5),
    ("report_quantities_valid", 3 * 5 + 2, False, "report:4", "working_count.valid", 5),
    ("report_fee_counts", 0, 101, "report:4", "fee_counts", 5),
    ("report_fee_currencies", 0, 1, "report:4", "fee_currencies", 5),
    ("report_fee_report_ids", 0, 1, "report:1", "fee_report_ids", 1),
    ("report_fee_report_ids", 0, 999, "report:4", "fee_report_ids", 5),
    ("report_times", 3 * 3, 6, "report:4", "economic_at", 5),
    ("report_ids", 3 * 6 + 3, 10000, "report:4", "command_id", 5),
    ("report_ids", 3 * 6 + 4, 2, "report:4", "revision_id", 5),
])
def test_saved_report_negative_controls(modeled_u07_trace, buffer, index, value, event, field, at):
    case, original, expected, positive = modeled_u07_trace
    result = deepcopy(original)
    order = result.native.order_execution
    changed = getattr(order, buffer).copy()
    changed.flat[index] = value
    setattr(order, buffer, changed)
    failure_report = trace.audit_u07(case, result, expected=expected)
    _assert_first(failure_report, positive, event, field, at)
    assert failure_report["history_oracle"]["status"] == "NOT_RUN_ON_PRIOR_DIVERGENCE"


def _assert_first(report, positive, event, field, at):
    assert report["status"] == "FAIL_FIRST_DIVERGENCE"
    failure = report["first_divergence"]
    assert (failure["event"], failure["field"], failure["expected_clocks"]["economic_at"]) == (event, field, at)
    stop = next(i for i, row in enumerate(positive["matched_prefix"]) if row["event"] == event)
    assert report["matched_prefix"] == positive["matched_prefix"][:stop]
    assert failure["expected"] != failure["actual"]
    assert failure["units"] and failure["cause"] and failure["cause_dag"] == "NOT_ASSERTED"


@pytest.mark.parametrize("buffer,index,value,event,field,at", [
    ("posting_counts", 4 * 2 + 1, 2399, "posting:4", "after_count", 5),
    ("posting_metadata", 2 * 7 + 1, 123, "posting:2", "source_matches_operation", 5),
    ("position_posting_lots", 1, 2, "position:fill", "after_lots", 5),
    ("position_posting_basis", 1, 101., "position:fill", "after_basis", 5),
    ("position_posting_keys", 0, 123, "position:fill", "operation_index", 5),
    ("risk_unit_values", 3, 13., "terminal:account-risk", "risk.buffer.initial_margin", 8),
    ("risk_unit_valid", 3, False, "terminal:account-risk", "risk.valid", 8),
])
def test_saved_posting_position_and_risk_buffer_negatives(modeled_u07_trace, buffer, index, value, event, field, at):
    case, original, expected, positive = modeled_u07_trace
    result = deepcopy(original)
    changed = getattr(result.native, buffer).copy()
    changed.flat[index] = value
    setattr(result.native, buffer, changed)
    _assert_first(trace.audit_u07(case, result, expected=expected), positive, event, field, at)


@pytest.mark.parametrize("name,value,field", [
    ("initial_margin", 24., "risk.initial_margin"),
    ("maintenance_margin", 10., "risk.maintenance_margin"),
    ("initial_shortfall", 2., "risk.initial_shortfall"),
    ("profile_revision", 1, "risk.profile_revision"),
    ("status", "MarginBreach", "risk.unit_status"),
])
def test_saved_terminal_risk_is_actual_not_canceled_prospective_completion(modeled_u07_trace, name, value, field):
    case, original, expected, positive = modeled_u07_trace
    result = deepcopy(original)
    result.native.risk_summary["actual"]["units"][0][name] = value
    _assert_first(trace.audit_u07(case, result, expected=expected), positive, "terminal:account-risk", field, 8)


@pytest.mark.parametrize("name", ["posting_count", "audit_posting_rows"])
def test_saved_posting_counters_must_reconcile_rows(saved, saved_positive, name):
    case, original, expected = saved
    result = deepcopy(original)
    setattr(result.native, name, 10)
    _assert_first(trace.audit_u07(case, result, expected=expected), saved_positive, "terminal:stream-counts", name, 8)


def test_saved_missing_extra_and_reordered_reports_preserve_source_order(saved, saved_positive):
    _, result, expected = saved
    streams = trace.project_u07(result)
    missing = deepcopy(streams)
    missing["reports"].pop()
    _assert_first(trace.compare_streams(missing, expected), saved_positive, "report:5", "event", 7)
    reordered = deepcopy(streams)
    reordered["reports"][1:3] = reversed(reordered["reports"][1:3])
    _assert_first(trace.compare_streams(reordered, expected), saved_positive, "report:2", "economic_at", 2)
    extra = deepcopy(streams)
    extra["reports"].append(deepcopy(extra["reports"][-1]))
    # Counts are measured from the stream, never trusted from a mutable summary.
    _assert_first(trace.compare_streams(extra, expected), saved_positive, "terminal:stream-counts", "reports", 8)


def test_saved_checkpoint_is_explicitly_compared_in_addition_to_full_history_oracle(saved, saved_positive):
    case, original, expected = saved
    result = deepcopy(original)
    b = result.observation_history.buffers
    kinds = b["kinds"].reshape(-1)
    clocks = b["clocks"].reshape(-1, 4)
    i = next(i for i in range(len(kinds)) if kinds[i] == 4 and clocks[i, 0] == 4)
    b["nav"] = b["nav"].copy()
    b["nav"].flat[i] = 999.
    _assert_first(trace.audit_u07(case, result, expected=expected), saved_positive, "history:checkpoint:4", "nav", 4)


def test_saved_event_history_remains_subject_to_unchanged_independent_account_oracle(saved):
    case, original, expected = saved
    result = deepcopy(original)
    b = result.observation_history.buffers
    i = next(i for i, kind in enumerate(b["kinds"].reshape(-1)) if kind == 1)
    b["nav"] = b["nav"].copy()
    b["nav"].flat[i] = 999.
    report = trace.audit_u07(case, result, expected=expected)
    assert report["status"] == "FAIL_INDEPENDENT_ACCOUNT_ORACLE"
    assert report["history_oracle"]["status"] == "FAIL"
    assert report["history_oracle"]["first_internal_field"] == "NOT_ASSERTED"
    assert "history NAV" in report["history_oracle"]["error"]


def test_saved_raw_internal_ids_are_not_replaced_with_independent_literal_fictions(saved):
    _, result, _ = saved
    streams = trace.project_u07(result)
    for row in streams["postings"]:
        assert set(row["raw_ids"]) == {"operation_id", "source_event_id"}
        assert row["source_matches_operation"] is True
    for event in trace.expected_u07():
        assert all(field.name not in ("generated_event_id", "operation_id", "source_event_id") for field in event.fields)


def test_observed_values_cannot_be_supplied_as_replacement_expected(saved):
    case, result, expected = saved
    with pytest.raises(ValueError, match="may not be replaced"):
        trace.audit_u07(case, result, expected=expected[:-1])
