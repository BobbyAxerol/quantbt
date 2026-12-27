"""Venue direction at placement is separate from triggering a working stop."""
from dataclasses import replace

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_conditional_placement import VenuePlacementReferenceV1
from quantbt.adapters.venue_execution import VenueOrderSpecV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.core.orders import OrderCommand, OrderSide, OrderType
from quantbt.core.schema import ExecutionConfig
from tests.q12116.venue_profile_fixtures import context, execution_config, execution_index


def reference(ctx, *, source="last", ticks=100, **overrides):
    values = dict(venue_symbol=ctx.venue_symbol, definition_sha256=ctx.definition.fingerprint,
                  event_id="price-21", source=source, price_ticks=ticks,
                  economic_at_ns=ctx.known_at_ns - 3, available_at_ns=ctx.known_at_ns - 2,
                  received_at_ns=ctx.known_at_ns - 1, maximum_age_ns=2 * 10**9)
    return VenuePlacementReferenceV1(**(values | overrides))


@pytest.mark.parametrize(("source", "codes"), [
    ("last", (51277, 51278, 51279, 51280)),
    ("mark", (51300, 51302, 51303, 51304)),
    ("index", (51305, 51306, 51307, 51308)),
])
def test_okx_checks_the_configured_source_and_symmetrical_direction(source, codes):
    ctx = context("okx_swap")
    adapter = OKXSwapExecutionAdapter(ctx)
    quote = reference(ctx, source=source)
    rows = [(1, "take_profit_market", 101), (1, "stop_market", 99),
            (-1, "take_profit_market", 99), (-1, "stop_market", 101)]
    for (side, kind, wrong), expected_code in zip(rows, codes, strict=True):
        crossed = VenueOrderSpecV1(side, kind, 1, trigger_ticks=wrong, trigger_source=source)
        with pytest.raises(ContractError) as error:
            adapter.translate(crossed, placement_reference=quote)
        assert error.value.code == "TRIGGER_PRICE_ALREADY_CROSSED"
        assert error.value.details == {"venue_code": expected_code, "source": source,
                                       "event_id": "price-21", "reference_ticks": 100,
                                       "placement_ns": ctx.decision_ns}
        safe = replace(crossed, trigger_ticks=200 - wrong)
        accepted = adapter.translate(safe, placement_reference=quote)
        ordinary = adapter.translate(safe)
        assert accepted.payload == ordinary.payload
        assert accepted.fingerprint != ordinary.fingerprint
        metadata = accepted.to_metadata()
        assert metadata["conditional_placement_v1"]["status"] == "DIRECTION_RULE_PASSED"
        assert metadata["conditional_placement_v1"]["reference"]["event_id"] == quote.event_id
        assert metadata["venue_execution_equivalence"] is False


@pytest.mark.parametrize(("overrides", "code"), [
    ({"source": "mark"}, "PLACEMENT_REFERENCE_MISMATCH"),
    ({"venue_symbol": "BTC-USDT-SWAP"}, "PLACEMENT_REFERENCE_MISMATCH"),
    ({"definition_sha256": "0" * 64}, "PLACEMENT_REFERENCE_MISMATCH"),
    ({"received_at_ns": 999 * 10**9 + 1}, "PLACEMENT_REFERENCE_UNAVAILABLE"),
    ({"maximum_age_ns": 0}, "PLACEMENT_REFERENCE_STALE"),
    ({"ticks": 101}, "PLACEMENT_TRIGGER_AT_REFERENCE"),
])
def test_placement_requires_the_exact_instrument_source_and_received_clock(overrides, code):
    ctx = context("okx_swap")
    order = VenueOrderSpecV1(-1, "stop_market", 1, trigger_ticks=101)
    with pytest.raises(ContractError) as error:
        OKXSwapExecutionAdapter(ctx).translate(order, placement_reference=reference(ctx, **overrides))
    assert error.value.code == code


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_doge_new_crossed_stop_leaves_ledger_while_a_valid_working_stop_can_trigger(backend):
    if backend == "rust":
        pytest.importorskip("_quantbt_native")
    idx = execution_index()
    cutoff = int(idx[1].value)
    base = context("okx_swap", decision_ns=cutoff, known_at_ns=cutoff, venue_symbol="DOGE-USDT-SWAP")
    definition = replace(base.definition, instrument_id="DOGE",
                         units=replace(base.definition.units, base_asset="DOGE", multiplier="1"),
                         price_tick=DecimalQuantumV1(".00001"), quantity_step=DecimalQuantumV1(".01"))
    ctx = replace(base, definition=definition)
    adapter = OKXSwapExecutionAdapter(ctx)
    stop = VenueOrderSpecV1(-1, "stop_market", 758, trigger_ticks=13376, reduce_only=True,
                            client_id="dogeStop")
    config = replace(execution_config(ctx), native_backend=backend, fee_rate=0., use_funding=False,
                     report_level="audit", execution=ExecutionConfig(slippage_bps=0.))
    entry = OrderCommand(timestamp=idx[1], order_id="held", symbol="DOGE", side=OrderSide.BUY,
                         order_type=OrderType.MARKET, qty=17.88)
    with pytest.raises(ContractError, match="51280"):
        adapter.translate(stop, placement_reference=reference(ctx, ticks=13155))
    data = pd.DataFrame(dict(open=[.14, .14, .13155], high=[.14, .14, .14],
                             low=[.14, .14, .13], close=[.14, .14, .13155]), index=idx)
    result = QuantBTEndpoint(config).simulate(data=data, order_commands=(entry,))
    assert [fill.order_id for fill in result.fills] == ["held"]
    assert result.positions.iloc[-1]["Position_DOGE"] == pytest.approx(17.88)
    assert result.equity.iloc[-1] == pytest.approx(1000 + 17.88 * (.13155 - .14))

    mapping = adapter.translate(stop, placement_reference=reference(ctx, ticks=14000))
    working = mapping.to_order_command(idx[2], execution_config=config, execution_index=idx,
                                       allow_modeled_execution=True)
    later = data.assign(open=.14)
    simulated = QuantBTEndpoint(config).simulate(data=later, order_commands=(entry, working))
    assert [(fill.order_id, fill.price, fill.qty) for fill in simulated.fills] == [
        ("held", .14, pytest.approx(17.88)), ("dogeStop", .13376, pytest.approx(7.58)),
    ]
    assert simulated.positions.iloc[-1]["Position_DOGE"] == pytest.approx(10.30)
    assert simulated.fills[-1].metadata["venue_execution_mapping_v1"]["conditional_placement_v1"]["reference"]["price_ticks"] == 14000


def test_checked_mapping_cannot_move_to_a_later_opening():
    idx = execution_index()
    ctx = context("okx_swap", decision_ns=int(idx[0].value), known_at_ns=int(idx[0].value))
    stop = VenueOrderSpecV1(-1, "stop_market", 1, trigger_ticks=99, client_id="stop1")
    mapping = OKXSwapExecutionAdapter(ctx).translate(stop, placement_reference=reference(ctx))
    with pytest.raises(ValueError, match="another opening frontier"):
        mapping.to_order_command(idx[2], execution_config=execution_config(ctx),
                                 execution_index=idx, allow_modeled_execution=True)
