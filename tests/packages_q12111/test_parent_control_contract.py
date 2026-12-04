"""Pure ATM-10 source contracts; MAIN supplies isolated package namespaces.

No SDK entrypoint, native import, scheduler, account or financial replay runs
here. These tests do not qualify native races, effectiveness or acknowledgements.
"""
import builtins
import copy
from dataclasses import FrozenInstanceError, asdict, fields, replace
import pickle

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core import financial_transport as transport
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
    OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.package_events import PackageQuote
from quantbt.core.package_execution import (
    PackageExecutionBundle, PackageExecutionBundleV2, PackagePlan, PackageTrade,
)
from quantbt.core.package_parent_control import (
    CAPABILITY, PackageParentCommandV1, PackageParentControlPlanV1,
)


I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
U32_MAX, U64_MAX = (1 << 32) - 1, (1 << 64) - 1
LEGACY_FIELDS = ("plans", "quotes", "risk_updates", "hedge_updates", "schema_version")


class Integer(int):
    pass


class Tuple(tuple):
    pass


@pytest.fixture(autouse=True)
def no_native_or_jit(monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in {"_quantbt_native", "quantbt_native", "numba", "optuna"}:
            pytest.fail("pure parent-control test attempted native/JIT import: " + name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)


def command(**changes):
    values = dict(event_id=700, command_id=1, package_id=10, account=0,
                  expected_revision=0, new_revision=1, action="cancel",
                  economic_at=20, available_at=20, received_at=20,
                  source_id=70, source_sequence=0)
    values.update(changes)
    return PackageParentCommandV1(**values)


def controls(*commands):
    return PackageParentControlPlanV1(commands=commands or (command(),))


def plan(**changes):
    nodes = tuple(PackageTrade(node_id=index + 1, command=OrderExecutionCommand(
        command_id=10_000 * (index + 1), order_id=10_000 * (index + 1),
        task_id=index + 1, revision_id=1, action="place", account=0,
        symbol=index, side=side, style="limit", price_ticks=10, tif="gtc",
        demand_unit="lots", demand_count=count, reduce_only=False, post_only=False))
        for index, (side, count) in enumerate(((1, 2), (-1, 3))))
    values = dict(package_id=10, profile_revision=4, account=0, starts_at=10,
                  deadline_at=100, policy="sim_account_atomic", nodes=nodes,
                  target_units=10)
    values.update(changes)
    return PackagePlan(**values)


def bundle(**changes):
    values = dict(plans=(plan(),), parent_controls=controls())
    values.update(changes)
    return PackageExecutionBundleV2(**values)


def quote(**changes):
    values = dict(event_id=800, source_id=80, source_sequence=0,
                  economic_at=15, available_at=15, received_at=16, quote_id=1,
                  profile_revision=4, account=0, package_id=10, firm=True,
                  revoked=False, valid_until=90, minimum_units=1, maximum_units=10,
                  net_currency=0, net_price_count=-10, fees_included=False,
                  ratios=(2, -3), prices=(10, 10))
    values.update(changes)
    return PackageQuote(**values)


def request(packages, **order_changes):
    profile = OrderExecutionProfile(revision=1, maximum_orders=64,
        maximum_reports_per_order=64, maximum_commands_per_callback=64,
        submit_latency_ns=0, cancel_latency_ns=4, amend_latency_ns=4,
        feedback_latency_ns=4)
    instruments = tuple(OrderExecutionInstrument(symbol=index, definition_revision=1,
        kind="spot", base=index + 1, quote=0, price_quantum="1", quantity_quantum="1",
        minimum_lots=1, maximum_lots=100, minimum_quote_notional_count=0)
        for index in range(2))
    values = dict(profile=profile, instruments=instruments, package_bundle=packages)
    values.update(order_changes)
    return FinancialReplayRequest(accounts=(0,),
        currencies=tuple(FinancialCurrency("0.01") for _ in range(3)), operations=(),
        as_of=100, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0),) * 3,
        order_bundle=OrderExecutionBundle(**values))


@pytest.mark.parametrize("factory", [command, controls, bundle])
def test_records_are_frozen_slotted_keyword_only_and_roundtrip(factory):
    value = factory()
    assert not hasattr(value, "__dict__")
    assert all(item.kw_only for item in fields(value) if item.init)
    with pytest.raises(TypeError):
        type(value)(value)
    with pytest.raises(TypeError):
        type(value)(unknown_field=1)
    for restored in (copy.copy(value), copy.deepcopy(value), pickle.loads(pickle.dumps(value))):
        assert restored == value
        assert hash(restored) == hash(value)
        with pytest.raises(FrozenInstanceError):
            setattr(restored, fields(restored)[0].name, None)


def test_v1_field_and_hash_contract_is_not_extended():
    original = PackageExecutionBundle(plans=(plan(),))
    assert tuple(item.name for item in fields(original)) == LEGACY_FIELDS
    assert tuple(asdict(original)) == LEGACY_FIELDS
    assert original.schema_version == 1
    assert not hasattr(original, "parent_controls")
    assert hash(original) == hash((original.plans, (), (), (), 1))
    extended = bundle(plans=original.plans)
    assert extended.schema_version == 2
    assert extended.parent_controls.schema_version == 1
    assert original != extended
    assert extended.plans is original.plans
    with pytest.raises(TypeError):
        PackageExecutionBundle(plans=original.plans, parent_controls=controls())


def test_v2_requires_an_exact_nonempty_schema_one_control_plan():
    with pytest.raises(TypeError, match="parent_controls"):
        PackageExecutionBundleV2(plans=(plan(),))
    with pytest.raises(TypeError, match="parent_controls"):
        bundle(parent_controls=None)
    with pytest.raises(ValueError, match="nonempty"):
        PackageParentControlPlanV1(commands=())
    with pytest.raises(TypeError):
        PackageParentControlPlanV1(commands=(command(),), schema_version=2)
    forged = controls()
    object.__setattr__(forged, "schema_version", 2)
    with pytest.raises(ValueError, match="schema_version"):
        bundle(parent_controls=forged)


@pytest.mark.parametrize("name", [
    "event_id", "command_id", "package_id", "account", "expected_revision", "new_revision",
    "economic_at", "available_at", "received_at", "source_id", "source_sequence",
    "microstep", "event_revision",
])
@pytest.mark.parametrize("bad", [True, 1.0, Integer(1)])
def test_command_integers_require_exact_ints(name, bad):
    with pytest.raises(TypeError, match=name):
        command(**{name: bad})


@pytest.mark.parametrize("changes", [
    {"event_id": -1}, {"event_id": 1 << 56}, {"command_id": -1},
    {"command_id": U64_MAX + 1}, {"package_id": U64_MAX + 1},
    {"account": -1}, {"account": U32_MAX + 1}, {"source_id": 0},
    {"source_id": I64_MAX + 1}, {"source_sequence": U64_MAX + 1},
    {"economic_at": I64_MIN - 1}, {"received_at": I64_MAX + 1},
    {"microstep": -1}, {"microstep": U32_MAX + 1},
    {"event_revision": -1}, {"event_revision": U32_MAX + 1},
])
def test_command_metadata_and_identity_bounds(changes):
    with pytest.raises(ValueError):
        command(**changes)


def test_initial_zero_and_exact_successor_do_not_simulate_business_acceptance():
    assert command().expected_revision == 0
    assert command(expected_revision=U64_MAX - 1, new_revision=U64_MAX).new_revision == U64_MAX
    for expected, new in ((0, 0), (0, 2), (2, 1), (U64_MAX, U64_MAX)):
        with pytest.raises(ValueError, match="expected_revision"):
            command(expected_revision=expected, new_revision=new)
    # Distinct stale/competing requests are retained for native rejection.
    stale = command(event_id=701, command_id=2, source_sequence=1)
    assert controls(command(), stale).commands == (command(), stale)


@pytest.mark.parametrize("bad", [None, True, 1.0, Integer(1), 0, -1, I64_MAX + 1])
def test_replacement_total_is_a_positive_exact_i64(bad):
    with pytest.raises((TypeError, ValueError), match="target_total_units"):
        command(action="replace_total", target_total_units=bad)


def test_cancel_has_no_total_and_replacement_preserves_total_without_clipping():
    for total in (0, 1, True):
        with pytest.raises(ValueError, match="no target_total_units"):
            command(target_total_units=total)
    for total in (1, 4, 8, I64_MAX):
        value = command(action="replace_total", target_total_units=total)
        assert bundle(parent_controls=controls(value)).parent_controls.commands[0] is value
    for action in ("amend", "replace", "place", "CANCEL", None, True):
        with pytest.raises(ValueError, match="action"):
            command(action=action)


@pytest.mark.parametrize("changes", [
    {"economic_at": 21}, {"available_at": 19}, {"received_at": 19},
])
def test_request_clocks_are_ordered_without_predeclaring_effectiveness(changes):
    with pytest.raises(ValueError, match="economic_at <= available_at <= received_at"):
        command(**changes)
    value = command(economic_at=20, available_at=21, received_at=22)
    assert value.received_at == 22
    assert {item.name for item in fields(value)}.isdisjoint({
        "effective_at", "effective_from", "ack_at", "acknowledged_at", "ack_received_at", "accepted_at",
    })


@pytest.mark.parametrize("causes,error", [
    ([1], TypeError), (Tuple((1,)), TypeError), ((True,), TypeError),
    ((Integer(1),), TypeError), ((1 << 56,), ValueError), ((-1,), ValueError),
    ((700,), ValueError), ((1, 1), ValueError), (tuple(range(17)), ValueError),
])
def test_cause_metadata_is_bounded_exact_and_acyclic_locally(causes, error):
    with pytest.raises(error):
        command(causes=causes)


def test_logical_retry_may_change_all_transport_metadata_without_losing_rows():
    first = command(action="replace_total", target_total_units=8)
    retry = replace(first, event_id=701, source_id=71, source_sequence=4,
                    economic_at=21, available_at=22, received_at=23,
                    microstep=1, event_revision=1, causes=(first.event_id,))
    roster = controls(first, retry)
    assert roster.commands == (first, retry)
    assert roster.commands[0] is first
    assert roster.commands[1] is retry
    assert first.received_at == 20
    assert bundle(parent_controls=roster).parent_controls is roster


@pytest.mark.parametrize("changes", [
    {"package_id": 11}, {"account": 1}, {"expected_revision": 1, "new_revision": 2},
    {"action": "cancel", "target_total_units": None}, {"target_total_units": 7},
])
def test_logical_identity_is_global_and_conflicting_payload_is_rejected(changes):
    first = command(action="replace_total", target_total_units=8)
    other = replace(first, event_id=701, source_sequence=1, **changes)
    with pytest.raises(ValueError, match="conflicting logical"):
        controls(first, other)


def test_transport_dedup_allows_only_exact_event_repetitions():
    first = command()
    assert controls(first, first).commands == (first, first)
    with pytest.raises(ValueError, match="event_id"):
        controls(first, replace(first, received_at=21))
    with pytest.raises(ValueError, match="source sequence"):
        controls(first, replace(first, event_id=701))


@pytest.mark.parametrize("bad", [[command()], Tuple((command(),)), (object(),)])
def test_control_collections_are_exact_tuples_of_exact_commands(bad):
    with pytest.raises(TypeError):
        PackageParentControlPlanV1(commands=bad)


def test_command_subclasses_and_tampered_numeric_fields_are_rejected():
    class Child(PackageParentCommandV1):
        pass

    with pytest.raises(TypeError, match="exact"):
        controls(Child(**{item.name: getattr(command(), item.name)
                          for item in fields(PackageParentCommandV1)}))
    forged = command()
    object.__setattr__(forged, "account", True)
    with pytest.raises(TypeError, match="account"):
        controls(forged)


def test_global_transport_and_logical_roster_limit_includes_exact_retries():
    first = command()
    assert len(PackageParentControlPlanV1(commands=(first,) * 4096).commands) == 4096
    distinct = tuple(replace(first, command_id=index, event_id=700 + index,
                             source_sequence=index) for index in range(4096))
    assert len(PackageParentControlPlanV1(commands=distinct).commands) == 4096
    with pytest.raises(ValueError, match="4096"):
        PackageParentControlPlanV1(commands=(first,) * 4097)


@pytest.mark.parametrize("policy", ["sim_account_atomic", "modeled_native_spread", "modeled_rfq"])
def test_only_existing_atomic_policies_are_supported_and_original_plan_is_retained(policy):
    original = plan(policy=policy, net_limit_count=0, net_currency=0)
    fingerprint = asdict(original)
    value = bundle(plans=(original,), parent_controls=controls(
        command(action="replace_total", target_total_units=8)))
    assert value.plans[0] is original
    assert asdict(original) == fingerprint
    assert original.target_units == 10
    assert original.profile_revision == 4
    assert original.maximum_attempts == value.plans[0].maximum_attempts


@pytest.mark.parametrize("changes", [
    {"package_id": 11}, {"account": 1},
    {"economic_at": 9}, {"available_at": 100, "received_at": 100},
    {"received_at": 100},
])
def test_package_binding_and_request_lifetime_are_preflight_errors(changes):
    with pytest.raises(ValueError):
        bundle(parent_controls=controls(command(**changes)))


def test_request_lifetime_equality_and_unsupported_ordinary_policy():
    for at in (10, 99):
        value = command(economic_at=at, available_at=at, received_at=at)
        assert bundle(parent_controls=controls(value)).parent_controls.commands == (value,)
    for policy in ("sequential", "concurrent"):
        with pytest.raises(ValueError, match="atomic"):
            bundle(plans=(plan(policy=policy),))


def test_package_observations_and_controls_share_budget_and_transport_namespaces():
    original = plan(policy="modeled_rfq", net_limit_count=0, net_currency=0)
    fact = quote()
    assert bundle(plans=(original,), quotes=(fact,) * 99_999).quotes[0] is fact
    with pytest.raises(ValueError, match="100000"):
        bundle(plans=(original,), quotes=(fact,) * 100_000)
    with pytest.raises(ValueError, match="event_id"):
        bundle(plans=(original,), quotes=(replace(fact, event_id=700),))
    with pytest.raises(ValueError, match="source sequence"):
        bundle(plans=(original,), quotes=(replace(fact, source_id=70),))


def test_envelope_requires_parent_capability_only_for_exact_v2():
    legacy = transport.FinancialExecutionRequestV1(financial=request(PackageExecutionBundle(plans=(plan(),))))
    current = transport.FinancialExecutionRequestV1(financial=request(bundle()))
    assert CAPABILITY not in legacy.handshake.required_capabilities
    assert CAPABILITY in current.handshake.required_capabilities
    assert set(current.handshake.required_capabilities) == set(legacy.handshake.required_capabilities) | {CAPABILITY}
    assert current.financial.order_bundle.package_bundle.schema_version == 2
    legacy.validate_components()
    current.validate_components()


def test_missing_capability_fails_header_before_component_walk(monkeypatch):
    value = request(bundle())
    default = transport.FinancialExecutionRequestV1(financial=value)
    handshake = BoundaryHandshakeV1(required_capabilities=tuple(
        item for item in default.handshake.required_capabilities if item != CAPABILITY))

    def forbidden():
        pytest.fail("header rejection must precede immutable walk")

    monkeypatch.setattr(transport, "_component_contracts", forbidden)
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        transport.FinancialExecutionRequestV1(financial=value, handshake=handshake)


def test_v2_schema_and_component_subclasses_do_not_weaken_exact_roots():
    current = request(bundle())
    object.__setattr__(current.order_bundle.package_bundle, "schema_version", 1)
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        transport.FinancialExecutionRequestV1(financial=current)

    class Child(PackageExecutionBundleV2):
        pass

    current = request(bundle())
    object.__setattr__(current.order_bundle, "package_bundle", Child(plans=(plan(),), parent_controls=controls()))
    with pytest.raises(ContractError, match="exact PackageExecutionBundle"):
        transport.FinancialExecutionRequestV1(financial=current)

    class ChildPlan(PackageParentControlPlanV1):
        pass

    current = request(bundle())
    object.__setattr__(current.order_bundle.package_bundle, "parent_controls", ChildPlan(commands=(command(),)))
    with pytest.raises(ContractError, match="exact PackageParentControlPlanV1"):
        transport.FinancialExecutionRequestV1(financial=current)


def test_envelope_rechecks_tampered_request_and_logical_payloads():
    current = request(bundle())
    item = current.order_bundle.package_bundle.parent_controls.commands[0]
    object.__setattr__(item, "received_at", 100)
    with pytest.raises(ValueError, match="deadline_at"):
        transport.FinancialExecutionRequestV1(financial=current)


def test_outer_order_budget_counts_every_parent_transport_row():
    packages = bundle(parent_controls=controls(command(), command()))
    # Setup + package setup + both supplied transport rows.
    assert request(packages, maximum_events=4).order_bundle.maximum_events == 4
    with pytest.raises(ValueError, match="maximum_events"):
        request(packages, maximum_events=3)


def test_parent_event_namespace_cannot_alias_a_scheduled_child_request():
    child = OrderExecutionScheduledCommand(event_id=700, source_id=90, source_sequence=0,
        economic_at=20, available_at=20, received_at=20,
        command=OrderExecutionCommand(command_id=900_000, action="cancel", order_id=900_000))
    with pytest.raises(ValueError, match="event_id|namespace|conflict"):
        request(bundle(), scheduled_commands=(child,))
