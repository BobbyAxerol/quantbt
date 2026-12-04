"""Package event boundaries, authored only; MAIN owns imports and execution."""
import copy
from dataclasses import FrozenInstanceError, fields, replace
import pickle
import sys
from types import SimpleNamespace

import pytest

from quantbt.core.financial_replay import (
    FinancialPrice, FinancialReplayRequest, native_financial_module,
)
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from quantbt.core.package_events import PackageHedgeUpdate, PackageQuote, PackageRiskUpdate
from quantbt.core.package_execution import PackageHedge
from quantbt.core.product_lifecycle import ProductFactor
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest,
)
from tests.packages_q12111.test_public_atomic import atomic_request, trace_times, with_quotes
from tests.packages_q12111.test_public_hedge import hedge_request
from tests.packages_q12111.test_public_packages import balances, command, run


I64_MAX, U64_MAX = (1 << 63) - 1, (1 << 64) - 1
U32_MAX = (1 << 32) - 1
SETUP_ID = 1 << 56


class IntSubclass(int):
    pass


class FloatSubclass(float):
    pass


class TupleSubclass(tuple):
    pass


def quote(**changes):
    original = atomic_request().order_bundle.package_bundle.quotes[0]
    return replace(original, **changes)


def metadata(index):
    return dict(event_id=80_000 + index, source_id=80_000 + index, source_sequence=0,
                economic_at=5, available_at=5, received_at=8)


def risk_request(**changes):
    price = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=1000)
    values = dict(frame=RiskFrame(5, 0, (price(1), price(.5), price(1 / 6))),
                  profiles=(RiskProfile(account=0, profile_id=1, revision=1,
                      effective_at=0, available_at=0, maximum_age_ns=1000, method="gross",
                      collateral=tuple(CollateralSchedule(i, (CollateralTier(None, 1.0),))
                                       for i in range(3)), margin=MarginParameters(.1, .05)),))
    values.update(changes)
    return RiskRequest(**values)


def risk_update(**changes):
    values = dict(**metadata(2), request=risk_request())
    values.update(changes)
    return PackageRiskUpdate(**values)


def mandate(**changes):
    factor = ProductFactor(factor_id=1, unit="price", economic_at=0, available_at=0,
        maximum_age_ns=1000, fx_d1=(0.0, 1.0, 0.0), fx_d2=(0.0, 0.0, 0.0),
        mark_d1=(1.0,), mark_d2=(0.0,))
    values = dict(node_id=2, factor=factor, risk_currency=0, target=0.0,
                  tolerance=0.0, exposure_per_lot=.0001, maximum_lots=100_000)
    values.update(changes)
    return PackageHedge(**values)


def hedge_update(**changes):
    values = dict(**metadata(3), package_id=1, revision=2, hedge=mandate())
    values.update(changes)
    return PackageHedgeUpdate(**values)


def forged(record, **changes):
    """Bypass dataclass construction, not the FinancialReplayRequest route."""
    values = {item.name: getattr(record, item.name) for item in fields(record)}
    values.update(changes)
    return SimpleNamespace(**values)


def raw_request(group, record):
    value = hedge_request() if group == "hedge_updates" else atomic_request()
    object.__setattr__(value.order_bundle.package_bundle, group, (record,))
    assert type(value) is FinancialReplayRequest
    return value


def assert_raw_guard(value, match=None):
    import _quantbt_native

    with pytest.raises((TypeError, ValueError, OverflowError), match=match) as caught:
        _quantbt_native.run_financial_account_v1(value)
    assert not hasattr(caught.value, "quantbt_financial_partial")


@pytest.mark.parametrize("factory", [quote, risk_update, hedge_update])
def test_event_records_are_frozen_slotted_keyword_only_and_roundtrip(factory):
    value = factory()
    assert not hasattr(value, "__dict__")
    assert all(item.kw_only for item in fields(value) if item.init)
    with pytest.raises(TypeError):
        type(value)(value)
    with pytest.raises(TypeError):
        factory(unknown_field=1)
    for restored in (copy.copy(value), copy.deepcopy(value), pickle.loads(pickle.dumps(value))):
        assert restored == value
        assert hash(restored) == hash(value)
        with pytest.raises(FrozenInstanceError):
            restored.event_id = 0


@pytest.mark.parametrize("factory", [quote, risk_update, hedge_update])
@pytest.mark.parametrize("name", ["event_id", "source_id", "source_sequence", "economic_at",
                                  "available_at", "received_at", "microstep", "event_revision"])
@pytest.mark.parametrize("bad", [True, 1.0, IntSubclass(1)])
def test_common_event_integer_fields_do_not_coerce(factory, name, bad):
    with pytest.raises(TypeError, match=name):
        factory(**{name: bad})


@pytest.mark.parametrize("name", ["quote_id", "profile_revision", "account", "package_id",
    "valid_until", "minimum_units", "maximum_units", "net_currency", "net_price_count"])
@pytest.mark.parametrize("bad", [True, 1.0, IntSubclass(1)])
def test_quote_integer_fields_require_actual_python_ints(name, bad):
    with pytest.raises(TypeError, match=name):
        quote(**{name: bad})


@pytest.mark.parametrize("name", ["firm", "revoked", "fees_included", "parent_fok"])
@pytest.mark.parametrize("bad", [0, 1, None, "true"])
def test_quote_flags_require_real_bools(name, bad):
    with pytest.raises(TypeError, match=name):
        quote(**{name: bad})


@pytest.mark.parametrize("factory", [quote, risk_update, hedge_update])
@pytest.mark.parametrize("changes", [
    {"economic_at": 9}, {"received_at": 4}, {"source_id": 0},
    {"event_id": SETUP_ID}, {"event_id": SETUP_ID + (1 << 52)},
    {"source_id": 1 << 63}, {"source_sequence": U64_MAX + 1},
    {"microstep": U32_MAX + 1}, {"event_revision": U32_MAX + 1},
    {"causes": (SETUP_ID,)}, {"causes": (9, 9)},
])
def test_event_clocks_namespaces_and_integer_widths_are_bounded(factory, changes):
    with pytest.raises(ValueError):
        factory(**changes)


@pytest.mark.parametrize("factory", [quote, risk_update, hedge_update])
@pytest.mark.parametrize("bad", [[9], TupleSubclass((9,)), (True,), (IntSubclass(9),)])
def test_causes_require_exact_tuple_and_actual_integer_ids(factory, bad):
    with pytest.raises(TypeError):
        factory(causes=bad)


@pytest.mark.parametrize("factory", [quote, risk_update, hedge_update])
def test_event_cannot_cause_itself(factory):
    value = factory()
    with pytest.raises(ValueError, match="itself"):
        replace(value, causes=(value.event_id,))


@pytest.mark.parametrize("name", ["ratios", "prices"])
@pytest.mark.parametrize("bad", [[2, -3], TupleSubclass((2, -3)), (True, 3), (IntSubclass(2), 3)])
def test_quote_vectors_are_strict_tuples_of_ints(name, bad):
    with pytest.raises(TypeError):
        quote(**{name: bad})


@pytest.mark.parametrize("changes", [
    {"ratios": (0, -3)}, {"ratios": ()}, {"ratios": (2,)},
    {"ratios": (2, I64_MAX + 1)}, {"prices": (0, 8)},
    {"minimum_units": 0}, {"minimum_units": 3, "maximum_units": 2},
    {"net_price_count": I64_MAX + 1},
])
def test_quote_shape_size_and_signed_count_bounds(changes):
    with pytest.raises(ValueError):
        quote(**changes)


def test_signed_quote_ratios_must_match_template_sides_not_absolute_sizes():
    value = atomic_request()
    packages = value.order_bundle.package_bundle
    assert packages.quotes[0].ratios == (2, -3)
    with pytest.raises(ValueError, match="signed ratios"):
        replace(packages, quotes=(quote(ratios=(2, 3)),))
    assert quote(net_price_count=0).net_price_count == 0
    assert quote().fidelity == "modeled"


@pytest.mark.parametrize("bad", [True, FloatSubclass(1.0), float("nan"), float("inf")])
def test_nested_risk_price_and_margin_scalars_are_strict_and_finite(bad):
    value = risk_request()
    bad_frame = replace(value.frame, fx=(replace(value.frame.fx[0], value=bad),) + value.frame.fx[1:])
    bad_profile = replace(value.profiles[0], margin=replace(value.profiles[0].margin, initial_rate=bad))
    for changed in (replace(value, frame=bad_frame), replace(value, profiles=(bad_profile,))):
        with pytest.raises((TypeError, ValueError)):
            risk_update(request=changed)


@pytest.mark.parametrize("bad", [True, FloatSubclass(1.0), float("nan"), float("-inf")])
def test_hedge_mandate_rejects_coerced_or_nonfinite_scalars(bad):
    for name in ("target", "tolerance", "exposure_per_lot"):
        with pytest.raises((TypeError, ValueError)):
            hedge_update(hedge=mandate(**{name: bad}))


@pytest.mark.parametrize("bad", [True, 0, 2])
def test_risk_schema_version_is_checked_despite_frozen_field(bad):
    value = risk_request()
    object.__setattr__(value, "schema_version", bad)
    with pytest.raises((TypeError, ValueError), match="schema_version"):
        risk_update(request=value)


def test_risk_frontier_and_hedge_revision_identity_are_explicit():
    with pytest.raises(ValueError, match="frame.as_of"):
        risk_update(request=replace(risk_request(), frame=replace(risk_request().frame, as_of=6)))
    packages = hedge_request().order_bundle.package_bundle
    assert replace(packages, hedge_updates=(hedge_update(),)).hedge_updates[0].revision == 2
    for changed in (hedge_update(revision=1), hedge_update(hedge=mandate(node_id=1)),
                    hedge_update(hedge=mandate(risk_currency=1))):
        with pytest.raises(ValueError, match="identity|revision"):
            replace(packages, hedge_updates=(changed,))


def test_nested_record_subclasses_are_not_accepted_as_typed_inputs():
    class QuoteSubclass(PackageQuote):
        pass

    original = quote()
    child = QuoteSubclass(**{item.name: getattr(original, item.name) for item in fields(original) if item.init})
    with pytest.raises(TypeError, match="PackageQuote"):
        replace(atomic_request().order_bundle.package_bundle, quotes=(child,))


@pytest.mark.parametrize("field", ["quotes", "risk_updates", "hedge_updates"])
def test_bundle_collections_reject_mutable_lists_even_when_empty(field):
    with pytest.raises(TypeError, match=field):
        replace(atomic_request().order_bundle.package_bundle, **{field: []})


@pytest.mark.parametrize("changes", [
    {"event_id": True}, {"event_id": SETUP_ID}, {"source_id": 0},
    {"source_sequence": IntSubclass(1)}, {"economic_at": 6}, {"received_at": 4},
    {"firm": 1}, {"revoked": 0}, {"parent_fok": 1}, {"fees_included": 1},
    {"minimum_units": True}, {"maximum_units": 0}, {"net_price_count": True},
    {"net_price_count": I64_MAX + 1}, {"microstep": True}, {"event_revision": True},
    {"ratios": [2, -3]}, {"ratios": TupleSubclass((2, -3))},
    {"ratios": (2, True)}, {"ratios": (2, 3)}, {"ratios": (0, -3)},
    {"prices": (float("nan"), 8)}, {"causes": (True,)}, {"causes": (SETUP_ID,)},
    {"fidelity": "observed"},
])
def test_raw_quote_ffi_guards_cannot_be_bypassed_with_duck_records(changes):
    assert_raw_guard(raw_request("quotes", forged(quote(), **changes)))


@pytest.mark.parametrize("case", ["frame_bool", "fx_list", "price_bool", "price_nan",
                                  "margin_bool", "locked_bool", "horizon_bool", "frontier"])
def test_raw_risk_ffi_guards_validate_nested_primitives(case):
    original = risk_request()
    changes = {}
    if case == "frame_bool":
        changes["frame"] = forged(original.frame, as_of=True)
    elif case == "fx_list":
        changes["frame"] = forged(original.frame, fx=list(original.frame.fx))
    elif case in ("price_bool", "price_nan"):
        bad = True if case == "price_bool" else float("nan")
        changes["frame"] = forged(original.frame,
            fx=(forged(original.frame.fx[0], value=bad),) + original.frame.fx[1:])
    elif case == "margin_bool":
        changes["profiles"] = (forged(original.profiles[0],
            margin=forged(original.profiles[0].margin, initial_rate=True)),)
    elif case == "locked_bool":
        profile = original.profiles[0]
        changes["profiles"] = (forged(profile, collateral=(
            forged(profile.collateral[0], locked_eligible=1),) + profile.collateral[1:]),)
    elif case == "horizon_bool":
        changes["horizons"] = (True,)
    else:
        changes["frame"] = forged(original.frame, as_of=6)
    record = forged(risk_update(), request=forged(original, **changes))
    assert_raw_guard(raw_request("risk_updates", record))


@pytest.mark.parametrize("case", ["revision_bool", "event_clock", "node_bool", "target_nan",
                                  "tolerance_bool", "smooth_int", "factor_tuple", "derivative_bool"])
def test_raw_hedge_update_ffi_guards_validate_nested_primitives(case):
    value = hedge_update()
    if case == "revision_bool":
        record = forged(value, revision=True)
    elif case == "event_clock":
        record = forged(value, received_at=4)
    else:
        changes = {}
        if case == "node_bool":
            changes["node_id"] = True
        elif case == "target_nan":
            changes["target"] = float("nan")
        elif case == "tolerance_bool":
            changes["tolerance"] = True
        else:
            changes["factor"] = forged(value.hedge.factor, **{
                "smooth_int": {"smooth": 1}, "factor_tuple": {"fx_d1": [0.0, 1.0, 0.0]},
                "derivative_bool": {"mark_d1": (True,)},
            }[case])
        record = forged(value, hedge=forged(value.hedge, **changes))
    assert_raw_guard(raw_request("hedge_updates", record))


@pytest.mark.parametrize("layer", ["financial", "order", "package", "risk"])
@pytest.mark.parametrize("bad", [True, 0, 2])
def test_raw_replay_schema_versions_fail_before_financial_execution(layer, bad):
    if layer == "risk":
        original = risk_request()
        value = raw_request("risk_updates", forged(risk_update(),
            request=forged(original, schema_version=bad)))
    else:
        value = atomic_request()
        target = {"financial": value, "order": value.order_bundle,
                  "package": value.order_bundle.package_bundle}[layer]
        object.__setattr__(target, "schema_version", bad)
    if layer == "order" and bad == 2:
        expected = "recorded algorithms require exact RecordedAlgorithmOrderBundleV2"
    elif layer == "package" and bad == 2:
        expected = "package schema 2 requires exact PackageExecutionBundleV2"
    else:
        expected = "schema|version|int|bool"
    assert_raw_guard(value, match=expected)


def test_raw_parent_control_roots_cannot_downgrade_or_use_subclasses():
    from tests.packages_q12111 import test_parent_control_contract as fixture

    original = fixture.bundle()
    value = replace(fixture.request(original), admission="model_proposal")
    object.__setattr__(original, "schema_version", 1)
    assert_raw_guard(value, match="package parent_controls requires schema 2")

    class DerivedBundle(fixture.PackageExecutionBundleV2):
        pass

    original = fixture.bundle()
    value = replace(fixture.request(original), admission="model_proposal")
    derived = DerivedBundle(plans=original.plans, parent_controls=original.parent_controls)
    object.__setattr__(value.order_bundle, "package_bundle", derived)
    assert_raw_guard(value, match="requires exact PackageExecutionBundleV2")

    class DerivedControls(fixture.PackageParentControlPlanV1):
        pass

    derived = DerivedControls(commands=original.parent_controls.commands)
    object.__setattr__(original, "parent_controls", derived)
    object.__setattr__(value.order_bundle, "package_bundle", original)
    assert_raw_guard(value, match="requires exact PackageParentControlPlanV1")


@pytest.mark.parametrize("case", ["event_id", "source_sequence"])
def test_conflicting_quote_identity_is_guarded_in_python_and_raw_ffi(case):
    value = atomic_request()
    packages = value.order_bundle.package_bundle
    original = packages.quotes[0]
    changed = replace(original, quote_id=78, prices=(9, 8),
        event_id=original.event_id if case == "event_id" else original.event_id + 1)
    with pytest.raises(ValueError, match="conflicting|source sequence"):
        replace(packages, quotes=(original, changed))
    object.__setattr__(packages, "quotes", (original, changed))
    assert_raw_guard(value, match="conflicting|source sequence")


@pytest.mark.parametrize("kind", ["place", "amend", "cancel_first", "cancel_last"])
def test_raw_external_commands_cannot_take_package_reserved_namespaces(kind):
    value = atomic_request()
    plan = value.order_bundle.package_bundle.plans[0]
    base = plan.nodes[0].command
    if kind == "place":
        control = replace(command(9, 0, 1, 1, price=10), order_id=base.order_id)
    elif kind == "amend":
        control = OrderExecutionCommand(command_id=900_000, order_id=base.order_id,
            action="amend", revision_id=2, demand_unit="lots", demand_count=1)
    else:
        identity = base.command_id + (plan.maximum_steps + plan.maximum_attempts + 32
                                      if kind == "cancel_last" else 0)
        control = OrderExecutionCommand(command_id=identity, order_id=base.order_id, action="cancel")
    scheduled = OrderExecutionScheduledCommand(command=control, event_id=90_001, source_id=90_001,
        source_sequence=0, economic_at=3, available_at=3, received_at=3)
    with pytest.raises(ValueError, match="namespace"):
        replace(value.order_bundle, scheduled_commands=(scheduled,))
    object.__setattr__(value.order_bundle, "scheduled_commands", (scheduled,))
    assert_raw_guard(value, match="namespace|reserved|conflict|overlap")


@pytest.mark.parametrize("capability", [None, 0, 2])
def test_missing_or_incompatible_package_capability_never_executes_fallback(monkeypatch, capability):
    value = atomic_request()
    assert type(value) is FinancialReplayRequest
    old = SimpleNamespace(ORDER_EXECUTION_SCHEMA_VERSION=1,
        run_financial_account_v1=lambda _value: pytest.fail("missing capability must prevent execution"))
    if capability is not None:
        old.PACKAGE_EXECUTION_SCHEMA_VERSION = capability
    monkeypatch.setitem(sys.modules, "_quantbt_native", old)
    for entrypoint in (native_financial_module, run):
        with pytest.raises(RuntimeError, match="package-execution schema"):
            entrypoint(value)


def test_unreceived_quote_price_mutation_cannot_change_client_prefix():
    value = atomic_request(locus="client", as_of=15, quote_changes={"received_at": 30})
    original = value.order_bundle.package_bundle.quotes[0]
    changed = with_quotes(value, (replace(original, prices=(9, 8), net_price_count=-6),))
    before, other_before = run(value), run(changed)
    assert balances(before) == balances(other_before)
    assert before.native.order_execution.original_fill_count == 0
    assert other_before.native.order_execution.original_fill_count == 0
    assert not trace_times(before, "ATOMIC_REQUEST")
    assert not trace_times(other_before, "ATOMIC_REQUEST")
    after, other_after = run(replace(value, as_of=30)), run(replace(changed, as_of=30))
    assert trace_times(after, "ATOMIC_COMMITTED") == [30]
    assert trace_times(other_after, "ATOMIC_COMMITTED") == [30]
    assert balances(after)[(0, 0)][0] == 1_000_008
    assert balances(other_after)[(0, 0)][0] == 1_000_012
