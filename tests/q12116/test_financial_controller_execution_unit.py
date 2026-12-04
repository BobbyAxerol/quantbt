"""Cold execution-delta contract; no native SDK, account or producer attestation."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
import builtins
import json
import pickle
from types import SimpleNamespace

import pytest

from quantbt.optimization.financial_controller_ledger import FinancialControllerWorkLedgerV3
from quantbt.optimization.financial_controller_units import (
    FinancialControllerExecutionLedgerV4, FinancialControllerExecutionOriginV1,
    UNIT as DECLARED_UNIT,
)
from quantbt.optimization.financial_metric_work import FinancialMetricWorkLedgerV2
from quantbt.optimization.financial_work_capture import NativeWorkBinding
from quantbt.optimization.financial_work_ledger import FinancialWorkLedgerV1, build_financial_work_ledger
from quantbt.optimization.work_capture import capture_actual_work
from .test_financial_controller_join import capture, controller_work, observation, packet
from .test_financial_metric_join import metric
from .test_financial_work_ledger import (
    BINDING, NATIVE, REVISION, NativeWorkSnapshotV1 as NativeSnapshot, bridge, native, physical,
)

UNIT = "native_bar_controller_completed_ohlc_range_phases_v1"
FRESH = "fresh_public_bridge_v1"
OBSERVED = "observed_native_prefix_v1"
REFS = ("1" * 64, "2" * 64)
AUTO = object()
NATIVE_COORDS = ("fills", "commands", "scored_bars")
OTHER_COORDS = ("strategy_evaluations", "callbacks", "native_boundary_calls")
COMMAND_ORIGINS = (
    "static_external_submissions", "callback_submissions", "algorithm_submissions",
    "package_submissions", "bar_controller_submissions", "atomic_package_submissions",
)
CONTROLLER_COUNTS = (
    "open_dispatch_attempts", "range_dispatch_attempts", "opened_bar_phases",
    "started_range_phases", "completed_range_phases", "duplicate_open_dispatches",
    "duplicate_range_dispatches",
)


def origin(financial, *, row=None, **changes):
    row = financial.records[0] if row is None else row
    values = dict(run_id=financial.run_id, producer_revision=financial.producer_revision,
        invocation=row.invocation, request_contract=row.request_contract, binding=financial.binding,
        account_owner=row.native_work.account_owner, account_generation=row.native_work.account_generation,
        kind=FRESH, source_refs=REFS)
    return FinancialControllerExecutionOriginV1(**{**values, **changes})


def ledger(lineage, financial, *, origins=AUTO, controller=AUTO, metrics=None):
    if origins is AUTO:
        origins = tuple(origin(financial, row=row) for row in financial.records)
    return build_financial_work_ledger(lineage, financial,
        controller=capture(financial) if controller is AUTO else controller,
        metric=metrics, scoring_unit=UNIT, controller_origins=origins)


def replace_native(lineage, financial, work):
    row = replace(financial.records[0], native_work=work)
    return replace(lineage, physical_accounts=(physical(row),)), replace(financial, records=(row,))


def assert_counter(data, name, status, value):
    assert (data["counters"][name]["status"], data["counters"][name]["value"]) == (status, value)


def account(data):
    return next(unit for unit in data["work_units"] if unit["kind"] == "financial_account")


def assert_native_unavailable(result, *, event_only=False):
    data = result.metadata()
    assert not data["coverage_complete"] and not data["counters_available"]
    for name in NATIVE_COORDS:
        status = "NOT_APPLICABLE" if event_only and name == "scored_bars" else "UNAVAILABLE"
        assert_counter(data, name, status, None)
        evidence = next(c for c in account(data)["counters"] if c["name"] == name)
        assert (evidence["status"], evidence["value"]) == (status, None)
    assert data["reasons"]


def assert_delta(result, lineage, financial, expected, *, route="static"):
    data = result.metadata()
    assert type(result) is FinancialControllerExecutionLedgerV4
    assert type(result.base) is FinancialControllerWorkLedgerV3
    assert result.lineage is lineage and result.financial is financial
    assert data["schema"] == "quantbt.actual_work.financial_ledger.v4"
    assert DECLARED_UNIT == data["scoring_unit"] == UNIT
    assert data["counters"]["scored_bars"]["definition"] == UNIT
    assert data["coverage_complete"] and data["counters_available"]
    assert not data["full_study_qualified"] and not data["required_population_qualified"]
    assert not data["historical_timing_gates_changed"]
    assert result.reasons == () and data["reasons"] == []
    assert set(data["counters"]) == set(NATIVE_COORDS + OTHER_COORDS)
    assert_counter(data, "strategy_evaluations", "MEASURED", 1)
    assert_counter(data, "callbacks", "MEASURED", 0 if route == "static" else 2)
    assert_counter(data, "native_boundary_calls", "MEASURED", 1 if route == "static" else 8)
    leaf = {c["name"]: c for c in account(data)["counters"]}
    for name, value in expected.items():
        status = "NOT_APPLICABLE" if value is None else "MEASURED"
        assert_counter(data, name, status, value)
        assert (leaf[name]["status"], leaf[name]["value"]) == (status, value)
        assert leaf[name]["producer_revision"] == NATIVE
    raw = result.base.metadata()
    changed_fields = {"schema", "counters", "reasons", "work_units", "coverage_complete", "counters_available"}
    for key, value in raw.items():
        if key not in changed_fields:
            assert data[key] == value
    for old, new in zip(raw["work_units"], data["work_units"], strict=True):
        for name in OTHER_COORDS:
            assert next(c for c in old["counters"] if c["name"] == name) == next(
                c for c in new["counters"] if c["name"] == name)
    assert json.loads(json.dumps([asdict(u) for u in result.units])) == data["work_units"]
    section = data["controller_execution_unit"]
    assert section["unit"] == UNIT and section["value"] == expected["scored_bars"]
    assert section["daily_nav_samples"] is section["sharpe_input_samples"] is None
    row = section["records"][0]
    assert row["status"] == "QUALIFIED_EXECUTION_DELTA" and row["reasons"] == []
    assert row["outcome"] == financial.records[0].outcome
    assert row["native_deltas"] == expected
    assert row["origin"]["source_refs"] == list(REFS)
    return data, row


@pytest.mark.parametrize("route", ["static", "feedback"])
@pytest.mark.parametrize("generation", [9, 13])
def test_fresh_constructor_zero_is_source_fact_not_generation_zero(route, generation):
    lineage, financial = packet(route=route)
    lineage, financial = replace_native(lineage, financial, native(bars=True, generation=generation))
    result = ledger(lineage, financial)
    data, row = assert_delta(result, lineage, financial,
        dict(fills=3, commands=7, scored_bars=3), route=route)
    assert row["origin"]["kind"] == FRESH and row["origin"]["account_generation"] == generation
    assert row["origin"]["opening_native"] is row["origin"]["opening_controller"] is None
    assert row["controller_counter_deltas"]["completed_range_phases"] == 3
    assert data["native_controller_work"]["records"][0]["newly_executed_work"] is None


@pytest.mark.parametrize("count", [0, 3])
def test_phase_count_is_not_last_id_requested_ranges_or_daily_nav_samples(count):
    lineage, financial = packet()
    work = controller_work(count=count,
        last_open_bar_id=None if count == 0 else (1 << 63) + 91,
        last_range_bar_id=None if count == 0 else 40001,
        last_completed_bar_id=None if count == 0 else 70009)
    observed = capture(financial, (observation(financial.records[0], work),))
    result = ledger(lineage, financial, controller=observed, metrics=metric())
    data, _ = assert_delta(result, lineage, financial, dict(fills=3, commands=7, scored_bars=count))
    assert data["external_metric_return_sample_support"]["value"] == 3
    assert data["native_controller_work"]["records"][0]["raw_work"] == asdict(work)


@pytest.mark.parametrize("route", ["static", "feedback"])
def test_observed_prefix_subtracts_three_native_coordinates_only(route):
    lineage, financial = packet(route=route)
    opening = native(bars=True, generation=4, fills=1, commands=2)
    assert type(opening) is NativeSnapshot
    supplied = origin(financial, kind=OBSERVED, opening_native=opening,
        opening_controller=controller_work(generation=4, count=1))
    result = ledger(lineage, financial, origins=(supplied,))
    data, row = assert_delta(result, lineage, financial,
        dict(fills=2, commands=5, scored_bars=2), route=route)
    assert row["origin"]["kind"] == OBSERVED
    assert row["origin"]["opening_native"]["account_generation"] == 4
    assert row["controller_counter_deltas"] == dict(zip(CONTROLLER_COUNTS, (2, 2, 2, 2, 2, 0, 0)))
    assert data["financial_records"][0]["native_work"]["original_nonzero_fills"] == 3
    assert data["native_controller_work"]["records"][0]["raw_work"]["completed_range_phases"] == 3
    unchanged = origin(financial, kind=OBSERVED, opening_native=financial.records[0].native_work,
        opening_controller=controller_work())
    assert_delta(ledger(lineage, financial, origins=(unchanged,)), lineage, financial,
        dict(fills=0, commands=0, scored_bars=0), route=route)


def test_observed_event_only_contract_has_fill_command_deltas_and_null_scoring():
    lineage, financial = packet(bars=False)
    supplied = origin(financial, kind=OBSERVED,
        opening_native=native(generation=4, fills=1, commands=2))
    _, row = assert_delta(ledger(lineage, financial, origins=(supplied,)), lineage, financial,
        dict(fills=2, commands=5, scored_bars=None))
    assert row["controller_counter_deltas"] is None
    no_orders = native(order=False)
    lineage, financial = replace_native(lineage, financial, no_orders)
    assert_delta(ledger(lineage, financial), lineage, financial,
        dict(fills=3, commands=None, scored_bars=None))


@pytest.mark.parametrize("bars", [False, True])
def test_missing_origin_never_promotes_native_lifetime_prefix(bars):
    lineage, financial = packet(bars=bars)
    result = ledger(lineage, financial, origins=())
    assert_native_unavailable(result, event_only=not bars)
    row = result.metadata()["controller_execution_unit"]["records"][0]
    assert row["status"] == "UNAVAILABLE" and row["origin"] is row["native_deltas"] is None
    assert "EXECUTION_ORIGIN_NOT_QUALIFIED" in row["reasons"]
    assert result.metadata()["native_controller_work"] == result.base.metadata()["native_controller_work"]


@pytest.mark.parametrize("field", [
    "run_id", "producer_revision", "invocation", "request_contract", "binding",
    "account_owner", "account_generation",
])
def test_origin_identity_must_match_complete_original_bridge(field):
    lineage, financial = packet()
    changed = dict(run_id="foreign", producer_revision="f" * 64, invocation=2,
        request_contract="f" * 64, binding=replace(BINDING, native_source_sha256="f" * 64),
        account_owner=2, account_generation=10)[field]
    with pytest.raises(ValueError):
        ledger(lineage, financial, origins=(replace(origin(financial), **{field: changed}),))
    if field in {"run_id", "producer_revision", "request_contract", "binding"}:
        missing_lineage, missing_financial = replace_native(lineage, financial, None)
        foreign = replace(origin(financial), **{field: changed})
        with pytest.raises(ValueError, match="identity differs"):
            ledger(missing_lineage, missing_financial, origins=(foreign,))
    if field == "binding":
        for binding_field, value in (("extension_path", "/cold/foreign-native.so"),
                                     ("extension_sha256", "f" * 64), ("qualification_sha256", "f" * 64)):
            with pytest.raises(ValueError):
                ledger(lineage, financial, origins=(origin(financial,
                    binding=replace(BINDING, **{binding_field: value})),))


@pytest.mark.parametrize("population", ["duplicate", "extra"])
def test_duplicate_and_extra_origins_reject_instead_of_deduplicating(population):
    lineage, financial = packet()
    supplied = origin(financial)
    other = supplied if population == "duplicate" else replace(supplied, invocation=2)
    with pytest.raises(ValueError):
        ledger(lineage, financial, origins=(supplied, other))


@pytest.mark.parametrize("refs", [(), list(REFS), (REFS[0], REFS[0]), ("f" * 63,), ("A" * 64,)])
def test_origin_source_references_are_exact_distinct_nonempty_sha_tuple(refs):
    _, financial = packet()
    with pytest.raises((TypeError, ValueError)):
        origin(financial, source_refs=refs)


@pytest.mark.parametrize("shape", [
    "fresh_native", "fresh_controller", "observed_missing_native", "untyped_native", "unknown_kind",
])
def test_origin_constructor_rejects_invalid_shapes(shape):
    _, financial = packet()
    changes = dict(fresh_native=dict(opening_native=native(bars=True)),
        fresh_controller=dict(opening_controller=controller_work()),
        observed_missing_native=dict(kind=OBSERVED),
        untyped_native=dict(kind=OBSERVED, opening_native=object()),
        unknown_kind=dict(kind="generation_zero_means_fresh"))[shape]
    with pytest.raises((TypeError, ValueError)):
        origin(financial, **changes)
    for field, value in (("invocation", True), ("account_owner", 0), ("account_generation", True),
                         ("binding", asdict(BINDING))):
        with pytest.raises((TypeError, ValueError)):
            origin(financial, **{field: value})


def test_observed_prefix_owner_cursor_contract_and_policy_mismatches_reject():
    lineage, financial = packet()
    before = native(bars=True, generation=4, fills=1, commands=2)
    controller = controller_work(generation=4, count=1)
    pairs = [
        (native(2, bars=True, generation=4, fills=1, commands=2), replace(controller, account_owner=2)),
        (replace(before, account_generation=10), replace(controller, account_generation=10)),
        (native(bars=True, generation=4, fills=1, order=False), controller),
        (native(generation=4, fills=1, commands=2), controller),
        (before, replace(controller, account_owner=2)),
        (before, replace(controller, account_generation=5)),
        *((before, replace(controller, **{field: value})) for field, value in (
            ("policy_id", 8), ("policy_account", 3), ("symbol", 4), ("instrument", 5))),
    ]
    for opening_native, opening_controller in pairs:
        with pytest.raises(ValueError):
            ledger(lineage, financial, origins=(origin(financial, kind=OBSERVED,
                opening_native=opening_native, opening_controller=opening_controller),))
    # Equal commit cursors are valid too; they are not account epochs.
    assert_delta(ledger(lineage, financial, origins=(origin(financial, kind=OBSERVED,
        opening_native=replace(before, account_generation=9),
        opening_controller=replace(controller, account_generation=9)),)), lineage, financial,
        dict(fills=2, commands=5, scored_bars=2))


def counted_native(*, generation, fills, **changes):
    counts = {name: 1 for name in COMMAND_ORIGINS}
    counts.update(typed_callback_submissions=1)
    counts.update(changes)
    return replace(native(bars=True, generation=generation, fills=fills,
        commands=sum(counts[name] for name in COMMAND_ORIGINS)), **counts)


def test_every_known_native_count_is_monotone_even_when_command_total_grows():
    lineage, financial = packet()
    # COR001: the total grows while a sticky disjoint command origin regresses.
    before = native(bars=True, generation=4, fills=1, commands=10)
    after = replace(native(bars=True, commands=11), static_external_submissions=0,
        callback_submissions=11)
    exact_lineage, exact_financial = replace_native(lineage, financial, after)
    assert before.submitted_commands == 10 and after.submitted_commands == 11
    with pytest.raises(ValueError, match="decreased"):
        ledger(exact_lineage, exact_financial, origins=(origin(exact_financial, kind=OBSERVED,
            opening_native=before, opening_controller=controller_work(generation=4, count=1)),))
    closing = counted_native(generation=9, fills=5,
        **{name: 5 for name in COMMAND_ORIGINS}, typed_callback_submissions=2)
    lineage, financial = replace_native(lineage, financial, closing)
    for field in ("original_nonzero_fills", "submitted_commands", *COMMAND_ORIGINS,
                  "typed_callback_submissions"):
        fills, changes = 1, {}
        if field == "original_nonzero_fills":
            fills = 6
        elif field == "submitted_commands":
            changes["static_external_submissions"] = 40
        elif field == "typed_callback_submissions":
            changes.update(callback_submissions=3, typed_callback_submissions=3)
        else:
            changes[field] = 6
        before = counted_native(generation=4, fills=fills, **changes)
        assert getattr(before, field) > getattr(closing, field)
        with pytest.raises(ValueError, match="decreased"):
            ledger(lineage, financial, origins=(origin(financial, kind=OBSERVED,
                opening_native=before, opening_controller=controller_work(generation=4, count=1)),))


def test_every_known_controller_counter_is_monotone_not_only_completed_ranges():
    lineage, financial = packet()
    closing = controller_work(count=10, started_range_phases=5, completed_range_phases=3,
        open_dispatch_attempts=20, range_dispatch_attempts=20,
        duplicate_open_dispatches=3, duplicate_range_dispatches=3)
    observed = capture(financial, (observation(financial.records[0], closing),))
    for field in CONTROLLER_COUNTS:
        changes = {field: getattr(closing, field) + 1}
        if field == "opened_bar_phases":
            changes["open_dispatch_attempts"] = 20
        elif field == "started_range_phases":
            changes["opened_bar_phases"] = 6
        elif field == "completed_range_phases":
            changes.update(opened_bar_phases=4, started_range_phases=4)
        values = dict(open_dispatch_attempts=10, range_dispatch_attempts=10,
            duplicate_open_dispatches=1, duplicate_range_dispatches=1)
        before = controller_work(generation=4, count=1, **{**values, **changes})
        with pytest.raises(ValueError, match="decreased"):
            ledger(lineage, financial, controller=observed, origins=(origin(financial, kind=OBSERVED,
                opening_native=native(bars=True, generation=4, fills=1, commands=2),
                opening_controller=before),))


@pytest.mark.parametrize("missing", ["native_count", "controller_count", "uncertain", "controller_missing", "unconfigured_unknown"])
def test_unknown_or_uncertain_observed_opening_never_qualifies_a_delta(missing):
    lineage, financial = packet()
    before = native(bars=True, generation=4, fills=None if missing == "native_count" else 1, commands=2)
    opening = controller_work(generation=4, count=1)
    if missing == "controller_count":
        opening = replace(opening, completed_range_phases=None, capture_complete=False)
    elif missing == "uncertain":
        opening = replace(opening, uncertain_event=12, capture_complete=False)
    elif missing == "controller_missing":
        opening = None
    elif missing == "unconfigured_unknown":
        opening = replace(opening, configured=False, controller_state_present=False,
            policy_id=None, policy_account=None, symbol=None, instrument=None,
            **{key: None if key == "completed_range_phases" else 0 for key in CONTROLLER_COUNTS},
            last_open_bar_id=None, last_range_bar_id=None, last_completed_bar_id=None,
            capture_complete=False)
    supplied = origin(financial, kind=OBSERVED, opening_native=before, opening_controller=opening)
    assert_native_unavailable(ledger(lineage, financial, origins=(supplied,)))


@pytest.mark.parametrize("missing", ["native_missing", "native_count", "controller"])
def test_missing_or_incomplete_closing_custody_retains_raw_evidence(missing):
    lineage, financial = packet()
    supplied = origin(financial)
    observed = capture(financial)
    if missing == "native_missing":
        lineage, financial = replace_native(lineage, financial, None)
    elif missing == "native_count":
        lineage, financial = replace_native(lineage, financial, native(bars=True, fills=None))
    else:
        row = financial.records[0]
        observations = (observation(row, None), observation(row, None, observed=False),
            observation(row, error="builtins.LookupError"),
            observation(row, controller_work(uncertain_event=12, capture_complete=False)),
            observation(row, controller_work(completed_range_phases=None, capture_complete=False)),
            observation(row, controller_work(controller_state_present=False, capture_complete=False)))
        for item in observations:
            observed = capture(financial, (item,))
            assert_native_unavailable(ledger(lineage, financial, origins=(supplied,), controller=observed))
        return
    result = ledger(lineage, financial, origins=(supplied,), controller=observed)
    assert_native_unavailable(result)
    assert "work_capture_incomplete:cold/account/1" in result.reasons
    assert set(result.base.reasons).issubset(result.reasons)


@pytest.mark.parametrize("gap", [
    "source_open", "controller_open", "physical_missing", "task_unstarted", "partial",
    "capture_error", "missing_generation", "source_reason",
])
def test_only_exact_legacy_calendar_gaps_can_clear_not_other_custody_failures(gap):
    lineage, financial = packet(outcome="PARTIAL" if gap == "partial" else "COMPLETE")
    supplied, observed = origin(financial), capture(financial)
    retained_reason = "work_capture_incomplete:foreign/generation"
    if gap == "source_open":
        for status, error in (("OPEN", None), ("INVALID", "builtins.ValueError")):
            changed = replace(financial, identity_status=status, identity_error_type=error)
            assert_native_unavailable(ledger(lineage, changed, origins=(supplied,), controller=observed))
        lineage = replace(lineage, capture_closed=False)
    elif gap == "controller_open":
        observed = replace(observed, capture_closed=False)
    elif gap == "physical_missing":
        lineage = replace(lineage, physical_accounts=())
    elif gap == "task_unstarted":
        lineage = replace(lineage, logical_tasks=(replace(lineage.logical_tasks[0], outcome="NOT_STARTED"),))
    elif gap == "capture_error":
        row = replace(financial.records[0], cleanup_error_type="builtins.LookupError")
        assert_native_unavailable(ledger(replace(lineage, physical_accounts=(physical(row),)),
            replace(financial, records=(row,)), origins=(supplied,), controller=observed))
        row = replace(financial.records[0], capture_error_type="builtins.LookupError")
        financial = replace(financial, records=(row,))
        lineage = replace(lineage, physical_accounts=(physical(row),))
    elif gap == "missing_generation":
        lineage = replace(lineage, logical_tasks=(replace(lineage.logical_tasks[0], generation_ids=()),))
    elif gap == "source_reason":
        lineage = replace(lineage, reasons=(retained_reason,))
    result = ledger(lineage, financial, origins=(supplied,), controller=observed)
    assert_native_unavailable(result)
    data = result.metadata()
    assert data["controller_execution_unit"]["records"][0]["outcome"] == financial.records[0].outcome
    assert data["native_controller_work"] == result.base.metadata()["native_controller_work"]
    assert data["native_controller_work"]["records"][0]["raw_work"]["completed_range_phases"] == 3
    if gap == "source_reason":
        assert retained_reason in result.reasons and retained_reason in data["reasons"]


def test_distinct_original_accounts_sum_deltas_but_same_owner_remains_overlap():
    lineage, financial = packet()
    second = bridge(2, 3, work=native(2, bars=True))
    task = replace(lineage.logical_tasks[0], id=2, financial_span_id=3, bridge_invocations=(2,))
    lineage = replace(lineage, logical_tasks=(*lineage.logical_tasks, task),
        source_spans=(*lineage.source_spans, replace(lineage.source_spans[1], id=3)),
        physical_accounts=(*lineage.physical_accounts, physical(second, 2)))
    financial = replace(financial, records=(*financial.records, second))
    origins = (origin(financial), origin(financial, row=second, kind=OBSERVED,
        opening_native=native(2, bars=True, generation=4, fills=1, commands=2),
        opening_controller=controller_work(owner=2, generation=4, count=1)))
    result = ledger(lineage, financial, origins=origins)
    for name, value in dict(fills=5, commands=12, scored_bars=5).items():
        assert_counter(result.metadata(), name, "MEASURED", value)
    assert len(result.metadata()["controller_execution_unit"]["records"]) == 2
    assert result.metadata()["generation_dispatches"] == 1
    for generation in (9, 10):
        overlapping = replace(second, native_work=native(1, bars=True, generation=generation))
        changed = replace(financial, records=(financial.records[0], overlapping))
        with pytest.raises(ValueError, match="overlapping"):
            ledger(lineage, changed)


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_reused_task_consumers_do_not_create_another_origin_or_execution_unit(disposition):
    lineage, financial = packet()
    original = replace(lineage.logical_tasks[0], execution_key="same", execution_attempt_id="original")
    reused = replace(original, id=2, disposition=disposition, outcome="REUSED", source_task_id=1,
        financial_span_id=None, window_outcome=None, bridge_invocations=(), account_entered=False,
        account_outcome=None, execution_attempt_id="reader", reused_from_execution_attempt_id="original")
    lineage = replace(lineage, logical_tasks=(original, reused))
    data, _ = assert_delta(ledger(lineage, financial), lineage, financial,
        dict(fills=3, commands=7, scored_bars=3))
    assert len(data["controller_execution_unit"]["records"]) == 1
    assert data["native_controller_work"]["records"][0]["consumers"] == [dict(
        task_id=2, disposition=disposition, ownership="CONSUMER_NOT_NEW_EXECUTION")]


@pytest.mark.parametrize("version", [1, 2, 3])
def test_none_and_empty_opt_in_defaults_preserve_exact_v1_v2_v3_metadata(version):
    lineage, financial = packet()
    expected = FinancialWorkLedgerV1(lineage, financial)
    options = {}
    if version >= 2:
        options["metric"] = metric()
        expected = FinancialMetricWorkLedgerV2(expected, options["metric"])
    if version == 3:
        options["controller"] = capture(financial)
        expected = FinancialControllerWorkLedgerV3(expected, options["controller"])
    before = json.dumps(expected.metadata(), sort_keys=True, separators=(",", ":"))
    for defaults in ({}, dict(scoring_unit=None), dict(controller_origins=()),
                     dict(scoring_unit=None, controller_origins=())):
        actual = build_financial_work_ledger(lineage, financial, **options, **defaults)
        assert type(actual) is type(expected)
        assert json.dumps(actual.metadata(), sort_keys=True, separators=(",", ":")) == before
        assert "controller_execution_unit" not in actual.metadata()
    ledger(lineage, financial)
    assert json.dumps(expected.metadata(), sort_keys=True, separators=(",", ":")) == before


def test_origin_and_v4_are_frozen_detached_deepcopy_and_pickle_safe():
    lineage, financial = packet()
    supplied = origin(financial)
    result = ledger(lineage, financial, origins=(supplied,), metrics=metric())
    before, changed = result.metadata(), result.metadata()
    changed["controller_execution_unit"]["records"][0]["origin"]["source_refs"].clear()
    changed["controller_execution_unit"]["records"][0]["native_deltas"]["fills"] = 999
    changed["native_controller_work"]["records"][0]["raw_work"].clear()
    changed["work_units"].clear()
    assert result.metadata() == before
    assert deepcopy(result).metadata() == pickle.loads(pickle.dumps(result)).metadata() == before
    assert deepcopy(supplied) == pickle.loads(pickle.dumps(supplied)) == supplied
    for value, field, replacement in ((supplied, "kind", OBSERVED), (result, "origins", ()),
                                      (result, "base", None)):
        with pytest.raises(FrozenInstanceError):
            setattr(value, field, replacement)
    with pytest.raises((ValueError, TypeError), match=r"field _json .*init=False"):
        replace(result, _json="{}")


def test_capture_reader_forwards_explicit_unit_and_origins_without_native_getters(monkeypatch):
    lineage, financial = packet()
    observed, supplied, reads = capture(financial), origin(financial), []
    with capture_actual_work(run_id="cold", producer_revision=REVISION, lineage=True) as reader:
        pass
    def snapshot():
        reads.append("financial")
        return financial
    def controller_snapshot():
        reads.append("controller")
        return observed
    reader._financial_work = SimpleNamespace(snapshot=snapshot,
        _controller=SimpleNamespace(snapshot=controller_snapshot))
    monkeypatch.setattr(reader, "lineage_snapshot", lambda: lineage)
    expected = ledger(lineage, financial, origins=(supplied,), controller=observed)
    actual = reader.financial_work_ledger_snapshot(scoring_unit=UNIT, controller_origins=(supplied,))
    assert actual.metadata() == expected.metadata()
    assert reads == ["controller", "financial"]
    default = reader.financial_work_ledger_snapshot(scoring_unit=None, controller_origins=())
    assert type(default) is FinancialControllerWorkLedgerV3
    assert default.metadata() == expected.base.metadata()
    reader._financial_work._controller = None
    with pytest.raises(ValueError):
        reader.financial_work_ledger_snapshot(scoring_unit=UNIT, controller_origins=(supplied,))


def test_invalid_unit_origins_and_missing_controller_reject_before_promotion():
    lineage, financial = packet()
    supplied, observed = origin(financial), capture(financial)
    for value in ("actually_executed_scoring_bars_v1", "native_bar_controller_completed_ohlc_range_phases_v2", True):
        with pytest.raises(ValueError):
            build_financial_work_ledger(lineage, financial, controller=observed, scoring_unit=value)
    for options in (dict(controller=observed, controller_origins=(supplied,)),
                    dict(scoring_unit=UNIT, controller_origins=(supplied,)),
                    dict(controller=observed, scoring_unit=UNIT, controller_origins=[supplied]),
                    dict(controller=observed, scoring_unit=UNIT, controller_origins=(object(),))):
        with pytest.raises((TypeError, ValueError)):
            build_financial_work_ledger(lineage, financial, **options)
    with capture_actual_work(run_id="empty", producer_revision=REVISION, lineage=True) as reader:
        pass
    for options in (dict(scoring_unit="wrong"), dict(controller_origins=(supplied,)),
                    dict(scoring_unit=UNIT), dict(controller_origins=[])):
        with pytest.raises((TypeError, ValueError)):
            reader.financial_work_ledger_snapshot(**options)


def test_external_metric_gaps_and_sample_population_flags_are_not_promoted():
    lineage, financial = packet()
    result = ledger(lineage, financial, metrics=metric(closed=False, error="builtins.LookupError"))
    data, before = result.metadata(), result.base.metadata()
    keys = [key for key in before if key.startswith("external_metric_") or key.startswith("metric_")]
    assert keys and {key: data[key] for key in keys} == {key: before[key] for key in keys}
    assert not data["external_metric_instrumented_capture_complete"]
    assert data["external_metric_return_sample_support"]["value"] is None
    assert not data["external_metric_required_population_qualified"]
    assert not data["metric_whole_study_qualified"]
    assert not data["full_study_qualified"] and not data["required_population_qualified"]


def test_fresh_origin_requires_exactly_one_original_batch_or_constructor_crossing():
    for route, crossing in (("static", "batch"), ("feedback", "construct")):
        lineage, financial = packet(route=route)
        row = financial.records[0]
        row = replace(row, calls=tuple((name, 2 if name == crossing else count) for name, count in row.calls))
        financial = replace(financial, records=(row,))
        lineage = replace(lineage, physical_accounts=(physical(row),))
        with pytest.raises(ValueError, match="one original factory"):
            ledger(lineage, financial)


def test_cold_mapper_never_verifies_binary_or_imports_native_sdk(monkeypatch):
    lineage, financial = packet()
    original_import = builtins.__import__
    def forbidden_verify(self):
        pytest.fail("cold financial execution-unit mapper verified a native binary")
    def guarded_import(name, *args, **kwargs):
        if name.split(".")[0] == "_quantbt_native":
            pytest.fail("cold financial execution-unit mapper imported the native SDK")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(NativeWorkBinding, "verify_file", forbidden_verify)
    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert_delta(ledger(lineage, financial), lineage, financial, dict(fills=3, commands=7, scored_bars=3))
