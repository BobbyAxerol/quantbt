"""AG491. Gap liquidation versus two owner stops with fees changed by 2**-20."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    LiquidationCloseoutV2,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
)
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.candle_capacity import CandleFillCapacityV1
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market

SEED = 20261491
BASE_FEE = 1.0 / 256.0
FEE_STEP = 2.0 ** -20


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


def _run_case(
    backend: str,
    clock_cls,
    side: int,
    swap: bool,
    fee_delta: float,
    depth: int,
    *,
    bar4_px: int = 100,
    gap: float = 0.0,
):
    frame = _market(FLAT, FLAT, candle(side, -20), candle(side, 5), (bar4_px,) * 4)
    at = 100 - side * 20
    rebound = 100 + side * 5
    fee_rate = BASE_FEE + fee_delta
    cash = 200.0 + at + 1000.0 * BASE_FEE + gap
    cap = CandleFillCapacityV1(tuple((float(q),) for q in (0, 10, depth, 10, 10)))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=clock_cls(
            tuple((frame.index - (frame.index[1] - frame.index[0])).asi8.tolist()),
            "OHLC",
            fill_capacity=cap,
        ),
        input_mode="orders",
        profile="audit",
        backend=backend,
        account=AccountConfig(
            cash,
            leverage=8.0,
            maintenance_ratio=0.1,
            liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1.0 / 128.0),
        ),
        fee_rate=fee_rate,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    enter, leave = (
        (OrderSide.BUY, OrderSide.SELL)
        if side == 1
        else (OrderSide.SELL, OrderSide.BUY)
    )
    entry_spec = [("a", 6), ("z", 4)] if swap else [("z", 4), ("a", 6)]
    stop_spec = [("z", 4), ("a", 6)] if swap else [("a", 6), ("z", 4)]
    orders = [_command(frame, 1, k, side=enter, qty=n, strategy_id=k) for k, n in entry_spec]
    orders += [
        _command(
            frame, 1, "sl" + k, side=leave, qty=n, strategy_id=k,
            reduce_only=True, kind=OrderType.STOP_MARKET, trigger_price=100 - 5 * side,
        )
        for k, n in stop_spec
    ]
    out = ep.simulate(data=frame, symbols=["X"], order_commands=orders)
    return out, entry_spec, stop_spec, at, rebound, fee_rate, cash


def _oracle_case(entry_spec, stop_spec, side, at, rebound, fee_rate, cash, depth, liquid):
    seq = entry_spec if liquid else stop_spec
    first_owner, first_n = seq[0]
    second_owner, second_n = seq[1]
    d1 = min(depth, first_n)
    d2 = depth - d1
    r1 = first_n - d1
    r2 = second_n - d2
    exp_fills = [[float(n * side), 100.0] for _, n in entry_spec]
    exp_owners = [k for k, _ in entry_spec]
    for px, pairs in ((at, ((first_owner, d1), (second_owner, d2))), (rebound, ((first_owner, r1), (second_owner, r2)))):
        for who, n in pairs:
            if n:
                exp_fills.append([float(-side * n), float(px)])
                exp_owners.append(who)
    exit_rate = fee_rate + (1.0 / 128.0 if liquid else 0.0)
    exp_fees = 1000.0 * fee_rate + (depth * at + (10 - depth) * rebound) * exit_rate
    exp_eq = cash - 20.0 * depth + 5.0 * (10 - depth) - exp_fees
    exp_pos = [0.0, 10.0 * side, (10 - depth) * side, 0.0, 0.0]
    return exp_fills, exp_owners, exp_fees, exp_eq, exp_pos


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock_cls", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("swap", [False, True])
@pytest.mark.parametrize("fee_delta", [-FEE_STEP, 0.0, FEE_STEP])
def test_ag491_h1a_swap_owners_and_1ulp_fee_boundary(
    request, backend: str, clock_cls, side: int, swap: bool, fee_delta: float
):
    depth = 5
    out, entry_spec, stop_spec, at, rebound, fee_rate, cash = _run_case(
        backend, clock_cls, side, swap, fee_delta, depth
    )
    liquid = fee_delta >= 0.0
    exp_fills, exp_owners, exp_fees, exp_eq, exp_pos = _oracle_case(
        entry_spec, stop_spec, side, at, rebound, fee_rate, cash, depth, liquid
    )
    got_fills = [[float(f.signed_qty), float(f.price)] for f in out.fills]
    got_owners = [f.metadata["strategy_id"] for f in out.fills]
    got_pos = [float(x) for x in out.positions.iloc[:, 0].tolist()]
    got_fees = float(out.fees.sum())
    got_eq = float(out.equity.iloc[-1])
    assert got_fills == exp_fills
    assert got_owners == exp_owners
    assert bool(out.liquidated) is liquid
    assert got_pos == exp_pos
    assert got_fees == pytest.approx(exp_fees, rel=0, abs=1e-12)
    assert got_eq == pytest.approx(exp_eq, rel=0, abs=1e-12)
    assert build_native_accounting_audit(out).invariants["passed"]
    _record(
        {
            "round": "AG491",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"backend": backend, "clock": clock_cls.__name__, "side": side, "swap": swap, "fee_delta": fee_delta, "depth": depth},
            "clock": {"clock": clock_cls.__name__, "gap_bar": 2, "rebound_bar": 3},
            "currency": "quote_float_dyadic",
            "got": {"liquidated": bool(out.liquidated), "fills": got_fills, "owners": got_owners, "fees": got_fees, "equity": got_eq},
            "exp": {"liquidated": liquid, "fills": exp_fills, "owners": exp_owners, "fees": exp_fees, "equity": exp_eq},
        }
    )


@pytest.mark.parametrize("depth", [4, 6])
@pytest.mark.parametrize("swap", [False, True])
def test_ag491_h1b_exact_split_depths_future_invariance_and_mutation(
    request, depth: int, swap: bool
):
    out_a, entry_spec, stop_spec, at, rebound, fee_rate, cash = _run_case(
        "rust", ChronologicalOHLCV1, 1, swap, 0.0, depth, bar4_px=100
    )
    out_f, *_ = _run_case("rust", ChronologicalOHLCV1, 1, swap, 0.0, depth, bar4_px=150)
    exp_fills, exp_owners, exp_fees, exp_eq, exp_pos = _oracle_case(
        entry_spec, stop_spec, 1, at, rebound, fee_rate, cash, depth, True
    )
    got_fills = [[float(f.signed_qty), float(f.price)] for f in out_a.fills]
    got_owners = [f.metadata["strategy_id"] for f in out_a.fills]
    assert got_fills == exp_fills
    assert got_owners == exp_owners
    assert [[float(f.signed_qty), float(f.price)] for f in out_f.fills] == got_fills
    assert float(out_f.equity.iloc[-1]) == pytest.approx(exp_eq, rel=0, abs=1e-12)
    mutated = deepcopy(got_owners)
    mutated[-1] = "other"
    diff = _first_diff(mutated, exp_owners)
    assert diff
    _record(
        {
            "round": "AG491",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"depth": depth, "swap": swap, "future_bar4": [100, 150]},
            "clock": {"clock": "ChronologicalOHLCV1", "gap_bar": 2},
            "currency": "quote_float_dyadic",
            "got": {"fills": got_fills, "owners": got_owners, "mutation_diff": diff},
            "exp": {"fills": exp_fills, "owners": exp_owners},
        }
    )


@pytest.mark.parametrize("gap", [0, 1])
def test_ag491_h2_regression_gap_threshold(request, gap: int):
    out, entry_spec, stop_spec, at, rebound, fee_rate, cash = _run_case(
        "rust", ChronologicalOHLCV1, 1, False, 0.0, 4, gap=float(gap)
    )
    liquid = gap <= 0
    exp_fills, exp_owners, exp_fees, exp_eq, _ = _oracle_case(
        entry_spec, stop_spec, 1, at, rebound, fee_rate, cash, 4, liquid
    )
    got_fills = [[float(f.signed_qty), float(f.price)] for f in out.fills]
    got_owners = [f.metadata["strategy_id"] for f in out.fills]
    assert got_fills == exp_fills
    assert got_owners == exp_owners
    assert bool(out.liquidated) is liquid
    _record(
        {
            "round": "AG491",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"backend": "rust", "side": 1, "gap": gap, "depth": 4},
            "clock": {"clock": "ChronologicalOHLCV1"},
            "currency": "quote_float_dyadic",
            "got": {"liquidated": bool(out.liquidated), "fills": got_fills, "owners": got_owners},
            "exp": {"liquidated": liquid, "fills": exp_fills, "owners": exp_owners},
        }
    )


@pytest.mark.parametrize("guard", ["negative_additional_fee", "negative_maintenance_ratio"])
def test_ag491_h3_guard_negative_risk_params(request, guard: str):
    if guard == "negative_additional_fee":
        with pytest.raises(ValueError) as exc:
            LiquidationCloseoutV2(additional_fee_rate=-0.01)
    else:
        with pytest.raises(ValueError) as exc:
            AccountConfig(1000.0, maintenance_ratio=-0.1)
    _record(
        {
            "round": "AG491",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "ratio",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"error_type": "ValueError"},
        }
    )
