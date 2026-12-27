"""AG516. Successful closes, voluntary cancellation and GTD expiry on both sides."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.orders import OrderAction
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from tests.q12116.test_chronological_input_funding_replacement import (
    IDX,
    SYMBOL,
    endpoint,
    frame,
    place,
)

SEED = 20261516


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL], ids=["BUY", "SELL"])
@pytest.mark.parametrize("scenario", ["voluntary_cancel", "gtd_expire"])
def test_ag516_h1a_open_close_cancel_and_gtd_parity(
    request, runtime: str, clock, side: OrderSide, scenario: str
):
    opp = OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY
    far_px = 130.0 if side is OrderSide.BUY else 70.0
    cross_px = 135.0 if side is OrderSide.BUY else 65.0
    data = frame([100.0, 100.0, 100.0, cross_px, 100.0])
    # Bar 1: open 2 lots (`side`), place untouched resting order (`opp`, 1 lot at far_px)
    open_cmd = place(1, "open", side, 2.0)
    if scenario == "voluntary_cancel":
        rest_cmd = place(1, "rest", opp, 1.0, order_type=OrderType.LIMIT, price=far_px, reduce_only=True)
        close_cmd = place(2, "close_ok", opp, 1.0, reduce_only=True)
        cancel_cmd = place(2, "v_cancel", action=OrderAction.CANCEL, target_order_id="rest")
        tape = (open_cmd, rest_cmd, close_cmd, cancel_cmd)
    else:
        rest_cmd = place(
            1, "rest", opp, 1.0, order_type=OrderType.LIMIT, price=far_px,
            tif=TimeInForce.GTD, expires_at=IDX[2], reduce_only=True,
        )
        close_cmd = place(2, "close_ok", opp, 1.0, reduce_only=True)
        tape = (open_cmd, rest_cmd, close_cmd)

    res = endpoint(runtime, clock, use_funding=False).simulate(data=data, symbols=[SYMBOL], order_commands=tape)
    got_fills = [[f.order_id, float(f.qty), float(f.price)] for f in res.fills]
    exp_fills = [["open", 2.0, 100.0], ["close_ok", 1.0, 100.0]]
    assert got_fills == exp_fills
    exp_pos = float(side.sign * 1.0)
    got_pos = float(res.positions.iloc[-1, 0])
    assert got_pos == exp_pos

    cr = res.metadata["command_report"].set_index("order_id")
    ev = res.metadata["chronology_lifecycle_v1"]

    # Check open and close_ok outcomes & reject codes match across lifecycle and command_report
    for oid in ("open", "close_ok"):
        assert str(cr.loc[oid, "command_outcome"]) == "ACCEPTED"
        assert str(cr.loc[oid, "lifecycle_order_status"]) == "FILLED"
        assert int(cr.loc[oid, "reject_code"]) == 0
        fill_ev = ev.loc[(ev["order_id"] == oid) & (ev["event_name"] == "fill")]
        assert not fill_ev.empty
        assert int(fill_ev.iloc[-1]["reject_code"]) == 0

    # Check resting order final lifecycle event & status
    rest_ev = ev.loc[ev["order_id"] == "rest"]
    exp_term_status = "CANCELED" if scenario == "voluntary_cancel" else "EXPIRED"
    exp_term_event = "cancel" if scenario == "voluntary_cancel" else "expire"
    assert str(cr.loc["rest", "lifecycle_order_status"]) == exp_term_status
    assert int(cr.loc["rest", "reject_code"]) == 0
    term_rows = rest_ev.loc[rest_ev["event_name"] == exp_term_event]
    assert not term_rows.empty
    assert str(term_rows.iloc[-1]["lifecycle_order_status"]) == exp_term_status
    got_term_code = int(term_rows.iloc[-1]["reject_code"])
    assert got_term_code == 0

    # Independent equity oracle: open 2@100, close 1@100, mark bar 4 close=100, fee=0.001
    exp_fee = 0.001 * 100.0 * 3.0
    exp_eq = 10_000.0 - exp_fee
    got_eq = float(res.equity.iloc[-1])
    assert got_eq == pytest.approx(exp_eq)
    _record(
        {
            "round": "AG516",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"runtime": runtime, "clock": clock.__name__, "side": side.name, "scenario": scenario},
            "clock": {"open_bar": 1, "close_bar": 2, "post_bar": 3},
            "currency": "quote_float",
            "got": {
                "fills": got_fills,
                "pos": got_pos,
                "equity": got_eq,
                "rest_status": str(cr.loc["rest", "lifecycle_order_status"]),
                "rest_event": exp_term_event,
                "rest_reject_code": got_term_code,
            },
            "exp": {"fills": exp_fills, "pos": exp_pos, "equity": exp_eq, "rest_status": exp_term_status, "rest_reject_code": 0},
        }
    )


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL], ids=["BUY", "SELL"])
def test_ag516_h1b_post_expire_open_shift_invariance_and_mutation(request, clock, side: OrderSide):
    opp = OrderSide.SELL if side is OrderSide.BUY else OrderSide.BUY
    far_px = 130.0 if side is OrderSide.BUY else 70.0
    cross_px = 135.0 if side is OrderSide.BUY else 65.0
    d_cross = frame([100.0, 100.0, 100.0, cross_px, 100.0])
    d_flat = frame([100.0, 100.0, 100.0, 100.0, 100.0])
    assert not d_cross.equals(d_flat)
    tape = (
        place(1, "open", side, 1.0),
        place(
            1, "gtd_rest", opp, 1.0, order_type=OrderType.LIMIT, price=far_px,
            tif=TimeInForce.GTD, expires_at=IDX[2], reduce_only=True,
        ),
    )
    ep = endpoint("rust", clock, use_funding=False)
    r_cross = ep.simulate(data=d_cross, symbols=[SYMBOL], order_commands=tape)
    r_flat = ep.simulate(data=d_flat, symbols=[SYMBOL], order_commands=tape)
    f_cross = [[f.order_id, float(f.qty), float(f.price)] for f in r_cross.fills]
    f_flat = [[f.order_id, float(f.qty), float(f.price)] for f in r_flat.fills]
    assert f_cross == f_flat == [["open", 1.0, 100.0]]
    assert float(r_cross.equity.iloc[-1]) == pytest.approx(float(r_flat.equity.iloc[-1]))
    mutated = deepcopy(f_cross)
    mutated[0][2] += 1.0
    diff = _first_diff(mutated, f_cross)
    assert diff
    _record(
        {
            "round": "AG516",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"clock": clock.__name__, "side": side.name, "cross_px": cross_px},
            "clock": {"expire_bar": 2, "post_bar": 3},
            "currency": "quote_float",
            "got": {"fills_cross": f_cross, "fills_flat": f_flat, "post_cut_inputs_differ": True, "mutation_diff": diff},
            "exp": {"fills": [["open", 1.0, 100.0]]},
        }
    )


@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["V4", "V5"])
def test_ag516_h2_regression_row_order_invariance(request, clock):
    data = {SYMBOL: frame([100.0, 90.0, 120.0, 115.0, 110.0]), "F": frame([210.0, 230.0, 220.0, 225.0, 240.0])}
    market = endpoint("rust", clock, use_funding=False)
    tape = (place(1, "e"), place(1, "f", symbol="F"))
    expected = market.simulate(data=data, order_commands=tape)
    permuted = {SYMBOL: data[SYMBOL].iloc[[0, 2, 1, 3, 4]], "F": data["F"].iloc[[1, 0, 2, 4, 3]]}
    res = market.simulate(data=permuted, order_commands=tape)
    assert [(f.symbol, float(f.price)) for f in res.fills] == [(SYMBOL, 90.0), ("F", 230.0)]
    pd.testing.assert_series_equal(res.equity, expected.equity, check_freq=False)
    _record(
        {
            "round": "AG516",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"clock": clock.__name__},
            "clock": {},
            "currency": "quote_float",
            "got": {"fills": [[f.symbol, float(f.price)] for f in res.fills]},
            "exp": {"fills": [[SYMBOL, 90.0], ["F", 230.0]]},
        }
    )


@pytest.mark.parametrize("guard", ["duplicate_timestamps", "missing_high_column"])
def test_ag516_h3_guard_bad_inputs(request, guard: str):
    data = frame([100.0, 90.0, 120.0, 115.0, 110.0])
    ep = endpoint("rust", ChronologicalOHLCV1, use_funding=False)
    tape = (place(1, "open"),)
    if guard == "duplicate_timestamps":
        bad = pd.concat([data, data.iloc[[1]].assign(open=125.0, high=125.0, low=125.0, close=125.0)])
        with pytest.raises(ValueError, match="unique timestamps") as exc:
            ep.simulate(data=bad, symbols=[SYMBOL], order_commands=tape)
    else:
        bad = data.drop(columns="high")
        with pytest.raises(ValueError, match="missing required OHLC columns") as exc:
            ep.simulate(data=bad, symbols=[SYMBOL], order_commands=tape)
    _record(
        {
            "round": "AG516",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_float",
            "got": {"error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
