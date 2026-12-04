"""Synthetic source/pure witnesses; no exchange or account execution."""

from dataclasses import FrozenInstanceError, fields, replace
from decimal import Decimal, localcontext

import pytest

from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
from quantbt.adapters.venue_execution import (
    VenueAttachedExitV1,
    VenueExecutionContextV1,
    VenueOrderMappingV1,
    VenueOrderSpecV1,
)
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.contracts.profiles import RevisionWindowV1
from tests.q12116.venue_profile_fixtures import context


@pytest.mark.parametrize(("spec", "route", "expected"), [
    (
        dict(side=1, kind="market", lots=25),
        "/fapi/v1/order",
        {"symbol": "ETHUSDT", "side": "BUY", "type": "MARKET", "quantity": "0.025"},
    ),
    (
        dict(side=-1, kind="limit", lots=25, limit_ticks=20001),
        "/fapi/v1/order",
        {"symbol": "ETHUSDT", "side": "SELL", "type": "LIMIT", "quantity": "0.025",
         "price": "2000.1", "timeInForce": "GTC"},
    ),
    (
        dict(side=-1, kind="stop_market", lots=25, trigger_ticks=19001),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "SELL", "type": "STOP_MARKET", "quantity": "0.025",
         "algoType": "CONDITIONAL", "triggerPrice": "1900.1", "workingType": "CONTRACT_PRICE"},
    ),
    (
        dict(side=1, kind="stop_market", lots=25, trigger_ticks=19001, trigger_source="mark"),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "BUY", "type": "STOP_MARKET", "quantity": "0.025",
         "algoType": "CONDITIONAL", "triggerPrice": "1900.1", "workingType": "MARK_PRICE"},
    ),
    (
        dict(side=-1, kind="stop_limit", lots=25, limit_ticks=18999, trigger_ticks=19001),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "SELL", "type": "STOP", "quantity": "0.025",
         "price": "1899.9", "timeInForce": "GTC", "algoType": "CONDITIONAL",
         "triggerPrice": "1900.1", "workingType": "CONTRACT_PRICE"},
    ),
    (
        dict(side=1, kind="stop_limit", lots=25, limit_ticks=18999, trigger_ticks=19001,
             trigger_source="mark"),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "BUY", "type": "STOP", "quantity": "0.025",
         "price": "1899.9", "timeInForce": "GTC", "algoType": "CONDITIONAL",
         "triggerPrice": "1900.1", "workingType": "MARK_PRICE"},
    ),
    (
        dict(side=-1, kind="take_profit_market", lots=25, trigger_ticks=21001),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "SELL", "type": "TAKE_PROFIT_MARKET", "quantity": "0.025",
         "algoType": "CONDITIONAL", "triggerPrice": "2100.1", "workingType": "CONTRACT_PRICE"},
    ),
    (
        dict(side=1, kind="take_profit_market", lots=25, trigger_ticks=21001, trigger_source="mark"),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "BUY", "type": "TAKE_PROFIT_MARKET", "quantity": "0.025",
         "algoType": "CONDITIONAL", "triggerPrice": "2100.1", "workingType": "MARK_PRICE"},
    ),
    (
        dict(side=-1, kind="take_profit_limit", lots=25, limit_ticks=21002, trigger_ticks=21001),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "SELL", "type": "TAKE_PROFIT", "quantity": "0.025",
         "price": "2100.2", "timeInForce": "GTC", "algoType": "CONDITIONAL",
         "triggerPrice": "2100.1", "workingType": "CONTRACT_PRICE"},
    ),
    (
        dict(side=1, kind="take_profit_limit", lots=25, limit_ticks=21002, trigger_ticks=21001,
             trigger_source="mark"),
        "/fapi/v1/algoOrder",
        {"symbol": "ETHUSDT", "side": "BUY", "type": "TAKE_PROFIT", "quantity": "0.025",
         "price": "2100.2", "timeInForce": "GTC", "algoType": "CONDITIONAL",
         "triggerPrice": "2100.1", "workingType": "MARK_PRICE"},
    ),
])
def test_exact_order_routes_and_predicates(spec, route, expected):
    ctx = context()
    order = VenueOrderSpecV1(**spec)
    result = BinanceUsdMExecutionAdapter(ctx).translate(order)
    assert type(result) is VenueOrderMappingV1
    assert result.context is ctx and result.order is order
    assert result.route == route
    assert result.payload == expected
    assert result.attached == ()


@pytest.mark.parametrize(("kind", "venue_type", "route"), [
    ("limit", "LIMIT", "/fapi/v1/order"),
    ("stop_limit", "STOP", "/fapi/v1/algoOrder"),
    ("take_profit_limit", "TAKE_PROFIT", "/fapi/v1/algoOrder"),
])
@pytest.mark.parametrize(("tif", "wire_tif"), [("gtc", "GTC"), ("ioc", "IOC"), ("fok", "FOK")])
def test_limit_time_in_force(kind, venue_type, route, tif, wire_tif):
    order = VenueOrderSpecV1(1, kind, 25, limit_ticks=20001,
        trigger_ticks=None if kind == "limit" else 20002, tif=tif)
    result = BinanceUsdMExecutionAdapter(context()).translate(order)
    expected = {"symbol": "ETHUSDT", "side": "BUY", "type": venue_type,
        "quantity": "0.025", "price": "2000.1", "timeInForce": wire_tif}
    if kind != "limit":
        expected.update(algoType="CONDITIONAL", triggerPrice="2000.2", workingType="CONTRACT_PRICE")
    assert result.route == route
    assert result.payload == expected


def test_post_only_is_explicit_gtx_not_gtc():
    result = BinanceUsdMExecutionAdapter(context()).translate(
        VenueOrderSpecV1(-1, "limit", 25, limit_ticks=20001, post_only=True))
    assert result.route == "/fapi/v1/order"
    assert result.payload == {"symbol": "ETHUSDT", "side": "SELL", "type": "LIMIT",
        "quantity": "0.025", "price": "2000.1", "timeInForce": "GTX"}


@pytest.mark.parametrize(("spec", "expected"), [
    (
        dict(side=-1, kind="market", lots=25, reduce_only=True, client_id=".A:/az09_-"),
        {"symbol": "ETHUSDT", "side": "SELL", "type": "MARKET", "quantity": "0.025",
         "reduceOnly": "true", "newClientOrderId": ".A:/az09_-"},
    ),
    (
        dict(side=-1, kind="stop_market", lots=25, trigger_ticks=19001,
             reduce_only=True, client_id=".A:/az09_-"),
        {"symbol": "ETHUSDT", "side": "SELL", "type": "STOP_MARKET", "quantity": "0.025",
         "algoType": "CONDITIONAL", "triggerPrice": "1900.1", "workingType": "CONTRACT_PRICE",
         "reduceOnly": "true", "clientAlgoId": ".A:/az09_-"},
    ),
])
def test_fixed_quantity_reduce_only_and_route_specific_client_id(spec, expected):
    assert BinanceUsdMExecutionAdapter(context()).translate(VenueOrderSpecV1(**spec)).payload == expected


@pytest.mark.parametrize(("kind", "venue_type"), [
    ("stop_market", "STOP_MARKET"), ("take_profit_market", "TAKE_PROFIT_MARKET"),
])
@pytest.mark.parametrize(("source", "working_type"), [("last", "CONTRACT_PRICE"), ("mark", "MARK_PRICE")])
def test_close_all_requires_account_scope_and_never_infers_quantity(kind, venue_type, source, working_type):
    order = VenueOrderSpecV1(-1, kind, None, trigger_ticks=19001, close_all=True,
        trigger_source=source, client_id="close-all")
    with pytest.raises(ValueError, match="authorization"):
        BinanceUsdMExecutionAdapter(context()).translate(order)
    ctx = context(close_all_authorized=True, minimum_lots=100)
    result = BinanceUsdMExecutionAdapter(ctx).translate(order)
    assert result.route == "/fapi/v1/algoOrder"
    assert result.payload == {"symbol": "ETHUSDT", "side": "SELL", "type": venue_type,
        "algoType": "CONDITIONAL", "triggerPrice": "1900.1", "workingType": working_type,
        "closePosition": "true", "clientAlgoId": "close-all"}
    assert "quantity" not in result.payload and "reduceOnly" not in result.payload


@pytest.mark.parametrize(("kind", "venue_type"), [
    ("limit", "LIMIT"), ("stop_limit", "STOP"), ("take_profit_limit", "TAKE_PROFIT"),
])
def test_gtd_is_exact_milliseconds_on_all_limit_routes(kind, venue_type):
    order = VenueOrderSpecV1(1, kind, 25, limit_ticks=20001,
        trigger_ticks=None if kind == "limit" else 20002, tif="gtd", expires_at_ns=1601_000_000_000)
    result = BinanceUsdMExecutionAdapter(context()).translate(order)
    expected = {"symbol": "ETHUSDT", "side": "BUY", "type": venue_type,
        "quantity": "0.025", "price": "2000.1", "timeInForce": "GTD", "goodTillDate": 1601000}
    if kind != "limit":
        expected.update(algoType="CONDITIONAL", triggerPrice="2000.2", workingType="CONTRACT_PRICE")
    assert result.route == ("/fapi/v1/order" if kind == "limit" else "/fapi/v1/algoOrder")
    assert result.payload == expected
    assert type(result.payload["goodTillDate"]) is int


@pytest.mark.parametrize("expiry", [999_000_000_000, 1000_000_000_000, 1599_000_000_000,
    1600_000_000_000, 1600_000_000_001, 1600_999_999_999, 1601_000_000_001])
@pytest.mark.parametrize("kind", ["limit", "stop_limit", "take_profit_limit"])
def test_gtd_rejects_early_or_nonwhole_second_expiry(kind, expiry):
    order = VenueOrderSpecV1(1, kind, 25, limit_ticks=20001,
        trigger_ticks=None if kind == "limit" else 20002, tif="gtd", expires_at_ns=expiry)
    with pytest.raises(ValueError, match="GTD"):
        BinanceUsdMExecutionAdapter(context()).translate(order)


def test_gtd_uses_exact_decision_nanoseconds_without_truncation():
    ctx = context(decision_ns=1000_500_000_000)
    adapter = BinanceUsdMExecutionAdapter(ctx)
    with pytest.raises(ValueError, match="600 seconds"):
        adapter.translate(VenueOrderSpecV1(1, "limit", 25, limit_ticks=20001,
            tif="gtd", expires_at_ns=1600_000_000_000))
    assert adapter.translate(VenueOrderSpecV1(1, "limit", 25, limit_ticks=20001,
        tif="gtd", expires_at_ns=1601_000_000_000)).payload["goodTillDate"] == 1601000


@pytest.mark.parametrize("expiry_ms", [253402300799000, 253402300800000])
def test_gtd_documented_maximum_also_exceeds_shared_int64_ns_range(expiry_ms):
    with pytest.raises(ValueError, match="TIMESTAMP_OVERFLOW"):
        VenueOrderSpecV1(1, "limit", 25, limit_ticks=20001,
            tif="gtd", expires_at_ns=expiry_ms * 1_000_000)


def test_gtd_keeps_largest_whole_second_shared_timestamp_exact():
    result = BinanceUsdMExecutionAdapter(context()).translate(VenueOrderSpecV1(
        1, "limit", 25, limit_ticks=20001, tif="gtd", expires_at_ns=9223372036000000000))
    assert result.payload["goodTillDate"] == 9223372036000


@pytest.mark.parametrize("kind", ["market", "stop_market", "take_profit_market"])
@pytest.mark.parametrize("tif", ["ioc", "fok", "gtd"])
def test_market_kinds_reject_nondefault_time_in_force(kind, tif):
    order = VenueOrderSpecV1(1, kind, 25, trigger_ticks=None if kind == "market" else 19001,
        tif=tif, expires_at_ns=1601_000_000_000 if tif == "gtd" else None)
    with pytest.raises(NotImplementedError, match="default GTC"):
        BinanceUsdMExecutionAdapter(context()).translate(order)


@pytest.mark.parametrize("kind", ["stop_market", "take_profit_market"])
@pytest.mark.parametrize("tif", ["ioc", "fok", "gtd"])
def test_authorized_close_all_still_rejects_nondefault_time_in_force(kind, tif):
    order = VenueOrderSpecV1(-1, kind, None, trigger_ticks=19001, close_all=True,
        tif=tif, expires_at_ns=1601_000_000_000 if tif == "gtd" else None)
    with pytest.raises(NotImplementedError, match="default GTC"):
        BinanceUsdMExecutionAdapter(context(close_all_authorized=True)).translate(order)


@pytest.mark.parametrize("kind", ["stop_market", "stop_limit", "take_profit_market", "take_profit_limit"])
def test_index_trigger_is_not_substituted(kind):
    order = VenueOrderSpecV1(1, kind, 25, trigger_ticks=19001,
        limit_ticks=19002 if kind.endswith("limit") else None, trigger_source="index")
    with pytest.raises(NotImplementedError, match="index"):
        BinanceUsdMExecutionAdapter(context()).translate(order)


@pytest.mark.parametrize("client_id", ["x" * 37, "bad id", "a+b", "a@b", "a\\b", "a?b", "\u00e9"])
@pytest.mark.parametrize("kind", ["market", "stop_market"])
def test_client_id_rejects_wrong_alphabet_and_length(kind, client_id):
    order = VenueOrderSpecV1(1, kind, 25, trigger_ticks=None if kind == "market" else 19001,
        client_id=client_id)
    with pytest.raises(ValueError, match="client_id"):
        BinanceUsdMExecutionAdapter(context()).translate(order)


@pytest.mark.parametrize("client_id", ["x", "X" * 36, ".A:/az09_-"])
@pytest.mark.parametrize(("kind", "field"), [("market", "newClientOrderId"), ("stop_market", "clientAlgoId")])
def test_client_id_boundary_and_all_permitted_punctuation(kind, field, client_id):
    order = VenueOrderSpecV1(1, kind, 25, trigger_ticks=None if kind == "market" else 19001,
        client_id=client_id)
    result = BinanceUsdMExecutionAdapter(context()).translate(order)
    assert result.payload[field] == client_id


@pytest.mark.parametrize("client_id", ["", "bad\n", " leading", "trailing ", 1, True])
def test_client_id_invalid_identity_is_rejected_by_shared_dto(client_id):
    with pytest.raises(ValueError):
        VenueOrderSpecV1(1, "market", 25, client_id=client_id)


@pytest.mark.parametrize("asset", ["USDT", "USDC"])
def test_explicit_supported_settlement_is_not_inferred_from_ticker(asset):
    ctx = context(venue_symbol="EXPLICIT-SYMBOL")
    definition = replace(ctx.definition, units=replace(ctx.definition.units,
        quote_asset=asset, settlement_asset=asset))
    result = BinanceUsdMExecutionAdapter(replace(ctx, definition=definition)).translate(
        VenueOrderSpecV1(1, "market", 25))
    assert result.payload == {"symbol": "EXPLICIT-SYMBOL", "side": "BUY", "type": "MARKET", "quantity": "0.025"}


@pytest.mark.parametrize("overrides", [
    dict(multiplier="0.1"), dict(multiplier="2"),
    dict(quote_asset="USD", settlement_asset="USD"),
    dict(quote_asset="usdt", settlement_asset="usdt"),
    dict(settlement_asset="USDC"), dict(quantity_unit="contracts"), dict(quantity_unit="quote"),
    dict(payoff="spot_exchange"), dict(price_domain="signed"), dict(price_domain="nonnegative"),
    dict(payoff="inverse", quantity_unit="contracts", settlement_asset="ETH", fixed_quote_face="100"),
])
def test_unsupported_units_product_multiplier_or_settlement_reject(overrides):
    ctx = context()
    definition = replace(ctx.definition, units=replace(ctx.definition.units, **overrides))
    with pytest.raises(NotImplementedError):
        BinanceUsdMExecutionAdapter(replace(ctx, definition=definition))


@pytest.mark.parametrize("overrides", [dict(position_mode="hedge"), dict(margin_mode="isolated")])
def test_configured_account_mode_guard_is_preserved(overrides):
    with pytest.raises(NotImplementedError, match="net/cross"):
        BinanceUsdMExecutionAdapter(context(**overrides))


def test_wrong_venue_rejects_before_lowering():
    with pytest.raises(ValueError, match="venue profile"):
        BinanceUsdMExecutionAdapter(context("okx_swap"))


@pytest.mark.parametrize("target", ["profile", "definition"])
@pytest.mark.parametrize("window", [
    RevisionWindowV1(effective_from_ns=1001_000_000_000, known_at_ns=0),
    RevisionWindowV1(effective_from_ns=0, effective_to_ns=1000_000_000_000, known_at_ns=0),
    RevisionWindowV1(effective_from_ns=0, known_at_ns=1000_000_000_000),
    RevisionWindowV1(effective_from_ns=0, known_at_ns=0, basis="current_rules_counterfactual"),
])
def test_both_revision_windows_enforce_effective_knowledge_and_consent(target, window):
    ctx = context()
    ctx = replace(ctx, **{target: replace(getattr(ctx, target), window=window)})
    with pytest.raises(ValueError, match="cutoffs"):
        BinanceUsdMExecutionAdapter(ctx)


def test_explicit_current_rules_counterfactual_consent_is_retained():
    ctx = context(allow_counterfactual=True)
    window = RevisionWindowV1(effective_from_ns=0, known_at_ns=2000_000_000_000,
        basis="current_rules_counterfactual")
    ctx = replace(ctx, profile=replace(ctx.profile, window=window),
        definition=replace(ctx.definition, window=window))
    result = BinanceUsdMExecutionAdapter(ctx).translate(VenueOrderSpecV1(1, "market", 25))
    assert result.to_metadata()["counterfactual"] is True
    assert result.to_metadata()["profile_basis"] == "current_rules_counterfactual"


def test_minimum_lots_and_exact_custom_grids_are_not_venue_defaults():
    ctx = context(minimum_lots=3)
    definition = replace(ctx.definition, quantity_step=DecimalQuantumV1("0.00025"),
        price_tick=DecimalQuantumV1("0.05"))
    adapter = BinanceUsdMExecutionAdapter(replace(ctx, definition=definition))
    with pytest.raises(ValueError, match="minimum_lots"):
        adapter.translate(VenueOrderSpecV1(1, "market", 2))
    result = adapter.translate(VenueOrderSpecV1(1, "limit", 3, limit_ticks=40003))
    assert result.payload == {"symbol": "ETHUSDT", "side": "BUY", "type": "LIMIT",
        "quantity": "0.00075", "price": "2000.15", "timeInForce": "GTC"}


@pytest.mark.parametrize("minimum", [True, False, 1.0, "1", 0, -1, 2**63])
def test_declared_minimum_is_a_positive_integer_count(minimum):
    with pytest.raises(ValueError):
        context(minimum_lots=minimum)


def test_maximum_int64_lots_keep_exact_quantity_string():
    result = BinanceUsdMExecutionAdapter(context()).translate(VenueOrderSpecV1(1, "market", 2**63 - 1))
    assert result.payload == {"symbol": "ETHUSDT", "side": "BUY", "type": "MARKET",
        "quantity": "9223372036854775.807"}


@pytest.mark.parametrize("grid", ["quantity_step", "price_tick"])
def test_grid_amount_overflow_rejects_without_rounding_or_clamping(grid):
    ctx = context()
    ctx = replace(ctx, definition=replace(ctx.definition, **{grid: DecimalQuantumV1("1e38")}))
    with pytest.raises(ValueError, match="NUMERIC_OVERFLOW"):
        BinanceUsdMExecutionAdapter(ctx).translate(VenueOrderSpecV1(1, "limit", 2, limit_ticks=2))


def test_payload_quantities_do_not_round_through_float_or_decimal_context():
    ctx = context()
    ctx = replace(ctx, definition=replace(ctx.definition,
        quantity_step=DecimalQuantumV1("0.000000000000000001"),
        price_tick=DecimalQuantumV1("0.000000000000000001")))
    with localcontext() as decimal_context:
        decimal_context.prec = 3
        result = BinanceUsdMExecutionAdapter(ctx).translate(VenueOrderSpecV1(1, "limit",
            9007199254740993, limit_ticks=9007199254740995))
    assert result.payload == {"symbol": "ETHUSDT", "side": "BUY", "type": "LIMIT",
        "quantity": "0.009007199254740993", "price": "0.009007199254740995", "timeInForce": "GTC"}


@pytest.mark.parametrize("field", ["lots", "limit_ticks", "trigger_ticks"])
@pytest.mark.parametrize("value", [True, False, 1.0, "1", Decimal("1"), 0, -1, 2**63])
def test_noninteger_nonpositive_or_overflow_counts_reject(field, value):
    spec = dict(side=1, kind="stop_limit", lots=25, limit_ticks=20001, trigger_ticks=19001)
    spec[field] = value
    with pytest.raises(ValueError):
        BinanceUsdMExecutionAdapter(context()).translate(VenueOrderSpecV1(**spec))


@pytest.mark.parametrize("side", [True, False, 1.0, "1", 0, 2, 2**63])
def test_side_requires_signed_integer_direction(side):
    with pytest.raises(ValueError):
        VenueOrderSpecV1(side, "market", 25)


@pytest.mark.parametrize("flag", ["reduce_only", "post_only", "close_all"])
@pytest.mark.parametrize("value", [0, 1, "true", None])
def test_order_flags_require_real_booleans(flag, value):
    with pytest.raises(TypeError, match="must be bool"):
        VenueOrderSpecV1(1, "limit", 25, limit_ticks=20001, **{flag: value})


@pytest.mark.parametrize("flag", ["allow_counterfactual", "close_all_authorized"])
@pytest.mark.parametrize("value", [0, 1, "true", None])
def test_context_authorizations_require_real_booleans(flag, value):
    with pytest.raises(TypeError, match="must be bool"):
        context(**{flag: value})


@pytest.mark.parametrize("overrides", [
    dict(lots=None), dict(lots=25, close_all=True),
    dict(kind="market", lots=None, close_all=True, trigger_ticks=None),
    dict(kind="limit", lots=None, close_all=True, limit_ticks=19002, trigger_ticks=None),
    dict(kind="stop_limit", lots=None, close_all=True, limit_ticks=19002),
    dict(kind="take_profit_limit", lots=None, close_all=True, limit_ticks=19002),
    dict(lots=None, close_all=True, reduce_only=True),
    dict(lots=None, close_all=True, post_only=True),
])
def test_close_all_forbidden_quantity_kind_and_flags(overrides):
    spec = dict(side=-1, kind="stop_market", lots=25, trigger_ticks=19001)
    spec.update(overrides)
    with pytest.raises(ValueError):
        VenueOrderSpecV1(**spec)


@pytest.mark.parametrize("overrides", [
    dict(kind="limit"), dict(limit_ticks=100),
    dict(kind="stop_market"), dict(trigger_ticks=100),
    dict(kind="trailing_stop_market"), dict(tif="day"), dict(trigger_source="mark"),
    dict(tif="gtd"), dict(expires_at_ns=1601_000_000_000),
])
def test_exact_order_shape_and_supported_enums(overrides):
    spec = dict(side=1, kind="market", lots=25)
    spec.update(overrides)
    with pytest.raises(ValueError):
        VenueOrderSpecV1(**spec)


@pytest.mark.parametrize(("kind", "tif"), [
    (kind, tif)
    for kind in ("market", "limit", "stop_market", "stop_limit", "take_profit_market", "take_profit_limit")
    for tif in ("gtc", "ioc", "fok", "gtd")
    if (kind, tif) != ("limit", "gtc")
])
def test_post_only_never_weakens_other_order_semantics(kind, tif):
    with pytest.raises(ValueError, match="post-only"):
        VenueOrderSpecV1(1, kind, 25,
            limit_ticks=20001 if kind.endswith("limit") else None,
            trigger_ticks=None if kind in {"market", "limit"} else 19001,
            tif=tif, expires_at_ns=1601_000_000_000 if tif == "gtd" else None, post_only=True)


@pytest.mark.parametrize("field", ["priceProtect", "priceMatch", "trailing", "selfTradePreventionMode", "leverage"])
def test_undeclared_venue_fields_cannot_be_smuggled_into_dto(field):
    with pytest.raises(TypeError):
        VenueOrderSpecV1(1, "market", 25, **{field: True})


def test_exact_dtos_and_immutable_attached_tuple_are_required():
    ctx = context()
    adapter = BinanceUsdMExecutionAdapter(ctx)
    order = VenueOrderSpecV1(1, "market", 25)
    with pytest.raises(TypeError):
        VenueOrderSpecV1(side=1, kind="market")
    with pytest.raises(TypeError, match="exact VenueExecutionContextV1"):
        BinanceUsdMExecutionAdapter({"profile": ctx.profile})

    class DerivedContext(VenueExecutionContextV1):
        pass

    derived_context = DerivedContext(**{field.name: getattr(ctx, field.name) for field in fields(ctx)})
    with pytest.raises(TypeError, match="exact VenueExecutionContextV1"):
        BinanceUsdMExecutionAdapter(derived_context)

    class DerivedOrder(VenueOrderSpecV1):
        pass

    for invalid in ({"side": 1, "kind": "market", "lots": 25}, object(), DerivedOrder(1, "market", 25)):
        with pytest.raises(TypeError, match="exact VenueOrderSpecV1"):
            adapter.translate(invalid)

    class DerivedTuple(tuple):
        pass

    class DerivedExit(VenueAttachedExitV1):
        pass

    for invalid in ([], None, DerivedTuple(), (object(),), (DerivedExit("sl", 19001, -1),)):
        with pytest.raises(TypeError, match="exact immutable typed tuple"):
            adapter.translate(order, attached=invalid)
    child = VenueAttachedExitV1("sl", 19001, -1)
    with pytest.raises(NotImplementedError, match="attached"):
        adapter.translate(order, attached=(child,))
    with pytest.raises(TypeError):
        adapter.translate(order, ())


def test_adapter_mapping_and_inspection_are_immutable_and_unsigned():
    ctx = context()
    adapter = BinanceUsdMExecutionAdapter(ctx)
    order = VenueOrderSpecV1(1, "market", 25)
    result = adapter.translate(order)
    with pytest.raises(FrozenInstanceError):
        adapter.context = context(close_all_authorized=True)
    with pytest.raises(FrozenInstanceError):
        result.route = "/fapi/v1/algoOrder"
    original = result.fingerprint
    result.payload["quantity"] = "999"
    metadata = result.to_metadata()
    metadata["payload"]["quantity"] = "999"
    metadata["source_urls"].append("https://invalid.example/")
    assert result.fingerprint == original == adapter.translate(order).fingerprint
    assert result.payload == {"symbol": "ETHUSDT", "side": "BUY", "type": "MARKET", "quantity": "0.025"}
    assert result.payload_json == '{"quantity":"0.025","side":"BUY","symbol":"ETHUSDT","type":"MARKET"}'
    assert result.to_metadata()["source_urls"] == list(ctx.profile.source_urls)
    assert result.to_metadata()["venue_execution_equivalence"] is False
    assert result.to_metadata()["attached_activation"] == "not_applicable"
    assert not {"timestamp", "signature", "apiKey", "recvWindow", "account_id"} & result.payload.keys()
