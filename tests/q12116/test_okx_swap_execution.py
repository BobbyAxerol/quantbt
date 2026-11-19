"""Pure source-profile payload witnesses; no account, native, or network calls."""

from dataclasses import FrozenInstanceError, fields, replace
from decimal import Inexact, Rounded, localcontext
import json

import pytest

from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter as Adapter
from quantbt.adapters.venue_execution import (
    VenueAttachedExitV1 as Exit,
    VenueExecutionContextV1,
    VenueOrderMappingV1,
    VenueOrderSpecV1 as Order,
)
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.contracts.profiles import RevisionWindowV1
from tests.q12116.venue_profile_fixtures import context


@pytest.fixture
def ctx():
    return context("okx_swap")


@pytest.fixture
def adapter(ctx):
    return Adapter(ctx)


def test_immutable_adapter_and_exact_contract_quantity(adapter, ctx):
    result = adapter.translate(Order(1, "market", 12, client_id="Parent01"))
    assert type(result) is VenueOrderMappingV1
    assert result.context is ctx
    assert result.route == "/api/v5/trade/order"
    assert result.payload == {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "buy", "ordType": "market", "sz": "12", "reduceOnly": False,
        "clOrdId": "Parent01",
    }
    assert str(ctx.definition.units.multiplier) == "0.1"
    assert result.attached == ()
    assert not hasattr(adapter, "__dict__")
    with pytest.raises(FrozenInstanceError):
        adapter.context = ctx


@pytest.mark.parametrize("tif,post_only,ord_type", (
    ("gtc", False, "limit"), ("ioc", False, "ioc"),
    ("fok", False, "fok"), ("gtc", True, "post_only"),
))
def test_literal_limit_tif_payloads(adapter, tif, post_only, ord_type):
    result = adapter.translate(Order(-1, "limit", 10, limit_ticks=12345,
        tif=tif, post_only=post_only, reduce_only=True))
    assert result.route == "/api/v5/trade/order"
    assert result.payload == {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "sell", "ordType": ord_type, "sz": "10", "px": "1234.5",
        "reduceOnly": True,
    }


def test_fractional_contract_grid_and_multiplier_are_not_base_size(ctx):
    definition = replace(ctx.definition, quantity_step=DecimalQuantumV1("0.125"),
        price_tick=DecimalQuantumV1("0.25"),
        units=replace(ctx.definition.units, multiplier="100"))
    with localcontext() as decimal_context:
        decimal_context.prec = 2
        decimal_context.traps[Inexact] = True
        decimal_context.traps[Rounded] = True
        result = Adapter(replace(ctx, definition=definition)).translate(
            Order(1, "limit", 8, limit_ticks=9))
    assert result.payload == {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "buy", "ordType": "limit", "sz": "1.000", "px": "2.25",
        "reduceOnly": False,
    }
    assert result.to_metadata()["multiplier"] == "100"
    assert result.to_metadata()["quantity_unit"] == "contracts"


def test_usdc_settlement_is_explicit_not_inferred_from_symbol(ctx):
    definition = replace(ctx.definition,
        units=replace(ctx.definition.units, quote_asset="USDC", settlement_asset="USDC"))
    result = Adapter(replace(ctx, definition=definition, venue_symbol="ETH-USDC-SWAP")).translate(
        Order(-1, "market", 3))
    assert result.payload == {
        "instId": "ETH-USDC-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "sell", "ordType": "market", "sz": "3", "reduceOnly": False,
    }
    with pytest.raises(ValueError, match="declared quote"):
        Adapter(replace(ctx, definition=definition))


@pytest.mark.parametrize("order,expected", (
    (Order(-1, "stop_market", 7, trigger_ticks=9000, reduce_only=True, client_id="Algo7"), {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "sell", "ordType": "conditional", "sz": "7", "reduceOnly": True,
        "slTriggerPx": "900.0", "slTriggerPxType": "last", "slOrdPx": "-1",
        "algoClOrdId": "Algo7",
    }),
    (Order(-1, "stop_limit", 7, trigger_ticks=9000, limit_ticks=8990,
        trigger_source="mark", reduce_only=True, client_id="Algo7"), {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "sell", "ordType": "conditional", "sz": "7", "reduceOnly": True,
        "slTriggerPx": "900.0", "slTriggerPxType": "mark", "slOrdPx": "899.0",
        "algoClOrdId": "Algo7",
    }),
    (Order(-1, "take_profit_market", 7, trigger_ticks=12000, trigger_source="index",
        reduce_only=True, client_id="Algo7"), {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "sell", "ordType": "conditional", "sz": "7", "reduceOnly": True,
        "tpTriggerPx": "1200.0", "tpTriggerPxType": "index", "tpOrdPx": "-1",
        "algoClOrdId": "Algo7",
    }),
    (Order(-1, "take_profit_limit", 7, trigger_ticks=12000, limit_ticks=11990,
        reduce_only=True, client_id="Algo7"), {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "sell", "ordType": "conditional", "sz": "7", "reduceOnly": True,
        "tpTriggerPx": "1200.0", "tpTriggerPxType": "last", "tpOrdPx": "1199.0",
        "algoClOrdId": "Algo7",
    }),
))
def test_literal_independent_conditional_payloads(adapter, order, expected):
    result = adapter.translate(order)
    assert result.route == "/api/v5/trade/order-algo"
    assert result.payload == expected
    assert "clOrdId" not in result.payload
    assert "attachAlgoOrds" not in result.payload


@pytest.mark.parametrize("kind,prefix", (("stop_market", "sl"), ("take_profit_market", "tp")))
@pytest.mark.parametrize("source", ("last", "mark", "index"))
def test_independent_sources_remain_distinct(adapter, kind, prefix, source):
    result = adapter.translate(Order(1, kind, 2, trigger_ticks=10001, trigger_source=source))
    assert result.payload[prefix + "TriggerPxType"] == source
    assert result.payload[prefix + "TriggerPx"] == "1000.1"
    assert result.payload[prefix + "OrdPx"] == "-1"
    assert result.payload["reduceOnly"] is False
    assert not any(key.startswith("sl" if prefix == "tp" else "tp") for key in result.payload)


def test_literal_split_tp_plus_sl_payload_and_no_child_client_id(adapter):
    attached = (
        Exit("tp", 11000, -1, lots=4, trigger_source="mark"),
        Exit("sl", 9000, 8990, trigger_source="index"),
        Exit("tp", 12000, 11990, lots=6, trigger_source="mark"),
    )
    result = adapter.translate(Order(1, "limit", 10, limit_ticks=10000, client_id="Parent01"),
        attached=attached)
    assert result.route == "/api/v5/trade/order"
    assert result.attached is attached
    assert result.payload == {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "buy", "ordType": "limit", "sz": "10", "px": "1000.0",
        "reduceOnly": False, "clOrdId": "Parent01",
        "attachAlgoOrds": [
            {"tpOrdKind": "condition", "tpTriggerPx": "1100.0", "tpOrdPx": "-1",
                "tpTriggerPxType": "mark", "sz": "4"},
            {"slTriggerPx": "900.0", "slOrdPx": "899.0", "slTriggerPxType": "index"},
            {"tpOrdKind": "condition", "tpTriggerPx": "1200.0", "tpOrdPx": "1199.0",
                "tpTriggerPxType": "mark", "sz": "6"},
        ],
    }
    for record in result.payload["attachAlgoOrds"]:
        assert "attachAlgoClOrdId" not in record and "clOrdId" not in record
        assert not (any(key.startswith("tp") for key in record)
            and any(key.startswith("sl") for key in record))


def test_literal_single_tp_and_sl_have_no_own_size(adapter):
    result = adapter.translate(Order(-1, "market", 10), attached=(
        Exit("tp", 9000, -1, trigger_source="index"),
        Exit("sl", 11000, -1, trigger_source="mark"),
    ))
    assert result.payload == {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "sell", "ordType": "market", "sz": "10", "reduceOnly": False,
        "attachAlgoOrds": [
            {"tpOrdKind": "condition", "tpTriggerPx": "900.0", "tpOrdPx": "-1",
                "tpTriggerPxType": "index"},
            {"slTriggerPx": "1100.0", "slOrdPx": "-1", "slTriggerPxType": "mark"},
        ],
    }


def test_literal_resting_limit_tp_has_neither_trigger_nor_market_sentinel(adapter):
    result = adapter.translate(Order(1, "market", 10), attached=(Exit("tp", None, 12000, tp_kind="limit"),))
    assert result.payload == {
        "instId": "ETH-USDT-SWAP", "tdMode": "cross", "posSide": "net",
        "side": "buy", "ordType": "market", "sz": "10", "reduceOnly": False,
        "attachAlgoOrds": [{"tpOrdKind": "limit", "tpOrdPx": "1200.0"}],
    }


def test_literal_split_resting_tp_uses_distinct_order_prices(adapter):
    result = adapter.translate(Order(1, "market", 10), attached=(
        Exit("tp", None, 11000, lots=3, tp_kind="limit"),
        Exit("tp", None, 12000, lots=7, tp_kind="limit"),
    ))
    assert result.payload["attachAlgoOrds"] == [
        {"tpOrdKind": "limit", "tpOrdPx": "1100.0", "sz": "3"},
        {"tpOrdKind": "limit", "tpOrdPx": "1200.0", "sz": "7"},
    ]


def test_split_sizes_use_contract_grid_without_multiplier(ctx):
    definition = replace(ctx.definition, quantity_step=DecimalQuantumV1("0.125"))
    result = Adapter(replace(ctx, definition=definition)).translate(Order(1, "market", 8), attached=(
        Exit("tp", 11000, -1, lots=3), Exit("tp", 12000, -1, lots=5),
    ))
    assert result.payload["sz"] == "1.000"
    assert result.payload["attachAlgoOrds"] == [
        {"tpOrdKind": "condition", "tpTriggerPx": "1100.0", "tpOrdPx": "-1",
            "tpTriggerPxType": "last", "sz": "0.375"},
        {"tpOrdKind": "condition", "tpTriggerPx": "1200.0", "tpOrdPx": "-1",
            "tpTriggerPxType": "last", "sz": "0.625"},
    ]


def test_conditional_tp_distinctness_uses_trigger_not_order_price(adapter):
    result = adapter.translate(Order(1, "market", 10), attached=(
        Exit("tp", 11000, 10900, lots=4), Exit("tp", 12000, 10900, lots=6),
    ))
    assert result.payload["attachAlgoOrds"] == [
        {"tpOrdKind": "condition", "tpTriggerPx": "1100.0", "tpOrdPx": "1090.0",
            "tpTriggerPxType": "last", "sz": "4"},
        {"tpOrdKind": "condition", "tpTriggerPx": "1200.0", "tpOrdPx": "1090.0",
            "tpTriggerPxType": "last", "sz": "6"},
    ]


def test_single_sl_without_tp_is_supported(adapter):
    result = adapter.translate(Order(1, "market", 10), attached=(Exit("sl", 9000, -1),))
    assert result.payload["attachAlgoOrds"] == [
        {"slTriggerPx": "900.0", "slOrdPx": "-1", "slTriggerPxType": "last"},
    ]


def test_ten_split_tps_plus_one_sl_is_the_inclusive_bound(adapter):
    attached = tuple(Exit("tp", 11000 + index, -1, lots=1) for index in range(10)) + (
        Exit("sl", 9000, -1),)
    result = adapter.translate(Order(1, "market", 10), attached=attached)
    records = result.payload["attachAlgoOrds"]
    assert len(records) == 11
    assert [record["sz"] for record in records[:-1]] == ["1"] * 10
    assert records[-1] == {"slTriggerPx": "900.0", "slOrdPx": "-1", "slTriggerPxType": "last"}


@pytest.mark.parametrize("lots", ((None, 10), (4, None), (None, None)))
def test_split_tp_missing_sizes_reject(adapter, lots):
    attached = (Exit("tp", 11000, -1, lots=lots[0]), Exit("tp", 12000, -1, lots=lots[1]))
    with pytest.raises(ValueError, match="explicit lots"):
        adapter.translate(Order(1, "market", 10), attached=attached)


@pytest.mark.parametrize("lots", ((4, 5), (4, 7), (10, 10)))
def test_split_runner_and_oversubscription_reject(adapter, lots):
    attached = (Exit("tp", 11000, -1, lots=lots[0]), Exit("tp", 12000, -1, lots=lots[1]))
    with pytest.raises(ValueError, match="equal parent lots"):
        adapter.translate(Order(1, "market", 10), attached=attached)


@pytest.mark.parametrize("tp_kind", ("condition", "limit"))
def test_duplicate_applicable_tp_prices_reject(adapter, tp_kind):
    attached = (
        (Exit("tp", 11000, 10900, lots=4), Exit("tp", 11000, 10950, lots=6))
        if tp_kind == "condition" else
        (Exit("tp", None, 11000, lots=4, tp_kind="limit"),
            Exit("tp", None, 11000, lots=6, tp_kind="limit"))
    )
    with pytest.raises(ValueError, match="distinct applicable prices"):
        adapter.translate(Order(1, "market", 10), attached=attached)


def test_split_mixed_trigger_sources_reject(adapter):
    with pytest.raises(ValueError, match="same trigger source"):
        adapter.translate(Order(1, "market", 10), attached=(
            Exit("tp", 11000, -1, lots=4, trigger_source="last"),
            Exit("tp", 12000, -1, lots=6, trigger_source="mark"),
        ))


def test_split_mixed_tp_kinds_reject(adapter):
    with pytest.raises(ValueError, match="same tp_kind"):
        adapter.translate(Order(1, "market", 10), attached=(
            Exit("tp", 11000, -1, lots=4),
            Exit("tp", None, 12000, lots=6, tp_kind="limit"),
        ))


def test_single_tp_must_not_declare_lots(adapter):
    with pytest.raises(ValueError, match="single attached TP"):
        adapter.translate(Order(1, "market", 10), attached=(Exit("tp", 11000, -1, lots=10),))


@pytest.mark.parametrize("attached", (
    tuple(Exit("tp", 11000 + index, -1, lots=1) for index in range(11)),
    (Exit("sl", 9000, -1), Exit("sl", 8999, -1)),
))
def test_attached_tp_and_sl_count_limits_reject(adapter, attached):
    with pytest.raises(ValueError, match="at most 10 TP and 1 SL"):
        adapter.translate(Order(1, "market", 11), attached=attached)


def test_split_child_minimum_lots_is_enforced(ctx):
    adapter = Adapter(replace(ctx, minimum_lots=2))
    with pytest.raises(ValueError, match="minimum_lots"):
        adapter.translate(Order(1, "market", 10), attached=(
            Exit("tp", 11000, -1, lots=1), Exit("tp", 12000, -1, lots=9),
        ))


@pytest.mark.parametrize("order", (
    Order(1, "limit", 10, limit_ticks=10000, tif="ioc"),
    Order(1, "limit", 10, limit_ticks=10000, tif="fok"),
    Order(1, "limit", 10, limit_ticks=10000, post_only=True),
    Order(1, "market", 10, reduce_only=True),
    Order(1, "limit", 10, limit_ticks=10000, reduce_only=True),
    Order(1, "stop_market", 10, trigger_ticks=10000),
    Order(1, "take_profit_limit", 10, trigger_ticks=11000, limit_ticks=10900),
))
def test_ineligible_attached_parents_reject(adapter, order):
    with pytest.raises(NotImplementedError, match="parent"):
        adapter.translate(order, attached=(Exit("sl", 9000, -1),))


@pytest.mark.parametrize("tif", ("ioc", "fok"))
def test_market_nondefault_tif_cannot_silently_become_market(adapter, tif):
    with pytest.raises(NotImplementedError, match="market orders require default GTC"):
        adapter.translate(Order(1, "market", 10, tif=tif))


@pytest.mark.parametrize("kind", ("stop_market", "stop_limit", "take_profit_market", "take_profit_limit"))
@pytest.mark.parametrize("tif", ("ioc", "fok", "gtd"))
def test_independent_conditional_nondefault_tif_rejects(adapter, ctx, kind, tif):
    order = Order(1, kind, 10, trigger_ticks=10000,
        limit_ticks=9990 if kind.endswith("limit") else None, tif=tif,
        expires_at_ns=ctx.decision_ns + 10**9 if tif == "gtd" else None)
    with pytest.raises(NotImplementedError, match="GTD|default GTC"):
        adapter.translate(order)


@pytest.mark.parametrize("kind", ("market", "limit"))
def test_ordinary_gtd_is_unsupported(adapter, ctx, kind):
    order = Order(1, kind, 10, limit_ticks=10000 if kind == "limit" else None,
        tif="gtd", expires_at_ns=ctx.decision_ns + 10**9)
    with pytest.raises(NotImplementedError, match="GTD"):
        adapter.translate(order)


@pytest.mark.parametrize("kind", ("stop_market", "take_profit_market"))
def test_even_authorized_close_all_is_not_an_okx_payload(ctx, kind):
    order = Order(-1, kind, None, trigger_ticks=10000, close_all=True)
    with pytest.raises(ValueError, match="scope authorization"):
        Adapter(ctx).translate(order)
    with pytest.raises(NotImplementedError, match="Close-All"):
        Adapter(replace(ctx, close_all_authorized=True)).translate(order)


@pytest.mark.parametrize("symbol", ("ETH-USDT", "ETH-USDT-261225", "ETH-USDT-swap"))
def test_non_swap_symbols_reject(ctx, symbol):
    with pytest.raises(NotImplementedError, match="SWAP instrument suffix"):
        Adapter(replace(ctx, venue_symbol=symbol))


@pytest.mark.parametrize("quote", ("USD", "BTC"))
def test_unadmitted_quote_settlement_rejects(ctx, quote):
    units = replace(ctx.definition.units, quote_asset=quote, settlement_asset=quote)
    with pytest.raises(NotImplementedError, match="USDT/USDC"):
        Adapter(replace(ctx, definition=replace(ctx.definition, units=units),
            venue_symbol="ETH-" + quote + "-SWAP"))


@pytest.mark.parametrize("changes", (
    {"quantity_unit": "base"}, {"quantity_unit": "quote"},
    {"payoff": "spot_exchange"}, {"price_domain": "signed"},
    {"price_domain": "nonnegative"}, {"settlement_asset": "ETH"},
))
def test_unsupported_units_payoff_price_domain_and_settlement_reject(ctx, changes):
    units = replace(ctx.definition.units, **changes)
    with pytest.raises(NotImplementedError, match="linear positive-price quote-settled"):
        Adapter(replace(ctx, definition=replace(ctx.definition, units=units)))


def test_inverse_product_is_not_a_linear_swap(ctx):
    units = replace(ctx.definition.units, payoff="inverse", settlement_asset="ETH", fixed_quote_face="100")
    with pytest.raises(NotImplementedError, match="linear positive-price quote-settled"):
        Adapter(replace(ctx, definition=replace(ctx.definition, units=units)))


@pytest.mark.parametrize("changes", ({"position_mode": "hedge"}, {"margin_mode": "isolated"}))
def test_unadmitted_account_modes_reject(ctx, changes):
    with pytest.raises(NotImplementedError, match="net/cross"):
        Adapter(replace(ctx, **changes))


def test_wrong_venue_and_parent_below_minimum_reject(ctx):
    with pytest.raises(ValueError, match="profile does not match"):
        Adapter(context("binance_usdm"))
    with pytest.raises(ValueError, match="minimum_lots"):
        Adapter(replace(ctx, minimum_lots=2)).translate(Order(1, "market", 1))


@pytest.mark.parametrize("record", ("profile", "definition"))
@pytest.mark.parametrize("window", (
    RevisionWindowV1(effective_from_ns=1000 * 10**9 + 1, known_at_ns=0),
    RevisionWindowV1(effective_from_ns=0, known_at_ns=0, effective_to_ns=1000 * 10**9),
    RevisionWindowV1(effective_from_ns=0, known_at_ns=999 * 10**9 + 1),
))
def test_both_vintage_windows_must_permit_the_cutoffs(ctx, record, window):
    value = replace(getattr(ctx, record), window=window)
    with pytest.raises(ValueError, match="effective and knowledge cutoffs"):
        Adapter(replace(ctx, **{record: value}))


@pytest.mark.parametrize("record", ("profile", "definition"))
def test_current_rules_counterfactual_requires_explicit_consent(ctx, record):
    window = RevisionWindowV1(effective_from_ns=0, known_at_ns=ctx.decision_ns + 1,
        basis="current_rules_counterfactual")
    updated = replace(ctx, **{record: replace(getattr(ctx, record), window=window)})
    with pytest.raises(ValueError, match="effective and knowledge cutoffs"):
        Adapter(updated)
    result = Adapter(replace(updated, allow_counterfactual=True)).translate(Order(1, "market", 1))
    assert result.to_metadata()["counterfactual"] is True
    assert result.to_metadata()["venue_execution_equivalence"] is False


def test_future_context_knowledge_requires_counterfactual_consent(ctx):
    with pytest.raises(ValueError, match="future knowledge"):
        replace(ctx, known_at_ns=ctx.decision_ns + 1)


@pytest.mark.parametrize("client_id", ("bad-id", "bad_id", "bad.id", "bad/id", "bad:id", "a b",
    "\N{LATIN SMALL LETTER E WITH ACUTE}", "A" * 33))
@pytest.mark.parametrize("conditional", (False, True))
def test_invalid_client_ids_reject_on_both_routes(adapter, client_id, conditional):
    order = Order(1, "stop_market" if conditional else "market", 1,
        trigger_ticks=10000 if conditional else None, client_id=client_id)
    with pytest.raises(ValueError, match="ASCII alphanumeric"):
        adapter.translate(order)


@pytest.mark.parametrize("client_id", ("a", "A0z9" * 8))
def test_alphanumeric_client_id_inclusive_length_bound(adapter, client_id):
    ordinary = adapter.translate(Order(1, "market", 1, client_id=client_id))
    conditional = adapter.translate(Order(1, "stop_market", 1, trigger_ticks=10000, client_id=client_id))
    assert ordinary.payload["clOrdId"] == client_id
    assert conditional.payload["algoClOrdId"] == client_id


def test_client_id_is_an_exact_string(adapter):
    class ClientIdSubclass(str):
        pass

    with pytest.raises(ValueError, match="ASCII alphanumeric"):
        adapter.translate(Order(1, "market", 1, client_id=ClientIdSubclass("Parent01")))


def test_exact_context_and_order_dtos_only(adapter, ctx):
    class ContextSubclass(VenueExecutionContextV1):
        pass

    class OrderSubclass(Order):
        pass

    with pytest.raises(TypeError, match="exact VenueExecutionContextV1"):
        Adapter({"context": ctx})
    with pytest.raises(TypeError, match="exact VenueExecutionContextV1"):
        Adapter(ContextSubclass(**{field.name: getattr(ctx, field.name) for field in fields(ctx)}))
    for order in ({"side": 1, "kind": "market", "lots": 1}, OrderSubclass(1, "market", 1)):
        with pytest.raises(TypeError, match="exact VenueOrderSpecV1"):
            adapter.translate(order)


def test_exact_attached_tuple_and_child_dtos_only(adapter):
    class TupleSubclass(tuple):
        pass

    class ExitSubclass(Exit):
        pass

    child = Exit("sl", 9000, -1)
    for attached in ([], [child], None, iter((child,)), TupleSubclass((child,)),
            ({"kind": "sl"},), (ExitSubclass("sl", 9000, -1),)):
        with pytest.raises(TypeError, match="exact immutable typed tuple"):
            adapter.translate(Order(1, "market", 10), attached=attached)
    with pytest.raises(TypeError):
        adapter.translate(Order(1, "market", 10), (child,))


@pytest.mark.parametrize("field", ("lots", "limit_ticks", "trigger_ticks"))
@pytest.mark.parametrize("bad_count", (True, 1.0, 0, -1, 2**63))
def test_noninteger_nonpositive_and_overflow_order_counts_reject(field, bad_count):
    values = dict(side=1, kind="stop_limit", lots=1, limit_ticks=10000, trigger_ticks=10001)
    values[field] = bad_count
    with pytest.raises(ValueError):
        Order(**values)


@pytest.mark.parametrize("field", ("lots", "trigger_ticks", "order_ticks"))
@pytest.mark.parametrize("bad_count", (True, 1.0, 0, 2**63))
def test_noninteger_nonpositive_and_overflow_child_counts_reject(field, bad_count):
    values = dict(kind="tp", lots=1, trigger_ticks=11000, order_ticks=10900)
    values[field] = bad_count
    with pytest.raises(ValueError):
        Exit(**values)


@pytest.mark.parametrize("values", (
    {"kind": "sl", "trigger_ticks": 9000, "order_ticks": -1, "lots": 1},
    {"kind": "sl", "trigger_ticks": None, "order_ticks": 9000, "tp_kind": "limit"},
    {"kind": "tp", "trigger_ticks": None, "order_ticks": -1, "tp_kind": "limit"},
    {"kind": "tp", "trigger_ticks": 11000, "order_ticks": 11000, "tp_kind": "limit"},
    {"kind": "tp", "trigger_ticks": None, "order_ticks": 11000, "tp_kind": "condition"},
    {"kind": "tp", "trigger_ticks": None, "order_ticks": 11000, "tp_kind": "limit", "trigger_source": "mark"},
    {"kind": "tp", "trigger_ticks": 11000, "order_ticks": -2},
))
def test_invalid_attached_shapes_cannot_reach_translation(values):
    with pytest.raises(ValueError):
        Exit(**values)


def test_missing_fields_extra_fields_and_combined_sl_tp_are_not_raw_payloads(adapter):
    with pytest.raises(TypeError):
        Order(1, "market")
    with pytest.raises(TypeError):
        Order(1, "market", 1, trailing=True)
    with pytest.raises(ValueError):
        Order(1, "limit", 1)
    with pytest.raises(ValueError):
        Order(1, "market", 1, trigger_ticks=1)
    with pytest.raises(ValueError):
        Order(1, "stop_market", 1, trigger_ticks=1, post_only=True)
    with pytest.raises(TypeError):
        Exit("tp", 11000, -1, sl_trigger_ticks=9000)
    with pytest.raises(TypeError):
        adapter.translate(Order(1, "market", 1), attached=({"tpTriggerPx": "1100", "slTriggerPx": "900"},))


def test_nonboolean_flags_and_unknown_sources_are_not_coerced():
    with pytest.raises(TypeError, match="must be bool"):
        Order(1, "market", 1, reduce_only=1)
    with pytest.raises(ValueError, match="trigger_source"):
        Order(1, "stop_market", 1, trigger_ticks=1, trigger_source="mid")
    with pytest.raises(ValueError, match="trigger_source"):
        Exit("tp", 1, -1, trigger_source="mid")


def test_exact_grid_ingress_cannot_round_off_grid_amounts(ctx):
    with pytest.raises(ValueError, match="OFF_GRID"):
        ctx.definition.quantity_step.count("1.1")
    with pytest.raises(ValueError, match="OFF_GRID"):
        ctx.definition.price_tick.count("1000.05")


def test_explicit_minimum_notional_is_retained_without_affordability_claim(adapter, ctx):
    order = Order(1, "market", 1)
    baseline = adapter.translate(order)
    result = Adapter(replace(ctx, minimum_notional="123.45")).translate(order)
    assert result.payload == baseline.payload
    assert result.fingerprint != baseline.fingerprint
    metadata = result.to_metadata()
    assert metadata["minimum_notional"] == "123.45"
    assert metadata["minimum_notional_admission"] == "requires_actual_execution_price_not_proved_by_translation"
    assert metadata["venue_execution_equivalence"] is False


def test_detached_payload_metadata_and_fingerprints_do_not_claim_activation(adapter, ctx):
    order = Order(1, "market", 10, client_id="Parent01")
    attached = (Exit("tp", 11000, -1), Exit("sl", 9000, -1))
    result = adapter.translate(order, attached=attached)
    original_json, original_fingerprint = result.payload_json, result.fingerprint
    detached = result.payload
    detached["attachAlgoOrds"][0]["tpOrdPx"] = "999"
    metadata = result.to_metadata()
    assert metadata["attached_activation"] == "NOT_QUALIFIED"
    assert metadata["venue_execution_equivalence"] is False
    assert metadata["profile_revision"] == "synthetic-rules-1"
    assert metadata["source_urls"] == ["https://www.okx.com/docs-v5/en/"]
    assert metadata["minimum_lots"] == 1
    assert metadata["minimum_notional"] == "0"
    assert metadata["minimum_notional_admission"] == "requires_actual_execution_price_not_proved_by_translation"
    metadata["payload"]["attachAlgoOrds"].clear()
    metadata["source_urls"].clear()
    assert result.payload_json == original_json
    assert result.fingerprint == original_fingerprint
    assert result.fingerprint == adapter.translate(order, attached=attached).fingerprint
    assert json.loads(result.payload_json) == result.payload
    for profile in (
        replace(ctx.profile, revision="synthetic-rules-2"),
        replace(ctx.profile, source_urls=("https://www.okx.com/docs-v5/en/#synthetic-reference",)),
        replace(ctx.profile, window=replace(ctx.profile.window, effective_from_ns=1)),
    ):
        changed = Adapter(replace(ctx, profile=profile)).translate(order, attached=attached)
        assert changed.payload == result.payload
        assert changed.fingerprint != original_fingerprint


def test_exact_payload_preserves_contracts_beyond_float_precision(adapter):
    result = adapter.translate(Order(1, "market", 2**53 + 1))
    assert result.payload["sz"] == "9007199254740993"


def test_inspection_rechecks_shared_mapping_binding(adapter):
    result = adapter.translate(Order(1, "market", 10))
    altered_payload = result.payload
    altered_payload["sz"] = "1"
    for altered in (
        replace(result, payload_json=json.dumps(altered_payload)),
        replace(result, route="/api/v5/trade/order-algo"),
    ):
        with pytest.raises(ValueError, match="differs from its exact typed inputs"):
            altered.to_metadata()
