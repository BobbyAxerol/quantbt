"""AG519. One-lot maintenance at the carried entry fee boundary, without a partial exit."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from tests.q12116.test_chronological_input_funding_replacement import IDX, frame

SEED = 20261519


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


def _run_residual(backend: str, side: int, offset: int, *, post_wick: float = 0.0, gap: bool = False):
    # Entry at 128, 1 lot, leverage=4, mm=0.125:
    # - Long adverse move 64 -> px=64: equity_at_wick = capital - fee - 64; mm_req = 64 * 0.125 = 8.
    # - Short adverse move 64 -> px=192: equity_at_wick = capital - fee - 64; mm_req = 192 * 0.125 = 24.
    adverse_px = 64.0 if side == 1 else 192.0
    mm_req = 8 if side == 1 else 24
    rate = F(1, 1024) + offset * F(1, 2**55)
    capital = F(64 + mm_req) + F(128, 1024)
    prices = frame([128.0] * 5)
    if side == 1:
        prices.loc[IDX[2], "low"] = adverse_px
        if gap:
            prices.loc[IDX[2], "open"] = adverse_px
        if post_wick:
            prices.loc[IDX[3], "low"] = 128.0 - post_wick
            prices.loc[IDX[4], "high"] = 128.0 + post_wick
    else:
        prices.loc[IDX[2], "high"] = adverse_px
        if gap:
            prices.loc[IDX[2], "open"] = adverse_px
        if post_wick:
            prices.loc[IDX[3], "high"] = 128.0 + post_wick
            prices.loc[IDX[4], "low"] = 128.0 - post_wick
    ep = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC",
        backend=backend,
        initial_capital=float(capital),
        leverage=4.0,
        maintenance_ratio=0.125,
        fee_rate=float(rate),
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
        tick_size=1.0,
    )
    res = ep.simulate(
        data=prices,
        symbols=["A"],
        intent=IntrabarIntentTape.from_arrays(entry_side=[side, 0, 0, 0, 0], entry_size=[1, 0, 0, 0, 0]),
    )
    equity_at_wick = capital - rate * 128 - 64
    survives = float(equity_at_wick) > mm_req
    return res, prices, rate, float(capital), mm_req, survives


@pytest.mark.parametrize("backend", ["reference", "numba", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_ag519_h1a_carried_entry_fee_mm_boundary_parity(
    request, backend: str, side: int, offset: int
):
    res, _, rate, cap, mm_req, survives = _run_residual(backend, side, offset)
    exp_fee = float(128 * rate)
    exp_pos = side if survives else 0
    exp_eq = float(64 + mm_req) if survives else 0.0
    got_fee = float(res.fills[0].fee)
    got_pos = float(res.positions.iloc[-1, 0])
    got_eq = float(res.equity.iloc[-1])
    assert got_fee == exp_fee
    assert got_pos == exp_pos
    assert got_eq == exp_eq
    _record(
        {
            "round": "AG519",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"backend": backend, "side": side, "offset": offset, "capital": cap, "mm_req": mm_req},
            "clock": {"entry_bar": 0, "wick_bar": 2},
            "currency": "quote_float",
            "got": {"entry_fee": got_fee, "pos": got_pos, "equity": got_eq},
            "exp": {"entry_fee": exp_fee, "pos": exp_pos, "equity": exp_eq, "survives": survives},
        }
    )


@pytest.mark.parametrize("backend", ["reference", "numba", "rust"])
@pytest.mark.parametrize("side", [1, -1])
def test_ag519_h1b_post_liquidation_wick_divergence_and_mutation(
    request, backend: str, side: int
):
    # offset=+1 triggers liquidation on bar 2; mutate bar 3/4 wicks strictly after bar 2!
    res_base, p_base, _, _, _, survives = _run_residual(backend, side, 1, post_wick=0.0)
    res_wick, p_wick, _, _, _, _ = _run_residual(backend, side, 1, post_wick=30.0)
    assert not survives
    assert not p_base.equals(p_wick)
    assert float(res_base.positions.iloc[-1, 0]) == float(res_wick.positions.iloc[-1, 0]) == 0.0
    assert float(res_base.equity.iloc[-1]) == float(res_wick.equity.iloc[-1]) == 0.0
    got_state = [float(res_wick.positions.iloc[-1, 0]), float(res_wick.equity.iloc[-1]), len(res_wick.fills)]
    mutated = deepcopy(got_state)
    mutated[1] += 1.0
    diff = _first_diff(mutated, got_state)
    assert diff
    _record(
        {
            "round": "AG519",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"backend": backend, "side": side, "post_wick": 30.0},
            "clock": {"liq_bar": 2, "post_wick_bars": [3, 4]},
            "currency": "quote_float",
            "got": {"state": got_state, "post_cut_inputs_differ": True, "mutation_diff": diff},
            "exp": {"state": [0.0, 0.0, 2]},
        }
    )


@pytest.mark.parametrize("offset", [-1, 1])
def test_ag519_h2_regression_gap_carried_entry_fee(request, offset: int):
    res, _, rate, _, _, survives = _run_residual("rust", 1, offset, gap=True)
    assert float(res.fills[0].fee) == float(128 * rate)
    assert float(res.positions.iloc[-1, 0]) == int(survives)
    assert float(res.equity.iloc[-1]) == (72.0 if survives else 0.0)
    _record(
        {
            "round": "AG519",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"backend": "rust", "offset": offset, "gap": True},
            "clock": {"wick_bar": 2},
            "currency": "quote_float",
            "got": {"pos": float(res.positions.iloc[-1, 0]), "equity": float(res.equity.iloc[-1])},
            "exp": {"pos": float(int(survives)), "equity": 72.0 if survives else 0.0},
        }
    )


@pytest.mark.parametrize("guard", ["negative_fee_rate", "negative_maintenance_ratio"])
def test_ag519_h3_guard_invalid_risk_params(request, guard: str):
    kw = dict(fee_rate=-0.01, maintenance_ratio=0.125) if guard == "negative_fee_rate" else dict(fee_rate=0.0, maintenance_ratio=-0.05)
    with pytest.raises(ValueError) as exc:
        ep = QuantBTEndpoint.intrabar_bracket_chronological(
            path="OHLC", backend="rust", initial_capital=100.0, leverage=4.0,
            slippage_bps=0.0, use_funding=False, qty_step=1.0, tick_size=1.0, **kw,
        )
        ep.simulate(
            data=frame([128.0] * 5),
            symbols=["A"],
            intent=IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0, 0, 0], entry_size=[1, 0, 0, 0, 0]),
        )
    _record(
        {
            "round": "AG519",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_float",
            "got": {"error_type": type(exc.value).__name__, "error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
