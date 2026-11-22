"""Cold binding witnesses only: no native/account/optimizer calls."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
import json
import pickle

import pytest

from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_attached import OKXAttachedRuleV1, VenueAttachedBindingV1
from quantbt.adapters.venue_execution import VenueAttachedExitV1 as Exit, VenueOrderSpecV1 as Order
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.contracts.profiles import RevisionWindowV1
from quantbt.core.financial_replay import (FinancialCurrency, FinancialInstrument,
    FinancialPrice, FinancialReplayRequest)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import ExecutionAlgorithmBundle
from quantbt.core.order_execution import (OrderExecutionBundle, OrderExecutionCommand,
    OrderExecutionInstrument, OrderExecutionProfile, OrderExecutionScheduledCommand)
from tests.q12116.venue_profile_fixtures import context


def binding(*, split=False, activation="full_or_canceled", side=1, kind="limit", attached=None):
    ctx = replace(context("okx_swap"), decision_ns=2, known_at_ns=1)
    tp1, tp2, sl = 1000 + side*100, 1000 + side*200, 1000 - side*100
    children = attached if attached is not None else (
        (Exit("tp", tp1, tp1, lots=2), Exit("tp", tp2, tp2, lots=3), Exit("sl", sl, -1))
        if split else (Exit("tp", tp1, tp1), Exit("sl", sl, -1)))
    mapping = OKXSwapExecutionAdapter(ctx).translate(
        Order(side, kind, 5, limit_ticks=1000 if kind == "limit" else None), attached=children)
    rule = OKXAttachedRuleV1(revision="synthetic-attached-1",
        profile_fingerprint=ctx.profile.fingerprint, window=RevisionWindowV1(0, 0),
        single_activation=activation)
    template = OrderExecutionCommand(command_id=1, order_id=100, task_id=201, revision_id=1,
        action="place", account=0, symbol=0, side=side, style=kind,
        price_ticks=1000 if kind == "limit" else None, tif="gtc", demand_unit="lots",
        demand_count=5, reduce_only=False, post_only=False)
    return VenueAttachedBindingV1.compile(mapping, rule, template=template,
        settlement_currency=0, policy_id=901, profile_revision=1,
        starts_at=2, submit_at=3, deadline_at=90, maximum_actions=32, command_id_base=1000)


def request(b):
    profile = OrderExecutionProfile(revision=1, maximum_orders=64, maximum_reports_per_order=16,
        maximum_commands_per_callback=8, submit_latency_ns=0, cancel_latency_ns=1,
        amend_latency_ns=1, feedback_latency_ns=1)
    instrument = OrderExecutionInstrument(symbol=0, definition_revision=1, kind="position",
        instrument=0, price_quantum="0.1", quantity_quantum="1", minimum_lots=1,
        maximum_lots=100, minimum_quote_notional_count=0)
    orders = OrderExecutionBundle(profile=profile, instruments=(instrument,), started_at=0,
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(b.task,)))
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1"),),
        operations=(), as_of=100, reporting_currency=0, fx=(FinancialPrice(1., 0, 0),),
        instruments=(FinancialInstrument(0, "1", "0.1"),), order_bundle=orders)


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("activation", ["full_fill", "full_or_canceled"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("kind", ["market", "limit"])
def test_exact_supported_native_policy(split, activation, side, kind):
    b = binding(split=split, activation=activation, side=side, kind=kind)
    b.validate_request(request(b))
    p = b.task.policy
    assert p.activation == ("full_fill" if split or activation == "full_fill" else "parent_terminal_with_fill")
    assert p.anchor == "activation_vwap" and p.oco == "fill" and p.source == "last"
    assert asdict(p.stop) == dict(kind="absolute_ticks", numerator=1000-side*100, denominator=1)
    assert p.stop_limit is None and p.stop_expires_at is None
    assert [asdict(t.quantity) for t in p.take_profits] == (
        [dict(kind="fixed_lots", numerator=2, denominator=1), dict(kind="fixed_lots", numerator=3, denominator=1)]
        if split else [dict(kind="share", numerator=1, denominator=1)])
    assert [t.trigger.numerator for t in p.take_profits] == (
        [1000+side*100, 1000+side*200] if split else [1000+side*100])
    assert all(t.trigger == t.limit for t in p.take_profits)


def test_frozen_roundtrip_and_detached_metadata():
    b = binding()
    for c in (deepcopy(b), pickle.loads(pickle.dumps(b))):
        assert c == b and c.fingerprint == b.fingerprint
        c.validate_request(request(c))
    with pytest.raises(FrozenInstanceError): b.settlement_currency = 1
    metadata = b.to_metadata()
    assert json.loads(json.dumps(metadata))["activation"] == "parent_terminal_with_fill"
    assert metadata["venue_execution_equivalence"] is False and metadata["matching_certified"] is False
    metadata["rule"]["revision"] = "changed"
    assert b.rule.revision == "synthetic-attached-1"


@pytest.mark.parametrize("field,value", [
    ("profile_fingerprint", "0"*64), ("window", RevisionWindowV1(3, 0)),
    ("window", RevisionWindowV1(0, 2)), ("window", RevisionWindowV1(0, 0, 2)),
])
def test_rule_profile_and_bitemporal_binding(field, value):
    b = binding()
    with pytest.raises(ValueError): replace(b, rule=replace(b.rule, **{field: value}))


def test_counterfactual_requires_consent_and_is_visible():
    b = binding()
    rule = replace(b.rule, window=RevisionWindowV1(0, 9, basis="current_rules_counterfactual"))
    with pytest.raises(ValueError): replace(b, rule=rule)
    ctx = replace(b.mapping.context, allow_counterfactual=True)
    mapping = OKXSwapExecutionAdapter(ctx).translate(b.mapping.order, attached=b.mapping.attached)
    c = replace(b, mapping=mapping, rule=replace(rule, profile_fingerprint=ctx.profile.fingerprint))
    assert c.to_metadata()["mapping"]["counterfactual"] is True


@pytest.mark.parametrize("field,value", [("source_url", "https://example.org"),
    ("single_activation", "first_fill"), ("single_activation", True), ("profile_fingerprint", "A"*64)])
def test_no_implicit_rule_or_source(field, value):
    with pytest.raises((ValueError, TypeError)): replace(binding().rule, **{field: value})


@pytest.mark.parametrize("children", [
    (Exit("sl", 900, -1),), (Exit("tp", 1100, 1100),),
    (Exit("tp", 1100, -1), Exit("sl", 900, -1)),
    (Exit("tp", None, 1100, tp_kind="limit"), Exit("sl", 900, -1)),
    (Exit("tp", 1100, 1100, trigger_source="mark"), Exit("sl", 900, -1)),
])
def test_unrepresentable_attached_combinations_reject(children):
    with pytest.raises(NotImplementedError): binding(attached=children)


def test_stop_limit_is_not_market_and_sources_are_explicit():
    b = binding(attached=(Exit("tp", 1100, 1095, trigger_source="index"),
        Exit("sl", 900, 890, trigger_source="index")))
    assert b.task.policy.source == "index" and b.task.policy.stop_limit.numerator == 890
    assert b.task.policy.take_profits[0].limit.numerator == 1095


@pytest.mark.parametrize("field,value", [("locus", "client"), ("starts_at", 1)])
def test_task_identity_is_exact(field, value):
    b = binding()
    with pytest.raises(ValueError): replace(b, task=replace(b.task, **{field: value}))


@pytest.mark.parametrize("field,value", [("demand_count", 4), ("side", -1), ("price_ticks", 999)])
def test_parent_template_cannot_drift(field, value):
    b = binding()
    with pytest.raises(ValueError): replace(b, task=replace(b.task,
        template=replace(b.task.template, **{field: value})))


@pytest.mark.parametrize("field,value", [("quantity_quantum", "0.1"), ("price_quantum", "1"),
    ("minimum_lots", 2), ("minimum_quote_notional_count", 1), ("symbol", 1)])
def test_native_grid_minimum_symbol_mismatch(field, value):
    b = binding(); r = request(b)
    changed = replace(r.order_bundle.instruments[0], **{field: value})
    if field == "symbol":
        # Preserve structurally valid request to reach the binding's symbol guard.
        object.__setattr__(r.order_bundle, "instruments", (changed,))
    else: r = replace(r, order_bundle=replace(r.order_bundle, instruments=(changed,)))
    with pytest.raises(ValueError): b.validate_request(r)


@pytest.mark.parametrize("field,value", [("multiplier", "1"), ("quantity_quantum", "0.1"),
    ("settlement", 1), ("product", "inverse"), ("price_domain", "signed")])
def test_native_financial_instrument_mismatch(field, value):
    b = binding(); r = request(b)
    with pytest.raises(ValueError): b.validate_request(replace(r,
        instruments=(replace(r.instruments[0], **{field: value}),)))


@pytest.mark.parametrize("field,value", [("accounts", (1,)), ("accounts", (0, 1)),
    ("as_of", 3), ("opening_positions", ((0, 0, 1, 100., 0),))])
def test_request_account_window_opening_ownership(field, value):
    b = binding()
    with pytest.raises((ValueError, NotImplementedError)): b.validate_request(replace(request(b), **{field: value}))


def test_only_parent_cancel_after_submit_is_admitted():
    b = binding(); r = request(b)
    row = OrderExecutionScheduledCommand(event_id=5, source_id=2, source_sequence=1,
        economic_at=10, available_at=10, received_at=11,
        command=OrderExecutionCommand(command_id=9000, action="cancel", order_id=100))
    b.validate_request(replace(r, order_bundle=replace(r.order_bundle, scheduled_commands=(row,))))
    for bad in (replace(row, economic_at=1), replace(row, command=replace(row.command, order_id=101))):
        with pytest.raises(NotImplementedError): b.validate_request(replace(r,
            order_bundle=replace(r.order_bundle, scheduled_commands=(bad,))))


def test_exact_task_and_revision_reject_foreign_request():
    b = binding(); r = request(b)
    for task in (replace(b.task, policy_id=902), replace(b.task, profile_revision=2)):
        with pytest.raises(ValueError): b.validate_request(replace(r, order_bundle=replace(r.order_bundle,
            algorithm_bundle=replace(r.order_bundle.algorithm_bundle, tasks=(task,)))))
    wrong_profile = replace(r.order_bundle.profile, revision=2)
    with pytest.raises(ValueError): b.validate_request(replace(r,
        order_bundle=replace(r.order_bundle, profile=wrong_profile)))


def test_tampered_frozen_binding_is_rechecked_before_use():
    b = binding(); object.__setattr__(b.task, "locus", "client")
    with pytest.raises(ValueError): b.validate_request(request(b))


@pytest.mark.parametrize("field,value", [("source_url", "https://example.org"),
    ("single_activation", "unrecognized")])
@pytest.mark.parametrize("method", ["validate_request", "to_metadata"])
def test_tampered_rule_revalidated_before_execution_or_metadata(field, value, method):
    b = binding(); r = request(b)
    object.__setattr__(b.rule, field, value)
    with pytest.raises(ValueError):
        getattr(b, method)(r) if method == "validate_request" else getattr(b, method)()


@pytest.mark.parametrize("side", [-1, 1])
def test_static_target_order_and_stop_limit_geometry(side):
    tp1, tp2, sl = 1000+side*100, 1000+side*200, 1000-side*100
    with pytest.raises(ValueError, match="TP trigger order"):
        binding(side=side, attached=(Exit("tp", tp2, tp2, lots=2),
            Exit("tp", tp1, tp1, lots=3), Exit("sl", sl, -1)))
    with pytest.raises(ValueError, match="stop-limit direction"):
        binding(side=side, attached=(Exit("tp", tp1, tp1), Exit("sl", sl, sl+side)))
    with pytest.raises(ValueError, match="profit side"):
        binding(side=side, attached=(Exit("tp", sl-side, sl-side), Exit("sl", sl, -1)))


def test_transport_remains_existing_component_schema():
    b = binding(); r = request(b)
    envelope = FinancialExecutionRequestV1(financial=r)
    b.validate_request(envelope)
    assert envelope.financial is r and "venue_binding" not in asdict(envelope)
