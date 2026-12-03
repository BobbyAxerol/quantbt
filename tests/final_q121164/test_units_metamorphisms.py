"""U03 pure dimension guards plus an opt-in 75-session real-pilot matrix.

The default tests use tiny typed inputs ONLY to test the transformations. Every
public run reconstructs retained real-pilot inputs. Parent supplies the exact
artifact/source freeze, serial owner and capture around endpoint.simulate.
Q121_FINAL_U03_NATIVE=1 enables financial runs; no retry or old-NAV helper.
"""
from dataclasses import dataclass, fields, replace
from fractions import Fraction
import os
from types import SimpleNamespace

import pytest

from quantbt.contracts._shared import canonical_json
from quantbt.contracts.identity import AccountIdentityV1, AssetIdentityV1, InstrumentIdentityV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_family import FamilyAccountBinding, FamilyAssetBinding, FamilyExecutionSpec, FamilyInstrumentBinding
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_business import OrderBusinessResponsePlan
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionFee, OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile
from quantbt.core.package_execution import PackageExecutionBundle, PackageFinancial, PackagePlan
from quantbt.core.product_lifecycle import ProductBundle, ProductEvent, ProductProfile
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

from tools.q121_runtime import final164_units as u
from tools.q121_runtime import final164_units_trace as trace


def price(value):
    return FinancialPrice(float(value), 1, 1, maximum_age_ns=100)


def binding(symbol, base, quote):
    fee = (OrderExecutionFee(currency=quote, basis="quote_notional", rate="0.0004", minimum_count=3),)
    return OrderExecutionInstrument(symbol=symbol, definition_revision=1, kind="spot", base=base, quote=quote,
        price_quantum="0.01", quantity_quantum="0.001", minimum_lots=1, maximum_lots=1000,
        minimum_quote_notional_count=5, lower_price_ticks=1, upper_price_ticks=100000,
        maker_fees=fee, taker_fees=fee)


def fixture_request():
    """Synthetic dimension-only input, never used as a real-pilot substitute."""
    bindings = (binding(0, 1, 0), binding(1, 0, 2), binding(2, 2, 1))
    profile = OrderExecutionProfile(revision=1, maximum_orders=8, maximum_reports_per_order=8,
        maximum_commands_per_callback=4, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0)
    fx, marks = (price(1), price(50), price(10)), (price(40),)
    risk = RiskRequest(RiskFrame(1, 0, fx, marks), (RiskProfile(0, 1, 1, 1, 1, 100, "gross",
        (CollateralSchedule(0, (CollateralTier(100., .8), CollateralTier(None, .5))),),
        MarginParameters(.1, .05, 2., 1., 3., 4.)),))
    events = (
        CarryEvent(1, "fx", (1, 100), 2, 2, 1, 1, reference="51", received_at=2),
        CarryEvent(2, "mark", (0, 100), 2, 2, 1, 2, reference="41", received_at=2),
        CarryEvent(3, "funding_entitlement", (0, 0, 0), 3, 3, 1, 3, reference="41", received_at=3),
        CarryEvent(4, "funding_payment", (3,), 3, 3, 1, 4, rate="0.001", received_at=3, causes=(3,)),
        CarryEvent(5, "borrow_terms", (0, 0, 100, 5, 10000, 3, 100), 1, 1, 2, 1, rate="0.05", received_at=1),
    )
    quotes = (OrderExecutionOpportunity(event_id=100, source_id=3, source_sequence=1, economic_at=4,
        available_at=5, received_at=6, liquidity_id=100, symbol=0, side=1, price_ticks=5000,
        lots=10, role="taker", maximum_age_ns=10),)
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.01", principal_limit=10000),
        FinancialCurrency("0.001"), FinancialCurrency("0.0001")), operations=(), as_of=10,
        reporting_currency=0, fx=fx, marks=marks, instruments=(FinancialInstrument(0, "0.001", "2"),),
        opening_balances=((0, 0, (10000, 20, 0, 5, 2, 7, 3)),),
        opening_positions=((0, 0, -2, 39., 10),),
        order_bundle=OrderExecutionBundle(profile=profile, instruments=bindings, opportunities=quotes, initial_risk=risk, started_at=1),
        carry_bundle=CarryBundle(events), retention="audit")


def fixture_spec(request):
    return FamilyExecutionSpec(family="triangular",
        assets=tuple(FamilyAssetBinding(currency=i, identity=AssetIdentityV1("issuer", "network", name))
                     for i, name in enumerate(("REPORT", "ETH", "BTC"))),
        accounts=(FamilyAccountBinding(account=0, identity=AccountIdentityV1("venue", "entity", "account", "wallet")),),
        instruments=tuple(FamilyInstrumentBinding(identity=InstrumentIdentityV1("venue", "entity", "product-" + str(b.symbol)),
            alias="alias-" + str(b.symbol), definition=b, accounts=(0,)) for b in request.order_bundle.instruments),
        domain_requirements=("orders", "packages"))


def test_all_accepted_short_profiles_are_indexed_and_budget_is_exact():
    assert len(u.PROFILES) == 25
    assert len(u.RUNNABLE_PROFILES) == 25
    assert len({row.key for row in u.PROFILES}) == 25
    assert u.PLANNED_NATIVE_SESSIONS == len(u.NATIVE_SESSION_PLAN) == 75
    assert len(set(u.NATIVE_SESSION_PLAN)) == 75
    assert u.ARM_SURFACES == (("baseline", "family"), ("rename", "family"), ("denomination_x100", "generic"))
    assert {r.family for r in u.RUNNABLE_PROFILES} == {
        "funding", "basis", "financed_carry", "index_basket", "triangular", "stat_arb_pair",
        "cross_exchange", "calendar_spread", "portfolio"}
    for family in {r.family for r in u.RUNNABLE_PROFILES}:
        assert {r.scenario for r in u.RUNNABLE_PROFILES if r.family == family} >= {"base", "adverse"}


@pytest.mark.parametrize("level", ["score", "compact"])
def test_accepted_lower_retention_profiles_keep_their_actual_visible_contract(level):
    rows = [r for r in u.RUNNABLE_PROFILES if r.retention == level]
    assert len(rows) == 1 and rows[0].family == "funding" and rows[0].blocked is None


def test_typed_registry_is_closed_and_immutable():
    for cls, registry in u.FIELD_UNITS.items():
        assert set(registry) == {field.name for field in fields(cls)}
    assert u.FIELD_UNITS[FinancialInstrument]["multiplier"] is u.Unit.RATIO
    assert u.FIELD_UNITS[FinancialInstrument]["quantity_quantum"] is u.Unit.PHYSICAL
    with pytest.raises(TypeError):
        u.FIELD_UNITS[FinancialPrice]["value"] = u.Unit.EXACT


def test_denomination_transforms_cash_quanta_fx_not_counts_rates_or_clocks():
    original = fixture_request()
    transformed = u.Denomination(original).transform(original)
    assert original.order_bundle.business_response_plan is transformed.order_bundle.business_response_plan is None
    assert Fraction(transformed.currencies[0].quantum) == 1
    assert transformed.currencies[1:] == original.currencies[1:]
    assert transformed.opening_balances == original.opening_balances
    assert transformed.opening_positions == ((0, 0, -2, 3900., 10),)
    assert [p.value for p in transformed.fx] == [1., 5000., 1000.]
    assert transformed.marks[0].value == 4000.
    assert transformed.as_of == original.as_of
    assert transformed.instruments == original.instruments
    assert transformed.order_bundle.opportunities == original.order_bundle.opportunities
    for a, b in zip(original.carry_bundle.events, transformed.carry_bundle.events, strict=True):
        assert replace(b, reference=a.reference) == a
    assert [e.reference for e in transformed.carry_bundle.events[:3]] == ["5100", "4100", "4100"]
    assert transformed.carry_bundle.events[3].payload == (3,)
    assert transformed.carry_bundle.events[3].causes == (3,)


@pytest.mark.parametrize("symbol,price_scale,quantity_scale", [(0, 100, 1), (1, Fraction(1, 100), 100), (2, 1, 1)])
def test_quote_over_base_rule_including_reporting_as_base(symbol, price_scale, quantity_scale):
    original = fixture_request()
    before = original.order_bundle.instruments[symbol]
    after = u.Denomination(original).transform(original).order_bundle.instruments[symbol]
    assert Fraction(after.price_quantum) == Fraction(before.price_quantum) * price_scale
    assert Fraction(after.quantity_quantum) == Fraction(before.quantity_quantum) * quantity_scale
    assert replace(after, price_quantum=before.price_quantum, quantity_quantum=before.quantity_quantum) == before


def test_margin_amounts_and_native_tier_bounds_scale_but_ratios_do_not():
    original = fixture_request()
    before = original.order_bundle.initial_risk.profiles[0]
    after = u.Denomination(original).transform(original).order_bundle.initial_risk.profiles[0]
    assert after.margin == MarginParameters(.1, .05, 200., 100., 300., 400.)
    assert after.collateral[0].tiers == (CollateralTier(10000., .8), CollateralTier(None, .5))
    assert after.effective_at == before.effective_at


@pytest.mark.parametrize("basis,currency,expected", [
    ("quote_notional", 2, "0.000004"), ("base_quantity", 1, "0.0004"),
    ("native_per_lot", 0, "0.0400"),
])
def test_foreign_fee_dimensions_are_conversion_coefficients_not_blanket_percent(basis, currency, expected):
    request = fixture_request()
    fee = OrderExecutionFee(currency=currency, basis=basis, rate="0.0004", minimum_count=7)
    before = replace(request.order_bundle.instruments[0], maker_fees=(fee,), taker_fees=(fee,))
    after = u.Denomination(request).transform(before)
    assert Fraction(after.maker_fees[0].rate) == Fraction(expected)
    assert after.maker_fees[0].currency == currency and after.maker_fees[0].minimum_count == 7


def test_package_credit_references_counts_and_dependency_order_are_invariant():
    request = fixture_request()
    borrow = CarryEvent(500, "borrow", (0, 0, 100), 1, 1, 5, 1, received_at=1)
    repay = CarryEvent(501, "repay", (0, 0, 110, 1, 1), 1, 1, 5, 2, received_at=1, causes=(500,))
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2, deadline_at=10,
        policy="sequential", nodes=(PackageFinancial(node_id=1, event=borrow),
        PackageFinancial(node_id=2, event=repay, after=(1,), not_before=9)))
    packages = PackageExecutionBundle(plans=(plan,))
    assert u.Denomination(request).transform(packages) == packages


def test_preexpiry_calendar_definition_has_explicit_linear_price_dimension():
    request = fixture_request()
    profile = ProductProfile(0, "linear_future", 0, 0, 100, 101, 101, 101, 101, strike="40")
    event = ProductEvent(700, "definition", (), 1, 1, 7, 1, profile=profile, received_at=1)
    products = ProductBundle((event,))
    actual = u.Denomination(request).transform(products)
    assert actual.events[0].profile.strike == "4000"
    assert replace(actual.events[0].profile, strike="40") == profile


@pytest.mark.parametrize("mutation,message", [
    (lambda q: replace(q, instruments=(replace(q.instruments[0], product="inverse"),)), "product/multiplier"),
    (lambda q: replace(q, carry_bundle=CarryBundle((CarryEvent(9, "unknown", (), 1, 1, 1, 1),))), "carry payload"),
    (lambda q: replace(q, order_bundle=replace(q.order_bundle, initial_risk=replace(q.order_bundle.initial_risk, factor_bands=(object(),)))), "risk-factor"),
    (lambda q: replace(q, order_bundle=replace(
        q.order_bundle, business_response_plan=OrderBusinessResponsePlan(responses=()),
    )), "order business response plan dimensions"),
])
def test_unknown_dimensions_fail_closed_even_before_baseline(mutation, message):
    request = mutation(fixture_request())
    with pytest.raises(u.DimensionError, match=message):
        u.Denomination(request, 1).transform(request)


def test_unknown_typed_field_and_ownerless_price_cannot_be_preserved_as_exact():
    @dataclass(frozen=True)
    class Unknown:
        rate: float
    units = u.Denomination(fixture_request())
    for value in (Unknown(.1), price(1)):
        with pytest.raises(u.DimensionError):
            units.transform(value)


def test_identity_rename_changes_typed_entities_not_just_aliases_and_inverse_is_total():
    spec = fixture_spec(fixture_request())
    renamed, mapping = u.rename_spec(spec)
    assert renamed.fingerprint != spec.fingerprint
    assert u.inverse_spec(renamed, mapping) == spec
    assert {b.identity.key for b in spec.assets}.isdisjoint(b.identity.key for b in renamed.assets)
    assert {b.identity.key for b in spec.accounts}.isdisjoint(b.identity.key for b in renamed.accounts)
    assert {b.identity.key for b in spec.instruments}.isdisjoint(b.identity.key for b in renamed.instruments)
    assert tuple(b.definition for b in spec.instruments) == tuple(b.definition for b in renamed.instruments)
    for b in renamed.instruments:
        assert b.accounts == (0,)
        assert (b.identity.venue, b.identity.legal_entity) == (
            renamed.accounts[0].identity.venue, renamed.accounts[0].identity.legal_entity)
    with pytest.raises(u.DimensionError, match="unmapped identity"):
        mapping.apply("forgotten-reference")


@pytest.mark.parametrize("pairs", [(("a", "x"), ("b", "x")), (("a", "b"), ("b", "c"))])
def test_rename_rejects_collision_or_non_disjoint_domain(pairs):
    with pytest.raises(u.DimensionError, match="bijection"):
        u.IdentityBijection(pairs)


def test_float_normalization_is_keyed_and_preserves_unavailable_masks():
    request = fixture_request()
    arrays = {
        "nav": trace.Buffer("float64", (2,), (10000., float("nan"))),
        "valid": trace.Buffer("bool", (2,), (True, False)),
        "wallet_counts": trace.Buffer("int64", (1, 7), (10000, 20, 0, 5, 2, 7, 3)),
        "position_keys": trace.Buffer("uint32", (2,), (0, 0)),
        "position_basis": trace.Buffer("float64", (1,), (3900.,)),
    }
    actual = trace.normalize_arrays("history", arrays, u.Denomination(request))
    assert actual["nav"].values[0] == trace.Analytic(100., 1e-8)
    assert actual["position_basis"].values[0] == trace.Analytic(39., 1e-10)
    assert actual["valid"] == arrays["valid"]
    assert actual["wallet_counts"] == arrays["wallet_counts"]
    trace.compare_trace(actual, actual)
    with pytest.raises(u.DimensionError, match="unknown floating"):
        trace.normalize_arrays("history", {"surprise_float": trace.Buffer("float64", (1,), (1.,))}, u.Denomination(request))


def test_exact_committed_price_relabeling_uses_no_new_price_epsilon():
    request = fixture_request()
    arrays = {"price_keys": trace.Buffer("uint32", (2, 2), (0, 0, 1, 0)),
              "price_values": trace.Buffer("float64", (2,), (1., 4100.))}
    normalized = trace.normalize_arrays("history", arrays, u.Denomination(request))
    assert normalized["price_values"].values == (trace.Analytic(1., 0.), trace.Analytic(41., 0.))
    arrays["price_values"] = trace.Buffer("float64", (2,), (1., 4100.000000001))
    with pytest.raises(u.DimensionError, match="exact transformed ingress"):
        trace.normalize_arrays("history", arrays, u.Denomination(request))


def test_absent_hedge_mandate_keeps_explicit_zero_sentinel_and_false_mask():
    arrays = {"mandate_values": trace.Buffer("float64", (3,), (0., 0., 0.)),
              "mandate_valid": trace.Buffer("bool", (1,), (False,))}
    normalized = trace.normalize_arrays("packages", arrays, u.Denomination(fixture_request()))
    assert normalized["mandate_values"].values == (trace.Analytic(0., 0.),) * 3
    assert normalized["mandate_valid"] == arrays["mandate_valid"]
    arrays["mandate_valid"] = trace.Buffer("bool", (1,), (True,))
    with pytest.raises(u.DimensionError, match="unregistered residual mandate"):
        trace.normalize_arrays("packages", arrays, u.Denomination(fixture_request()))


@pytest.mark.parametrize("field", ["fill_delta_lots", "fee_count", "clock", "valid", "debt", "reserve", "claim", "residual"])
def test_comparator_detects_every_exact_count_clock_mask_and_first_divergence(field):
    left = {field: (0, 1, 2), "later": 3}
    right = {field: (0, 9, 2), "later": 4}
    with pytest.raises(AssertionError, match=field + r"\[1\]"):
        trace.compare_trace(left, right)


def test_comparator_does_not_widen_existing_tolerances_or_accept_bare_floats():
    trace.compare_trace(trace.Analytic(1., 1e-8), trace.Analytic(1. + 1e-9, 1e-8))
    with pytest.raises(AssertionError, match="analytic differs"):
        trace.compare_trace(trace.Analytic(1., 1e-8), trace.Analytic(1. + 2e-8, 1e-8))
    with pytest.raises(AssertionError, match="tolerance differs"):
        trace.compare_trace(trace.Analytic(1., 1e-8), trace.Analytic(1., 1e-7))
    with pytest.raises(u.DimensionError, match="bare float"):
        trace.compare_trace(1., 1.)


def test_unknown_actual_trace_field_blocks_instead_of_dividing_all_floats():
    with pytest.raises(u.DimensionError, match="unknown public trace fields: mystery"):
        trace._surface(SimpleNamespace(nav=1., mystery=3.), {"nav"})


@pytest.mark.parametrize("level", ["score", "compact"])
def test_lower_retention_preserves_explicit_omission_not_a_fabricated_empty_report(level):
    layout = trace.ORDER_LAYOUTS["report_fee_counts"]
    output = SimpleNamespace(array_schema=(("report_fee_counts", layout[0], 1, layout[1]),), report_fee_counts=None)
    visible = trace._schema_buffers(output, trace.ORDER_LAYOUTS, omitted=True)
    assert visible == {"report_fee_counts": None}
    trace.compare_trace(dict(retention=level, reports="OMITTED_BY_RETENTION", arrays=visible),
                        dict(retention=level, reports="OMITTED_BY_RETENTION", arrays=visible))
    with pytest.raises(u.DimensionError, match="requested visible array unavailable"):
        trace._schema_buffers(output, trace.ORDER_LAYOUTS)
    with pytest.raises(AssertionError, match="type differs"):
        trace.compare_trace(visible, {"report_fee_counts": ()})


@pytest.fixture(scope="module")
def sealed_real_matrix():
    """Admit every retained dimensional field before the FIRST account call."""
    matrix = {}
    for row in u.RUNNABLE_PROFILES:
        pilot = u.reconstruct(row)
        selected = u.arms(pilot)
        matrix[row.key] = (pilot, selected, tuple((canonical_json(a.request), canonical_json(a.spec)) for a in selected))
    return matrix


@pytest.mark.skipif(os.environ.get("Q121_FINAL_U03_NATIVE") != "1", reason="parent serial source/artifact freeze required")
@pytest.mark.parametrize("row", u.RUNNABLE_PROFILES, ids=lambda r: r.key)
def test_public_retained_profile_full_metamorphisms(row, sealed_real_matrix):
    assert "PYTEST_XDIST_WORKER" not in os.environ, "U03 native matrix must run serially"
    pilot, selected, seal = sealed_real_matrix[row.key]
    unchanged = (canonical_json(pilot.request), canonical_json(pilot.spec), pilot.source_identity, pilot.prefix)
    assert selected[1].request is pilot.request
    assert u.inverse_spec(selected[1].spec, selected[1].identities) == pilot.spec
    assert selected[1].spec.fingerprint != pilot.spec.fingerprint
    assert selected[2].request != pilot.request
    assert pilot.source_identity and pilot.prefix
    # Seal ALL arms before reading ANY actual output. Parent capture retains
    # full result before run_public performs assertions or normalization.
    assert seal == tuple((canonical_json(a.request), canonical_json(a.spec)) for a in selected)
    baseline = None
    for arm, (name, facade) in zip(selected, u.ARM_SURFACES, strict=True):
        assert arm.name == name
        actual = u.run_public(pilot, arm, facade)
        if baseline is None:
            baseline = actual
        else:
            trace.compare_trace(baseline, actual, row.key + ":" + name)
    assert seal == tuple((canonical_json(a.request), canonical_json(a.spec)) for a in selected)
    assert unchanged == (canonical_json(pilot.request), canonical_json(pilot.spec), pilot.source_identity, pilot.prefix)
