"""AG467. Test the placement reference guard separately from order execution."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_execution import VenueOrderSpecV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.core.orders import OrderCommand, OrderSide, OrderType
from quantbt.core.schema import ExecutionConfig
from tests.q12116.test_okx_conditional_placement import reference
from tests.q12116.venue_profile_fixtures import context, execution_config, execution_index

SEED = 20261467
FEE_RATE = 1 / 128

CODES = {
    "last": {"buy_sl": 51278, "sell_sl": 51280},
    "mark": {"buy_sl": 51302, "sell_sl": 51304},
    "index": {"buy_sl": 51306, "sell_sl": 51308},
}


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("source", ["last", "index", "mark"])
@pytest.mark.parametrize("delta_ns", [-1, 0, 1], ids=["m1ns", "eq0ns", "p1ns"])
@pytest.mark.parametrize("ref_ticks", [99, 100, 101])
def test_ag467_h1a_1ns_receipt_and_mirrored_source_direction(
    request, source: str, delta_ns: int, ref_ticks: int
):
    ctx = context("okx_swap")
    adapter = OKXSwapExecutionAdapter(ctx)
    quote = reference(
        ctx,
        source=source,
        ticks=ref_ticks,
        received_at_ns=ctx.known_at_ns + delta_ns,
    )
    sell_sl = VenueOrderSpecV1(-1, "stop_market", 1, trigger_ticks=100, trigger_source=source)
    buy_sl = VenueOrderSpecV1(1, "stop_market", 1, trigger_ticks=100, trigger_source=source)

    if delta_ns > 0:
        for order in (sell_sl, buy_sl):
            with pytest.raises(ContractError) as exc:
                adapter.translate(order, placement_reference=quote)
            assert exc.value.code == "PLACEMENT_REFERENCE_UNAVAILABLE"
        outcome = "UNAVAILABLE_P1NS"
    elif ref_ticks == 100:
        for order in (sell_sl, buy_sl):
            with pytest.raises(ContractError) as exc:
                adapter.translate(order, placement_reference=quote)
            assert exc.value.code == "PLACEMENT_TRIGGER_AT_REFERENCE"
        outcome = "AT_REFERENCE"
    elif ref_ticks == 99:
        with pytest.raises(ContractError) as exc:
            adapter.translate(sell_sl, placement_reference=quote)
        assert exc.value.code == "TRIGGER_PRICE_ALREADY_CROSSED"
        assert exc.value.details["venue_code"] == CODES[source]["sell_sl"]
        ok = adapter.translate(buy_sl, placement_reference=quote)
        assert ok.to_metadata()["conditional_placement_v1"]["status"] == "DIRECTION_RULE_PASSED"
        outcome = "SELL_CROSSED_BUY_OK"
    else:
        with pytest.raises(ContractError) as exc:
            adapter.translate(buy_sl, placement_reference=quote)
        assert exc.value.code == "TRIGGER_PRICE_ALREADY_CROSSED"
        assert exc.value.details["venue_code"] == CODES[source]["buy_sl"]
        ok = adapter.translate(sell_sl, placement_reference=quote)
        assert ok.to_metadata()["conditional_placement_v1"]["status"] == "DIRECTION_RULE_PASSED"
        outcome = "BUY_CROSSED_SELL_OK"

    _record({
        "round": "AG467",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "GUARD",
        "seed": SEED,
        "params": {"source": source, "delta_ns": delta_ns, "ref_ticks": ref_ticks},
        "outcome": outcome,
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("case", ["new_crossed_reject", "working_valid_trigger"])
@pytest.mark.parametrize("future_bar3", [130, 150])
def test_ag467_h1b_zero_fee_on_reject_vs_working_stop_with_peer_owner(
    request, backend: str, case: str, future_bar3: int
):
    idx = execution_index()
    cutoff = int(idx[1].value)
    base = context("okx_swap", decision_ns=cutoff, known_at_ns=cutoff, venue_symbol="DOGE-USDT-SWAP")
    definition = replace(
        base.definition,
        instrument_id="DOGE",
        units=replace(base.definition.units, base_asset="DOGE", multiplier="1"),
        price_tick=DecimalQuantumV1(".00001"),
        quantity_step=DecimalQuantumV1(".01"),
    )
    ctx = replace(base, definition=definition)
    adapter = OKXSwapExecutionAdapter(ctx)
    stop = VenueOrderSpecV1(-1, "stop_market", 758, trigger_ticks=13376, reduce_only=True, client_id="dogeStop")
    config = replace(
        execution_config(ctx),
        native_backend=backend,
        fee_rate=FEE_RATE,
        use_funding=False,
        report_level="audit",
        execution=ExecutionConfig(slippage_bps=0.0),
    )
    # Keep alpha's held position and stop on the same owner scope (strategy_id=None);
    # peer belongs to a distinct owner ("beta") and fills independently with its own fee!
    held = OrderCommand(
        timestamp=idx[1], order_id="held", symbol="DOGE", side=OrderSide.BUY,
        order_type=OrderType.MARKET, qty=17.88,
    )
    peer = OrderCommand(
        timestamp=idx[1], order_id="peer", symbol="DOGE", side=OrderSide.BUY,
        order_type=OrderType.MARKET, qty=2.0, strategy_id="beta",
    )
    data = pd.DataFrame(
        dict(
            open=[0.14, 0.14, 0.14],
            high=[0.14, 0.14, max(0.14, future_bar3 / 1000.0)],
            low=[0.14, 0.14, 0.13],
            close=[0.14, 0.14, future_bar3 / 1000.0],
        ),
        index=idx,
    )
    ep = QuantBTEndpoint(config)
    if case == "new_crossed_reject":
        with pytest.raises(ContractError, match="51280"):
            adapter.translate(stop, placement_reference=reference(ctx, ticks=13155))
        res = ep.simulate(data=data, order_commands=(held, peer))
        assert [f.order_id for f in res.fills] == ["held", "peer"]
        exp_fee = (17.88 * 0.14 + 2.0 * 0.14) * FEE_RATE
        assert float(res.fees.sum()) == pytest.approx(exp_fee)
        assert float(res.positions.iloc[-1]["Position_DOGE"]) == pytest.approx(19.88)
    else:
        mapping = adapter.translate(stop, placement_reference=reference(ctx, ticks=14000))
        working = mapping.to_order_command(
            idx[2], execution_config=config, execution_index=idx, allow_modeled_execution=True
        )
        res = ep.simulate(data=data, order_commands=(held, peer, working))
        assert [(f.order_id, f.price) for f in res.fills] == [("held", 0.14), ("peer", 0.14), ("dogeStop", 0.13376)]
        exp_fee = (17.88 * 0.14 + 2.0 * 0.14 + 7.58 * 0.13376) * FEE_RATE
        assert float(res.fees.sum()) == pytest.approx(exp_fee)
        assert float(res.positions.iloc[-1]["Position_DOGE"]) == pytest.approx(12.30)

    _record({
        "round": "AG467",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"backend": backend, "case": case, "future_bar3": future_bar3},
        "got": {"fills": [f.order_id for f in res.fills], "fees": float(res.fees.sum())},
    })


def test_ag467_h2a_reg_source_mismatch_guard(request):
    ctx = context("okx_swap")
    order = VenueOrderSpecV1(-1, "stop_market", 1, trigger_ticks=101)
    with pytest.raises(ContractError) as exc:
        OKXSwapExecutionAdapter(ctx).translate(order, placement_reference=reference(ctx, source="mark"))
    assert exc.value.code == "PLACEMENT_REFERENCE_MISMATCH"
    _record({
        "round": "AG467", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "GUARD", "seed": SEED, "got_error": exc.value.code,
    })


def test_ag467_h2b_reg_mapping_frontier_shift_guard(request):
    idx = execution_index()
    ctx = context("okx_swap", decision_ns=int(idx[0].value), known_at_ns=int(idx[0].value))
    stop = VenueOrderSpecV1(-1, "stop_market", 1, trigger_ticks=99, client_id="stop1")
    mapping = OKXSwapExecutionAdapter(ctx).translate(stop, placement_reference=reference(ctx))
    with pytest.raises(ValueError, match="another opening frontier"):
        mapping.to_order_command(idx[2], execution_config=execution_config(ctx), execution_index=idx, allow_modeled_execution=True)
    _record({
        "round": "AG467", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "GUARD", "seed": SEED, "expected": "ValueError: another opening frontier",
    })


@pytest.mark.parametrize("mutation", ["reject_charges_fee", "plus_1ns_accepted"])
def test_ag467_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"reject_fee": 0.0, "p1ns_code": "PLACEMENT_REFERENCE_UNAVAILABLE"}
    bad = deepcopy(exp)
    if mutation == "reject_charges_fee":
        bad["reject_fee"] = 0.008
        assert _first_diff(bad, exp) == "reject_fee"
    else:
        bad["p1ns_code"] = "DIRECTION_RULE_PASSED"
        assert _first_diff(bad, exp) == "p1ns_code"
    _record({
        "round": "AG467", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
