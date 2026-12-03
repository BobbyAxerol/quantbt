"""Cold stop-expiry records and source wiring only; never import QuantBT native."""

import copy
from dataclasses import FrozenInstanceError, asdict, replace
import importlib
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[1]
I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1


@pytest.fixture(scope="module")
def records():
    # Avoid core/__init__.py and its eager native-facing engine imports.
    prefix = "_packet_a_protective_expiry_contract"
    source = ROOT / "src" / "quantbt"
    packages = {prefix: source, f"{prefix}.core": source / "core",
                f"{prefix}.contracts": source / "contracts"}
    for name, path in packages.items():
        package = ModuleType(name)
        package.__path__ = [str(path)]
        sys.modules[name] = package
    try:
        algorithms = importlib.import_module(f"{prefix}.core.order_algorithms")
        execution = importlib.import_module(f"{prefix}.core.order_execution")
        yield SimpleNamespace(algorithms=algorithms, execution=execution)
    finally:
        for name in tuple(sys.modules):
            if name == prefix or name.startswith(f"{prefix}."):
                del sys.modules[name]


def bracket(records, **changes):
    values = dict(activation="incremental", oco="fill", source="last", stop_ticks=95,
                  stop_limit_ticks=94, take_profits=())
    values.update(changes)
    return records.algorithms.AlgorithmBracket(**values)


def task(records, **changes):
    template = records.execution.OrderExecutionCommand(
        command_id=1, action="place", order_id=100, task_id=9, revision_id=1,
        account=0, symbol=0, side=1, style="limit", price_ticks=100,
        tif="gtc", demand_unit="lots", demand_count=10,
        reduce_only=False, post_only=False,
    )
    values = dict(policy_id=7, profile_revision=1, locus="native", starts_at=0,
                  submit_at=1, deadline_at=100, maximum_actions=8,
                  command_id_base=1_000, template=template, policy=bracket(records))
    values.update(changes)
    return records.algorithms.ExecutionAlgorithmTask(**values)


class IntSubclass(int):
    pass


class IndexLike:
    def __index__(self):
        return 5


def test_default_is_additive_frozen_and_does_not_change_parent_deadline(records):
    value = bracket(records)
    assert value.stop_expires_at is None
    assert not hasattr(value, "__dict__")
    assert task(records).deadline_at == 100
    with pytest.raises(FrozenInstanceError):
        value.stop_expires_at = 5


@pytest.mark.parametrize("value", [True, False, 5.0, "5", IntSubclass(5), IndexLike()])
def test_expiry_requires_an_actual_python_int(records, value):
    with pytest.raises(TypeError, match="stop_expires_at"):
        bracket(records, stop_expires_at=value)


@pytest.mark.parametrize("value", [I64_MIN - 1, I64_MAX + 1])
def test_expiry_rejects_int64_overflow(records, value):
    with pytest.raises(ValueError, match="stop_expires_at"):
        bracket(records, stop_expires_at=value)


@pytest.mark.parametrize("value", [I64_MIN, -1, 0, 1, I64_MAX])
def test_policy_preserves_signed_absolute_ns_before_task_clock_validation(records, value):
    assert bracket(records, stop_expires_at=value).stop_expires_at == value


@pytest.mark.parametrize("expiry", [I64_MIN, -1, 0, 1, 101, I64_MAX])
def test_task_rejects_expiry_at_or_before_creation_and_after_deadline(records, expiry):
    with pytest.raises(ValueError, match="submit_at < expiry <= deadline_at"):
        task(records, policy=bracket(records, stop_expires_at=expiry))


@pytest.mark.parametrize("expiry", [2, 5, 100])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_task_accepts_expiry_through_inclusive_deadline(records, expiry, locus):
    value = task(records, locus=locus, policy=bracket(records, stop_expires_at=expiry))
    assert (value.submit_at, value.policy.stop_expires_at, value.deadline_at) == (1, expiry, 100)


def test_negative_absolute_epoch_is_valid_when_ordered(records):
    value = task(records, starts_at=-20, submit_at=-19, deadline_at=-1,
                 policy=bracket(records, stop_expires_at=-10))
    assert value.policy.stop_expires_at == -10


def test_expiry_compares_exact_integers_near_both_int64_edges(records):
    for start in (I64_MIN, I64_MAX - 4):
        value = task(records, starts_at=start, submit_at=start + 1, deadline_at=start + 4,
                     policy=bracket(records, stop_expires_at=start + 3))
        assert value.policy.stop_expires_at == start + 3


def test_explicit_expiry_is_also_bounded_by_template_gtd(records):
    template = replace(task(records).template, tif="gtd", expires_at=5)
    value = task(records, template=template, policy=bracket(records, stop_expires_at=5))
    assert value.policy.stop_expires_at == 5
    with pytest.raises(ValueError, match="template.expires_at"):
        task(records, template=template, policy=bracket(records, stop_expires_at=6))
    assert task(records, template=template).policy.stop_expires_at is None


@pytest.mark.parametrize("tif", ["gtc", "ioc", "fok"])
def test_non_gtd_entry_templates_do_not_add_an_expiry_constraint(records, tif):
    template = replace(task(records).template, tif=tif)
    assert task(records, template=template,
                policy=bracket(records, stop_expires_at=5)).policy.stop_expires_at == 5


@pytest.mark.parametrize("transform", [copy.copy, copy.deepcopy, lambda row: pickle.loads(pickle.dumps(row))])
def test_copy_and_pickle_keep_explicit_absolute_expiry(records, transform):
    original = task(records, policy=bracket(records, stop_expires_at=5))
    restored = transform(original)
    assert restored == original
    assert asdict(restored)["policy"]["stop_expires_at"] == 5
    assert restored.deadline_at == 100


def test_only_explicit_expiry_requires_the_new_capability(records):
    business = importlib.import_module("_packet_a_protective_expiry_contract.core.order_business")
    profile = records.execution.OrderExecutionProfile(
        revision=1, maximum_orders=8, maximum_reports_per_order=8,
        maximum_commands_per_callback=8, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0,
    )
    instrument = records.execution.OrderExecutionInstrument(
        symbol=0, definition_revision=1, kind="position", instrument=0,
        price_quantum="1", quantity_quantum="1", minimum_lots=1,
        maximum_lots=100, minimum_quote_notional_count=0,
    )
    for expiry, expected in [(None, ()), (5, ("order_protective_expiry_v1",))]:
        algorithms = records.algorithms.ExecutionAlgorithmBundle(
            tasks=(task(records, policy=bracket(records, stop_expires_at=expiry)),),
        )
        bundle = records.execution.OrderExecutionBundle(
            profile=profile, instruments=(instrument,), algorithm_bundle=algorithms,
        )
        assert business.required_order_capabilities(bundle) == expected


def test_source_ffi_uses_exact_optional_signed_reader_and_keeps_legacy_absence():
    source = (ROOT / "rust/native_event/src/order_request/algorithms.rs").read_text()
    assert 'optional_attr(row, "stop_expires_at")?' in source
    assert 'integer(&value, "stop_expires_at")' in source
    assert '.filter(|value| !value.is_none())' in source


def test_source_effect_guard_rejects_equal_or_past_gtd_before_working_admission():
    source = (ROOT / "rust/crates/quantbt-engine/src/account/carry/orders/admission.rs").read_text()
    guard = source.index("if expires_at <= event.economic_at")
    rejection = source.index('return Ok(Some("EXPIRED_ON_ARRIVAL"))', guard)
    assert guard < rejection
