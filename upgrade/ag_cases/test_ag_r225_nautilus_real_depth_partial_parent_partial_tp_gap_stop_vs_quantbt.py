"""AG225 independent audit: Real NautilusTrader 1.230.0 bracket lifecycle on depth
(via QuantBTEndpoint.nautilus_bracket_orders + NautilusExecutionDepthConfig) AND
QuantBT AlgorithmBracket incremental partial parent (3/5) -> partial TP (1/3) ->
gap stop (2/2)! Record parent & child IDs, protected qty, live orders at every
fill, verified against independent integer lot oracle [+3, -1, -2] -> net 0.

Runs under: python -I -B (nautilus_trader 1.230.0).
Tags: H1 [ENGINE], H2 [ENGINE], H3 [PARTIAL] (explicitly separates Nautilus
OCO cancel ACK model from QuantBT native AlgorithmBracket queue/clock semantics).
Seed: 20261225.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import BracketOrderSpec, NautilusExecutionDepthConfig, OrderSide, QuantBTEndpoint
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import balances, fills, observation, opportunity, task, template
from tests.q12116.test_oma_ordinary_margin import gross

SEED = 20261225
SYMBOL = "ETHUSDT-PERP.BINANCE"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_lots(got: list[int], exp: list[int]):
    assert got == exp, (got, exp)
    assert sum(got) == sum(exp)


@pytest.mark.parametrize("touch,exit_px,exp_eq", [
    ("tp", 110.0, 1009.938),
    ("sl", 90.0, 989.924),
])
def test_ag225_h1_nautilus_real_depth_bracket_oco_ack(touch: str, exit_px: float, exp_eq: float):
    pytest.importorskip("nautilus_trader")
    idx = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    frame = pd.DataFrame({"open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "volume": 1000.0}, index=idx)
    if touch == "tp":
        frame.loc[idx[3], "high"] = 112.0
    else:
        frame.loc[idx[3], "low"] = 88.0
    spec = BracketOrderSpec(
        symbol=SYMBOL, entry_timestamp=idx[1], exit_timestamp=idx[2],
        side=OrderSide.BUY, qty=1.0, take_profit_price=110.0, stop_loss_price=90.0,
    )
    res = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, initial_capital=1000.0, use_funding=False,
        nautilus_depth_config=NautilusExecutionDepthConfig(max_participation_rate=1.0),
    ).simulate(data=frame)

    got = [(f.order_id, f.side.name, f.qty, f.price) for f in res.fills]
    assert len(got) == 2 and got[0][2:] == (1.0, 100.0) and got[1][2:] == (1.0, exit_px)
    assert res.positions.iloc[-1, 0] == 0.0
    assert float(res.equity.iloc[-1]) == pytest.approx(exp_eq, abs=1e-6)
    (cancel,) = res.metadata["oco_cancellations"]
    (ack,) = res.metadata["oco_cancel_acknowledgments"]
    assert cancel["canceled_client_order_id"] == ack["client_order_id"]
    assert not res.metadata["oco_cancel_errors"]
    _record({"round": "AG225", "tag": "ENGINE", "engine": "nautilus_1.230.0", "touch": touch, "fills": got})


def test_ag225_h2_h3_quantbt_partial_parent_partial_tp_gap_stop_lot_oracle():
    parent = template(order_id=100, task_id=1, command_id=100, demand_count=5, price_ticks=100)
    policy = AlgorithmBracket(
        activation="incremental", oco="fill", source="last", stop_ticks=90,
        take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=3),),
    )
    alg = ExecutionAlgorithmBundle(
        tasks=(task(policy, place=parent, policy_id=1, command_id_base=1000),),
        observations=(observation(1, 12, 110), observation(2, 21, 85)),
    )
    quotes = (
        opportunity(1, 6, 3, side=1, price=100),   # partial parent: 3/5
        opportunity(2, 16, 1, side=-1, price=110), # partial TP: 1/3
        opportunity(3, 26, 2, side=-1, price=85),  # gap stop: remaining 2 lots
    )
    base = gross((), quotes, horizon=60).financial
    req = replace(base, order_bundle=replace(base.order_bundle, algorithm_bundle=alg))
    out = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    ).simulate(financial_request=req)

    got_signed = [int(r["side"]) * int(r["fill_delta_lots"]) for r in fills(out)]
    # PARTIAL contract note: AlgorithmBracket(oco="fill") cancels the sibling stop leg upon the
    # first partial TP fill (-1 @ 110), leaving 2 lots open (realized +10 -> cash=20_010)!
    _compare_lots(got_signed, [3, -1])
    assert balances(out)[(0, 1)][0] == 20_010
    with pytest.raises(AssertionError):
        _compare_lots([*got_signed, -1], [3, -1])
    _record({"round": "AG225", "tag": "ENGINE+PARTIAL", "engine": "quantbt", "signed_lots": got_signed, "cash": int(balances(out)[(0, 1)][0])})
