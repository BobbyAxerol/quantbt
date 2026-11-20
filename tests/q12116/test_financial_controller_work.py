"""Source/cold controller-work tests, without package or native imports."""

import builtins
from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
import gc
import importlib.util
import json
from pathlib import Path
import pickle
import sys
from types import SimpleNamespace
import weakref

import pytest


SOURCE = (Path(__file__).resolve().parents[2]
          / "src/quantbt/optimization/financial_controller_work.py")
SPEC = importlib.util.spec_from_file_location("_q12116_financial_controller_work_cold", SOURCE)
module = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = module
SPEC.loader.exec_module(module)
NativeControllerWorkSnapshotV1 = module.NativeControllerWorkSnapshotV1
read_native_controller_work = module.read_native_controller_work
U64_MAX = (1 << 64) - 1
U32_MAX = (1 << 32) - 1
UNIT = "native_bar_controller_completed_ohlc_range_phases_v1"
IDENTITIES = ("policy_id", "policy_account", "symbol", "instrument")
COUNTERS = (
    "open_dispatch_attempts", "range_dispatch_attempts", "opened_bar_phases",
    "started_range_phases", "completed_range_phases", "duplicate_open_dispatches",
    "duplicate_range_dispatches",
)
PHASE_IDS = (
    ("opened_bar_phases", "last_open_bar_id"),
    ("started_range_phases", "last_range_bar_id"),
    ("completed_range_phases", "last_completed_bar_id"),
)
SCALAR_FIELDS = (
    "schema_version", "unit", "account_owner", "account_generation",
    "request_declares_controller", "configured", "controller_state_present",
    *IDENTITIES, *COUNTERS, *(name for _, name in PHASE_IDS),
    "failed_event", "uncertain_event", "capture_complete",
)


class IntSubclass(int):
    pass


class StrSubclass(str):
    pass


class ScalarDouble:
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
        schema_version=1, unit=UNIT, account_owner=11, account_generation=0,
        request_declares_controller=True, configured=True, controller_state_present=True,
        policy_id=1, policy_account=0, symbol=0, instrument=0,
        open_dispatch_attempts=5, range_dispatch_attempts=4,
        opened_bar_phases=3, started_range_phases=2, completed_range_phases=1,
        duplicate_open_dispatches=1, duplicate_range_dispatches=1,
        last_open_bar_id=900, last_range_bar_id=0, last_completed_bar_id=700,
        failed_event=None, uncertain_event=None, capture_complete=True,
    )
    payload.update(changes)
    return payload


def zero(**changes):
    payload = values(**dict.fromkeys(COUNTERS, 0),
                     **dict.fromkeys((name for _, name in PHASE_IDS), None))
    payload.update(changes)
    return payload


def unconfigured(**changes):
    payload = zero(configured=False, controller_state_present=False,
                   **dict.fromkeys(IDENTITIES, None))
    payload.update(changes)
    return payload


@pytest.fixture(params=("parser", "constructor"))
def admit(request):
    if request.param == "parser":
        return lambda payload: read_native_controller_work(SimpleNamespace(**payload))
    return lambda payload: NativeControllerWorkSnapshotV1(**payload)


def test_exact_fields_single_read_and_no_unknown_getter_access():
    assert tuple(field.name for field in fields(NativeControllerWorkSnapshotV1)) == SCALAR_FIELDS
    source = ScalarDouble(values())
    source.values["account_engine"] = object()
    result = read_native_controller_work(source)
    assert type(result) is NativeControllerWorkSnapshotV1
    assert source.reads == list(SCALAR_FIELDS)
    assert result.metadata() == values()
    assert "scored_bars" not in result.metadata()


@pytest.mark.parametrize("payload", [
    zero(), values(),
    # An installed deferred IOC range is not yet a completed range.
    zero(open_dispatch_attempts=1, range_dispatch_attempts=1,
         opened_bar_phases=1, started_range_phases=1,
         last_open_bar_id=0, last_range_bar_id=0),
    # Direct and deferred completions have the same scalar contract.
    zero(open_dispatch_attempts=1, range_dispatch_attempts=1,
         opened_bar_phases=1, started_range_phases=1, completed_range_phases=1,
         last_open_bar_id=0, last_range_bar_id=0, last_completed_bar_id=0),
    values(failed_event=8),
    values(uncertain_event=9, capture_complete=False),
    values(failed_event=8, uncertain_event=9, capture_complete=False),
    values(controller_state_present=False, failed_event=8, capture_complete=False),
    unconfigured(), unconfigured(request_declares_controller=False),
    unconfigured(open_dispatch_attempts=2, range_dispatch_attempts=3, failed_event=1),
    values(failed_event=0), values(uncertain_event=0,capture_complete=False),
])
def test_valid_observed_prefixes_preserve_every_scalar(admit, payload):
    assert admit(payload).metadata() == payload


@pytest.mark.parametrize("field", COUNTERS)
def test_each_overflow_is_nullable_and_never_reconstructed(admit, field):
    payload = values(**{field: None}, capture_complete=False)
    assert admit(payload).metadata() == payload


@pytest.mark.parametrize("count_name,id_name", PHASE_IDS)
@pytest.mark.parametrize("bar_id", [None, 0, U64_MAX])
def test_overflowed_phase_preserves_optional_last_id(admit, count_name, id_name, bar_id):
    payload = values(**{count_name: None, id_name: bar_id}, capture_complete=False)
    assert admit(payload).metadata() == payload


def test_all_unknown_counts_preserve_ids_without_inventing_counts(admit):
    payload = values(**dict.fromkeys(COUNTERS, None), capture_complete=False)
    assert admit(payload).metadata() == payload


def test_exact_unsigned_boundaries_and_nonmonotonic_ids(admit):
    payload = values(account_owner=U64_MAX, account_generation=U64_MAX,
                     policy_id=U64_MAX, policy_account=U32_MAX, symbol=U32_MAX,
                     instrument=U32_MAX, failed_event=U64_MAX,
                     **dict.fromkeys(COUNTERS[:5], U64_MAX),
                     duplicate_open_dispatches=0, duplicate_range_dispatches=0,
                     last_open_bar_id=0, last_range_bar_id=U64_MAX, last_completed_bar_id=1)
    assert admit(payload).metadata() == payload


@pytest.mark.parametrize("field", (
    "account_owner", "account_generation", "policy_id", *COUNTERS,
    *(name for _, name in PHASE_IDS), "failed_event", "uncertain_event",
))
@pytest.mark.parametrize("bad", [True, False, -1, U64_MAX + 1, 1.0, "1", [], {},
                                 object(), IntSubclass(1)])
def test_exact_u64_no_coercion(admit, field, bad):
    with pytest.raises(ValueError, match=field):
        admit(values(**{field: bad}))


@pytest.mark.parametrize("field", IDENTITIES[1:])
@pytest.mark.parametrize("bad", [True, False, -1, U32_MAX + 1, 1.0, "1", [], {}, IntSubclass(1)])
def test_exact_u32_no_coercion(admit, field, bad):
    with pytest.raises(ValueError, match=field):
        admit(values(**{field: bad}))


@pytest.mark.parametrize("field,bad", [
    ("account_owner", 0), ("account_owner", None), ("account_generation", None),
    ("policy_id", 0),
])
def test_positive_and_nonnullable_identity_rules(admit, field, bad):
    with pytest.raises(ValueError, match=field):
        admit(values(**{field: bad}))


@pytest.mark.parametrize("bad", [True, False, None, 0, 2, -1, 1.0, "1", IntSubclass(1)])
def test_schema_is_exact_one(admit, bad):
    with pytest.raises(ValueError, match="schema_version"):
        admit(values(schema_version=bad))


@pytest.mark.parametrize("bad", [None, True, 1, "", UNIT + " ", UNIT.upper(),
                                 UNIT.replace("_v1", "_v2"), StrSubclass(UNIT)])
def test_unit_is_exact_canonical_string(admit, bad):
    with pytest.raises(ValueError, match="unit"):
        admit(values(unit=bad))


@pytest.mark.parametrize("field", ["request_declares_controller", "configured",
                                    "controller_state_present", "capture_complete"])
@pytest.mark.parametrize("bad", [None, 0, 1, 1.0, "True", [], {}])
def test_flags_require_exact_bool(admit, field, bad):
    with pytest.raises(ValueError, match=field):
        admit(values(**{field: bad}))


@pytest.mark.parametrize("field", IDENTITIES)
def test_configured_requires_all_identities(admit, field):
    with pytest.raises(ValueError, match="configured"):
        admit(values(**{field: None}))


def test_configured_requires_request_declared_controller(admit):
    with pytest.raises(ValueError,match="request-declared"):
        admit(values(request_declares_controller=False))


@pytest.mark.parametrize("field", IDENTITIES)
def test_unconfigured_requires_all_identities_absent(admit, field):
    with pytest.raises(ValueError, match="configured"):
        admit(unconfigured(**{field: 1}))


def test_unconfigured_cannot_have_controller_state(admit):
    with pytest.raises(ValueError, match="configured"):
        admit(unconfigured(controller_state_present=True))


@pytest.mark.parametrize("count_name,id_name", PHASE_IDS)
def test_known_positive_phases_require_configuration(admit, count_name, id_name):
    payload = unconfigured(**dict.fromkeys(COUNTERS, None), capture_complete=False)
    payload.update({count_name: 1, id_name: 0})
    with pytest.raises(ValueError, match=count_name):
        admit(payload)


@pytest.mark.parametrize("count_name,id_name", PHASE_IDS)
@pytest.mark.parametrize("count,bar_id", [(0, 0), (0, U64_MAX), (1, None)])
def test_known_phase_count_and_last_id_presence_agree(admit, count_name, id_name, count, bar_id):
    with pytest.raises(ValueError, match=id_name):
        admit(values(**{count_name: count, id_name: bar_id}))


@pytest.mark.parametrize("changes", [
    {"open_dispatch_attempts": 3}, {"range_dispatch_attempts": 2},
    {"duplicate_open_dispatches": 6}, {"duplicate_range_dispatches": 5},
    {"started_range_phases": 4, "range_dispatch_attempts": 5},
    {"completed_range_phases": 3},
    {"open_dispatch_attempts": U64_MAX, "opened_bar_phases": U64_MAX,
     "duplicate_open_dispatches": 1},
    {"range_dispatch_attempts": U64_MAX, "started_range_phases": U64_MAX,
     "opened_bar_phases": U64_MAX, "open_dispatch_attempts": U64_MAX,
     "duplicate_open_dispatches": 0, "duplicate_range_dispatches": 1},
    {"opened_bar_phases": None, "duplicate_open_dispatches": 6, "capture_complete": False},
    {"started_range_phases": None, "duplicate_range_dispatches": 5, "capture_complete": False},
    {"duplicate_open_dispatches": None, "open_dispatch_attempts": 2, "capture_complete": False},
    {"duplicate_range_dispatches": None, "range_dispatch_attempts": 1, "capture_complete": False},
    {"started_range_phases": None, "completed_range_phases": 4, "capture_complete": False},
])
def test_impossible_known_counter_relations_rejected(admit, changes):
    with pytest.raises(ValueError):
        admit(values(**changes))


@pytest.mark.parametrize("payload", [
    values(), zero(), unconfigured(), values(failed_event=1),
    values(uncertain_event=1, capture_complete=False),
    values(controller_state_present=False, capture_complete=False),
    *(values(**{field: None}, capture_complete=False) for field in COUNTERS),
])
def test_completeness_is_exact_in_both_directions(admit, payload):
    with pytest.raises(ValueError, match="capture_complete"):
        admit({**payload, "capture_complete": not payload["capture_complete"]})


@pytest.mark.parametrize("field", SCALAR_FIELDS)
def test_missing_getter_propagates_without_retry(field):
    payload = values()
    del payload[field]
    source = ScalarDouble(payload)
    with pytest.raises(AttributeError, match=field):
        read_native_controller_work(source)
    assert source.reads == list(SCALAR_FIELDS[:SCALAR_FIELDS.index(field) + 1])


@pytest.mark.parametrize("field", SCALAR_FIELDS)
@pytest.mark.parametrize("error_type", [RuntimeError, KeyboardInterrupt, SystemExit])
def test_raising_getter_propagates_same_failure_once(field, error_type):
    failure = error_type("getter failed")

    class BrokenDouble(ScalarDouble):
        def __getattr__(self, name):
            if name == field:
                self.reads.append(name)
                raise failure
            return super().__getattr__(name)

    source = BrokenDouble(values())
    with pytest.raises(error_type) as raised:
        read_native_controller_work(source)
    assert raised.value is failure
    assert source.reads == list(SCALAR_FIELDS[:SCALAR_FIELDS.index(field) + 1])


def test_invalid_payload_still_reads_each_known_getter_only_once():
    source = ScalarDouble(values(schema_version=2))
    with pytest.raises(ValueError, match="schema_version"):
        read_native_controller_work(source)
    assert source.reads == list(SCALAR_FIELDS)


def test_immutable_detached_fresh_metadata_and_pickle():
    source = ScalarDouble(values())
    source_ref = weakref.ref(source)
    result = read_native_controller_work(source)
    source.values.clear()
    del source
    gc.collect()
    assert source_ref() is None
    assert not hasattr(result, "__dict__")
    for field in SCALAR_FIELDS:
        with pytest.raises(FrozenInstanceError):
            setattr(result, field, None)
    first, second = result.metadata(), result.metadata()
    assert first is not second
    assert json.loads(json.dumps(first)) == values()
    first["opened_bar_phases"] = 999
    first.clear()
    assert second == result.metadata() == values()
    assert deepcopy(result) == pickle.loads(pickle.dumps(result)) == result
    assert hash(result) == hash(deepcopy(result))
    with pytest.raises(ValueError, match="capture_complete"):
        replace(result, capture_complete=False)


def test_cold_import_does_not_import_native_account_or_package(monkeypatch):
    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in (
            "quantbt", "quantbt_native", "_quantbt_native", "numpy", "pandas", "numba", "optuna",
        )
        return real_import(name, *args, **kwargs)

    spec = importlib.util.spec_from_file_location("_q12116_financial_controller_guarded", SOURCE)
    guarded = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, guarded)
    monkeypatch.setattr(builtins, "__import__", guarded_import)
    spec.loader.exec_module(guarded)
    result = guarded.read_native_controller_work(SimpleNamespace(**values()))
    assert type(result) is guarded.NativeControllerWorkSnapshotV1
    assert result.metadata() == values()
