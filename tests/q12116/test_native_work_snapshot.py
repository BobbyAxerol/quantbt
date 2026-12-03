"""Cold scalar snapshot contracts; no native, package, or financial imports."""

import builtins
from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
import gc
import importlib.util
import json
from pathlib import Path
import pickle
import re
import sys
from types import SimpleNamespace
import weakref

import pytest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/quantbt/optimization/native_work_snapshot.py"
SPEC = importlib.util.spec_from_file_location("_q12116_native_work_snapshot_cold", SOURCE)
snapshot_module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = snapshot_module
SPEC.loader.exec_module(snapshot_module)
NativeWorkSnapshotV1 = snapshot_module.NativeWorkSnapshotV1
read_native_work = snapshot_module.read_native_work
U64_MAX = (1 << 64) - 1
ORIGIN_FIELDS = (
    "static_external_submissions", "callback_submissions", "algorithm_submissions",
    "package_submissions", "bar_controller_submissions", "atomic_package_submissions",
)
SCALAR_FIELDS = (
    "schema_version", "account_owner", "account_generation", "fill_definition",
    "command_definition", "scored_bar_definition", "original_nonzero_fills",
    "order_contract", "submitted_commands", "command_status",
    "static_external_submissions", "callback_submissions", "typed_callback_submissions",
    "algorithm_submissions", "package_submissions", "bar_controller_submissions",
    "atomic_package_submissions", "bar_controller_contract", "scored_bars",
    "scored_bars_status", "scored_bars_reason", "capture_complete",
)
COUNT_FIELDS = ("original_nonzero_fills", "submitted_commands",
                *ORIGIN_FIELDS, "typed_callback_submissions")
NO_BARS_REASON = "EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1"
CONTROLLER_REASON = "BAR_CONTROLLER_SCORING_CALENDAR_NOT_QUALIFIED"


class IntSubclass(int):
    pass


class StrSubclass(str):
    pass


class ScalarSnapshotDouble:
    def __init__(self, payload):
        self.values = payload.copy()
        self.reads = []

    def __getattr__(self, name):
        self.reads.append(name)
        try:
            return self.values[name]
        except KeyError:
            raise AttributeError(name) from None


def values(**changes):
    payload = dict(
        schema_version=1,
        account_owner=11,
        account_generation=2,
        fill_definition="committed_nonzero_execution_fill_events_v1",
        command_definition="submitted_execution_commands_including_rejected_v1",
        scored_bar_definition="actually_executed_scoring_bars_v1",
        original_nonzero_fills=3,
        order_contract=True,
        submitted_commands=15,
        command_status="MEASURED",
        static_external_submissions=1,
        callback_submissions=5,
        typed_callback_submissions=2,
        algorithm_submissions=2,
        package_submissions=3,
        bar_controller_submissions=0,
        atomic_package_submissions=4,
        bar_controller_contract=False,
        scored_bars=None,
        scored_bars_status="NOT_APPLICABLE",
        scored_bars_reason=NO_BARS_REASON,
        capture_complete=True,
    )
    payload.update(changes)
    return payload


def no_orders(**changes):
    payload = values(order_contract=False, submitted_commands=None,
                     command_status="NOT_APPLICABLE", typed_callback_submissions=0,
                     **dict.fromkeys(ORIGIN_FIELDS, 0))
    payload.update(changes)
    return payload


@pytest.fixture(params=("parser", "constructor"))
def admit(request):
    if request.param == "parser":
        return lambda payload: read_native_work(SimpleNamespace(**payload))
    return lambda payload: NativeWorkSnapshotV1(**payload)


def test_scalar_fields_match_exact_native_getter_roster_and_are_read_once():
    native_source = (ROOT / "rust/native_event/src/financial_work.rs").read_text()
    getters = tuple(re.findall(r"#\[getter\]\s+fn ([a-z_]+)\(", native_source))
    assert getters == ("bar_controller_work", *SCALAR_FIELDS)
    assert re.search(
        r"fn bar_controller_work\(\s*&self,?\s*\)\s*->\s*"
        r"Option<crate::financial_controller_work::FinancialBarControllerWorkCoreV1>\s*\{",
        native_source,
    )
    assert tuple(field.name for field in fields(NativeWorkSnapshotV1)) == SCALAR_FIELDS
    source = ScalarSnapshotDouble(values())
    source.values["unrelated_account"] = object()
    result = read_native_work(source)
    assert type(result) is NativeWorkSnapshotV1
    assert source.reads == list(SCALAR_FIELDS)
    assert result.metadata() == values()


def test_valid_raw_callback_attempts_replace_not_add_to_typed_subtotal(admit):
    result = admit(values())
    assert result.original_nonzero_fills == 3
    assert result.submitted_commands == 15
    assert result.callback_submissions == 5 and result.typed_callback_submissions == 2
    assert result.command_subtotals == tuple((name, values()[name]) for name in ORIGIN_FIELDS)
    assert sum(value for _, value in result.command_subtotals) == 15
    assert "typed_callback_submissions" not in dict(result.command_subtotals)
    assert result.capture_complete is True
    assert result.scored_bars is None and result.scored_bars_status == "NOT_APPLICABLE"


def test_equal_raw_and_typed_callbacks_are_valid(admit):
    result = admit(values(callback_submissions=2, submitted_commands=12))
    assert result.callback_submissions == result.typed_callback_submissions == 2


def test_measured_zero_is_valid_without_inventing_fills_or_bars(admit):
    payload = values(original_nonzero_fills=0, submitted_commands=0,
                     typed_callback_submissions=0, **dict.fromkeys(ORIGIN_FIELDS, 0))
    result = admit(payload)
    assert result.original_nonzero_fills == result.submitted_commands == 0
    assert result.capture_complete is True and result.scored_bars is None


@pytest.mark.parametrize("null_subtotals", [False, True])
def test_nonorder_contract_is_not_applicable_with_native_zero_or_null_subtotals(admit, null_subtotals):
    payload = no_orders()
    if null_subtotals:
        payload.update(dict.fromkeys((*ORIGIN_FIELDS, "typed_callback_submissions"), None))
    result = admit(payload)
    assert result.command_status == "NOT_APPLICABLE"
    assert result.submitted_commands is None and result.capture_complete is True
    assert result.metadata() == payload


def test_nonorder_completeness_still_requires_known_fills(admit):
    result = admit(no_orders(original_nonzero_fills=None, capture_complete=False))
    assert result.original_nonzero_fills is None
    assert result.capture_complete is False


@pytest.mark.parametrize("field", (*ORIGIN_FIELDS, "typed_callback_submissions"))
def test_nonorder_contract_rejects_positive_command_subtotals(admit, field):
    payload = no_orders()
    payload[field] = 1
    if field == "typed_callback_submissions":
        payload["callback_submissions"] = 1
    with pytest.raises(ValueError):
        admit(payload)


@pytest.mark.parametrize("change", [
    {"command_status": "MEASURED"}, {"command_status": "UNAVAILABLE"},
    {"submitted_commands": 0}, {"submitted_commands": 1},
])
def test_nonorder_total_and_status_cannot_claim_measured_zero(admit, change):
    with pytest.raises(ValueError):
        admit(no_orders(**change))


def test_bar_controller_keeps_commands_but_scoring_population_unavailable(admit):
    payload = values(bar_controller_contract=True, bar_controller_submissions=17,
                     submitted_commands=32, scored_bars_status="UNAVAILABLE",
                     scored_bars_reason=CONTROLLER_REASON, capture_complete=False)
    result = admit(payload)
    assert result.command_status == "MEASURED" and result.submitted_commands == 32
    assert result.bar_controller_submissions == 17
    assert result.scored_bars is None and result.capture_complete is False


def test_unknown_fills_preserve_measured_command_prefix(admit):
    result = admit(values(original_nonzero_fills=None, capture_complete=False))
    assert result.original_nonzero_fills is None
    assert result.submitted_commands == 15 and result.command_status == "MEASURED"


@pytest.mark.parametrize("field", ORIGIN_FIELDS)
def test_unknown_origin_preserves_other_subtotals_and_never_becomes_zero(admit, field):
    payload = values(submitted_commands=None, command_status="UNAVAILABLE", capture_complete=False)
    payload[field] = None
    result = admit(payload)
    assert result.submitted_commands is None
    assert dict(result.command_subtotals)[field] is None
    assert result.metadata() == payload


@pytest.mark.parametrize("typed", [None, 0, 2, U64_MAX])
def test_unknown_raw_ingress_preserves_nullable_typed_count(admit, typed):
    result = admit(values(callback_submissions=None, typed_callback_submissions=typed,
                          submitted_commands=None, command_status="UNAVAILABLE",
                          capture_complete=False))
    assert result.callback_submissions is None
    assert result.typed_callback_submissions == typed
    assert result.submitted_commands is None


def test_checked_sum_overflow_is_unavailable_even_when_all_origins_are_known(admit):
    payload = values(typed_callback_submissions=0, **dict.fromkeys(ORIGIN_FIELDS, 0))
    payload.update(static_external_submissions=U64_MAX, atomic_package_submissions=1,
                   submitted_commands=None, command_status="UNAVAILABLE", capture_complete=False)
    result = admit(payload)
    assert result.submitted_commands is None
    assert result.static_external_submissions == U64_MAX
    assert result.atomic_package_submissions == 1
    assert all(value is not None for _, value in result.command_subtotals)


@pytest.mark.parametrize("field", ORIGIN_FIELDS)
def test_exact_u64_sum_boundary_and_owner_generation_fill_boundaries_are_valid(admit, field):
    payload = values(account_owner=U64_MAX, account_generation=U64_MAX,
                     original_nonzero_fills=U64_MAX, submitted_commands=U64_MAX,
                     typed_callback_submissions=0, **dict.fromkeys(ORIGIN_FIELDS, 0))
    payload[field] = U64_MAX
    result = admit(payload)
    assert result.capture_complete is True
    assert result.submitted_commands == U64_MAX
    assert result.metadata() == payload


def test_typed_callback_u64_boundary_is_not_an_additional_command_origin(admit):
    payload = values(typed_callback_submissions=U64_MAX, **dict.fromkeys(ORIGIN_FIELDS, 0))
    payload.update(callback_submissions=U64_MAX, submitted_commands=U64_MAX)
    result = admit(payload)
    assert result.callback_submissions == result.typed_callback_submissions == U64_MAX
    assert result.submitted_commands == U64_MAX and result.capture_complete is True


def test_initial_owner_generation_is_zero_not_a_missing_identity(admit):
    assert admit(values(account_owner=1, account_generation=0)).account_generation == 0


@pytest.mark.parametrize("field", ("account_owner", "account_generation", *COUNT_FIELDS))
@pytest.mark.parametrize("bad", [True, False, -1, U64_MAX + 1, 1.0, "1", [], {},
                                 object(), IntSubclass(1)])
def test_all_integer_getters_require_exact_u64_never_bool_or_coercion(admit, field, bad):
    with pytest.raises(ValueError, match=field):
        admit(values(**{field: bad}))


@pytest.mark.parametrize("field,bad", [
    ("account_owner", None), ("account_owner", 0), ("account_generation", None),
])
def test_owner_is_positive_and_owner_generation_are_nonnullable(admit, field, bad):
    with pytest.raises(ValueError, match=field):
        admit(values(**{field: bad}))


@pytest.mark.parametrize("bad", [True, False, None, 0, 2, -1, 1.0, "1", [], IntSubclass(1)])
def test_schema_is_exact_integer_one(admit, bad):
    with pytest.raises(ValueError, match="schema_version"):
        admit(values(schema_version=bad))


@pytest.mark.parametrize("field", ["fill_definition", "command_definition", "scored_bar_definition"])
def test_all_definition_ids_are_exact_canonical_strings(admit, field):
    expected = values()[field]
    for bad in (None, True, 1, [], "", expected.upper(), expected + " ",
                expected.replace("_v1", "_v2"), StrSubclass(expected)):
        with pytest.raises(ValueError, match=field):
            admit(values(**{field: bad}))
    for other in ("fill_definition", "command_definition", "scored_bar_definition"):
        if other != field:
            with pytest.raises(ValueError, match=field):
                admit(values(**{field: values()[other]}))


@pytest.mark.parametrize("field", ["order_contract", "bar_controller_contract", "capture_complete"])
@pytest.mark.parametrize("bad", [None, 0, 1, 1.0, "True", [], {}])
def test_contract_and_completeness_flags_require_exact_bool(admit, field, bad):
    with pytest.raises(ValueError, match=field):
        admit(values(**{field: bad}))


@pytest.mark.parametrize("bad", [None, True, 1, [], "", "measured", "MEASURED ",
                                 "UNKNOWN", "UNAVAILABLE", "NOT_APPLICABLE", StrSubclass("MEASURED")])
def test_order_status_must_match_known_disjoint_sum(admit, bad):
    with pytest.raises(ValueError, match="command_status"):
        admit(values(command_status=bad))


@pytest.mark.parametrize("total", [None, 0, 14, 16, 17, U64_MAX])
def test_total_must_equal_six_origins_without_adding_typed_callbacks(admit, total):
    with pytest.raises(ValueError, match="submitted_commands"):
        admit(values(submitted_commands=total))


@pytest.mark.parametrize("overflow", [False, True])
@pytest.mark.parametrize("total", [0, U64_MAX])
def test_unavailable_unknown_or_overflow_total_cannot_be_reported_as_zero_or_clamped(admit, overflow, total):
    payload = values(submitted_commands=total, command_status="UNAVAILABLE", capture_complete=False)
    payload["static_external_submissions"] = U64_MAX if overflow else None
    with pytest.raises(ValueError, match="submitted_commands"):
        admit(payload)


def test_unavailable_status_cannot_hide_a_known_nonoverflowing_total(admit):
    with pytest.raises(ValueError, match="command_status"):
        admit(values(submitted_commands=None, command_status="UNAVAILABLE", capture_complete=False))


@pytest.mark.parametrize("raw,typed", [(0, 1), (1, 2), (4, 5), (5, None)])
def test_known_raw_callback_count_must_cover_known_typed_count(admit, raw, typed):
    with pytest.raises(ValueError, match="callback_submissions"):
        admit(values(callback_submissions=raw, typed_callback_submissions=typed,
                     submitted_commands=10 + raw))


@pytest.mark.parametrize("controller", [False, True])
@pytest.mark.parametrize("bad", [False, True, 0, 1, U64_MAX, -1, 1.0, "0", [], {}])
def test_schema_one_scored_bars_are_always_null(admit, controller, bad):
    payload = values(scored_bars=bad, bar_controller_contract=controller,
                     scored_bars_status="UNAVAILABLE" if controller else "NOT_APPLICABLE",
                     scored_bars_reason=CONTROLLER_REASON if controller else NO_BARS_REASON,
                     capture_complete=not controller)
    with pytest.raises(ValueError, match="scored_bars"):
        admit(payload)


@pytest.mark.parametrize("controller", [False, True])
def test_bar_status_and_reason_exactly_follow_applicability(admit, controller):
    status = "UNAVAILABLE" if controller else "NOT_APPLICABLE"
    reason = CONTROLLER_REASON if controller else NO_BARS_REASON
    payload = values(bar_controller_contract=controller, scored_bars_status=status,
                     scored_bars_reason=reason, capture_complete=not controller)
    for bad in (None, True, 1, [], "MEASURED", "UNKNOWN", status.lower(), StrSubclass(status),
                "NOT_APPLICABLE" if controller else "UNAVAILABLE"):
        with pytest.raises(ValueError, match="scored_bars_status"):
            admit({**payload, "scored_bars_status": bad})
    for bad in (None, True, 1, [], "", reason + " ", reason.lower(), StrSubclass(reason),
                NO_BARS_REASON if controller else CONTROLLER_REASON):
        with pytest.raises(ValueError, match="scored_bars_reason"):
            admit({**payload, "scored_bars_reason": bad})


@pytest.mark.parametrize("payload", [
    values(capture_complete=False),
    values(original_nonzero_fills=None),
    values(callback_submissions=None, submitted_commands=None, command_status="UNAVAILABLE"),
    values(static_external_submissions=U64_MAX, submitted_commands=None, command_status="UNAVAILABLE"),
    values(bar_controller_contract=True, scored_bars_status="UNAVAILABLE",
           scored_bars_reason=CONTROLLER_REASON),
    no_orders(capture_complete=False),
    no_orders(original_nonzero_fills=None),
])
def test_capture_complete_must_equal_derived_native_availability_in_both_directions(admit, payload):
    with pytest.raises(ValueError, match="capture_complete"):
        admit(payload)


@pytest.mark.parametrize("field", SCALAR_FIELDS)
def test_missing_getter_is_not_defaulted_or_retried(field):
    payload = values()
    del payload[field]
    source = ScalarSnapshotDouble(payload)
    with pytest.raises(AttributeError, match=field):
        read_native_work(source)
    assert source.reads == list(SCALAR_FIELDS[:SCALAR_FIELDS.index(field) + 1])


@pytest.mark.parametrize("error_type", [RuntimeError, KeyboardInterrupt, SystemExit])
def test_getter_failure_propagates_original_without_retry_or_account_access(error_type):
    failure = error_type("getter failed")

    class BrokenSnapshot(ScalarSnapshotDouble):
        def __getattr__(self, name):
            if name == "algorithm_submissions":
                self.reads.append(name)
                raise failure
            return super().__getattr__(name)

    source = BrokenSnapshot(values())
    with pytest.raises(error_type) as raised:
        read_native_work(source)
    assert raised.value is failure
    assert source.reads == list(SCALAR_FIELDS[:SCALAR_FIELDS.index("algorithm_submissions") + 1])


def test_frozen_slots_and_detachment_survive_native_source_release_and_metadata_mutation():
    source = ScalarSnapshotDouble(values())
    source_ref = weakref.ref(source)
    result = read_native_work(source)
    source.values.clear()
    source.values["original_nonzero_fills"] = 999
    del source
    gc.collect()
    assert source_ref() is None
    assert not hasattr(result, "__dict__")
    for field in SCALAR_FIELDS:
        with pytest.raises(FrozenInstanceError):
            setattr(result, field, None)
    with pytest.raises(TypeError):
        result.command_subtotals[0] = ("static_external_submissions", 999)
    metadata = result.metadata()
    assert json.loads(json.dumps(metadata)) == values()
    metadata["original_nonzero_fills"] = 999
    metadata.clear()
    assert result.metadata() == values()
    assert deepcopy(result) == pickle.loads(pickle.dumps(result)) == result
    assert hash(result) == hash(deepcopy(result))


def test_dataclass_replace_cannot_bypass_constructor_invariants():
    result = NativeWorkSnapshotV1(**values())
    for changes in ({"capture_complete": False}, {"submitted_commands": 17},
                    {"callback_submissions": 1}, {"account_owner": True},
                    {"fill_definition": "unknown"}):
        with pytest.raises(ValueError):
            replace(result, **changes)


def test_exact_file_import_and_parser_never_import_package_native_or_optimizer(monkeypatch):
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in (
            "quantbt", "quantbt_native", "_quantbt_native", "numpy", "pandas", "optuna",
        )
        return real_import(name, *args, **kwargs)

    spec = importlib.util.spec_from_file_location("_q12116_native_work_snapshot_guarded", SOURCE)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    monkeypatch.setattr(builtins, "__import__", guarded_import)
    spec.loader.exec_module(module)
    result = module.read_native_work(SimpleNamespace(**values()))
    assert type(result) is module.NativeWorkSnapshotV1
    assert result.metadata() == values()
