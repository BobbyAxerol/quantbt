"""AG441. Compete FOK and IOC stops on the same gap and verify remaining GTC inventory."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, OrderType, TimeInForce
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

SEED = 20261441
FEE_RATE = 1 / 128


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


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("order", ["fok_first", "ioc_first"])
@pytest.mark.parametrize("depth", [2, 3, 4])
def test_ag441_h1_same_price_stop_limit_fok_ioc_split(
    request, backend: str, version: int, side: int, order: str, depth: int
):
    data = _market(
        FLAT,
        FLAT,
        candle(side, -5),
        candle(side, 4),
        FLAT,
    )
    enter, leave = (OrderSide.BUY, OrderSide.SELL) if side == 1 else (OrderSide.SELL, OrderSide.BUY)
    gap_px = 100 - 5 * side
    trig_px = 100 - 4 * side
    gtc_px = 100 + 4 * side

    fok_cmd = _command(
        data, 1, "fok", qty=3, side=leave, reduce_only=True,
        kind=OrderType.STOP_LIMIT, trigger_price=trig_px, price=gap_px, tif=TimeInForce.FOK,
    )
    ioc_cmd = _command(
        data, 1, "ioc", qty=2, side=leave, reduce_only=True,
        kind=OrderType.STOP_LIMIT, trigger_price=trig_px, price=gap_px, tif=TimeInForce.IOC,
    )
    pair = [fok_cmd, ioc_cmd] if order == "fok_first" else [ioc_cmd, fok_cmd]
    gtc_cmd = _command(
        data, 1, "gtc", qty=5, side=leave, reduce_only=True,
        kind=OrderType.LIMIT, price=gtc_px, tif=TimeInForce.GTC,
    )
    orders = [_command(data, 1, "entry", qty=5, side=enter), *pair, gtc_cmd]
    # Verify working quantities BEFORE bar 2 on the 2-bar prefix slice (bar 0..1):
    pre_out = _run(data.iloc[:2], orders, version, backend, capacity=(0, 5), fee=FEE_RATE)
    pre_cmds = _commands(pre_out)
    working_before = {oid: float(pre_cmds.loc[oid, "working_qty"]) for oid in ("fok", "ioc", "gtc")}
    assert working_before == {"fok": 3.0, "ioc": 2.0, "gtc": 5.0}

    out = _run(data, orders, version, backend, capacity=(0, 5, depth, 5, 5), fee=FEE_RATE)

    if order == "fok_first":
        exp_fok, exp_ioc = (0, 2) if depth == 2 else ((3, 0) if depth == 3 else (3, 1))
        exp_bar2 = []
        if exp_fok:
            exp_bar2.append(["fok", exp_fok, gap_px])
        if exp_ioc:
            exp_bar2.append(["ioc", exp_ioc, gap_px])
    else:
        exp_ioc = min(depth, 2)
        exp_fok = 3 if depth - exp_ioc >= 3 else 0
        exp_bar2 = [["ioc", exp_ioc, gap_px]]
        if exp_fok:
            exp_bar2.append(["fok", exp_fok, gap_px])

    filled_b2 = exp_fok + exp_ioc
    exp_gtc = 5 - filled_b2
    exp_fills = [["entry", 5, 100], *exp_bar2]
    if exp_gtc:
        exp_fills.append(["gtc", exp_gtc, gtc_px])
    exp_fees = sum(q * p for _, q, p in exp_fills) * FEE_RATE
    exp_eq = 1000.0 + side * (filled_b2 * (gap_px - 100) + exp_gtc * (gtc_px - 100)) - exp_fees

    from quantbt.core.accounting_contracts import build_native_accounting_audit
    assert build_native_accounting_audit(out).invariants["passed"]
    cmds_df = _commands(out)
    got = {
        "fills": [[f.order_id, int(f.qty), float(f.price)] for f in out.fills],
        "positions": [int(x) for x in out.positions.iloc[:, 0].tolist()],
        "working_before": working_before,
        "working_after": {oid: float(cmds_df.loc[oid, "working_qty"]) for oid in ("fok", "ioc", "gtc")},
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "positions": [0, 5 * side, (5 - filled_b2) * side, 0, 0],
        "working_before": {"fok": 3.0, "ioc": 2.0, "gtc": 5.0},
        "working_after": {"fok": 0.0, "ioc": 0.0, "gtc": 0.0},
        "fees": exp_fees,
        "equity": exp_eq,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG441",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"backend": backend, "version": version, "side": side, "order": order, "depth": depth},
        "got": got,
        "exp": exp,
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
def test_ag441_h2_reg_stop_through_gap_recovery(request, backend: str, version: int):
    data = _market(FLAT, FLAT, candle(1, -10, -13, -3, -6), candle(1, 3, 5, -2, 0), FLAT)
    orders = [
        _command(data, 1, "entry", qty=3, side=OrderSide.BUY),
        _command(data, 1, "exit", qty=3, side=OrderSide.SELL, reduce_only=True,
                 trigger_price=96, kind=OrderType.STOP_LIMIT, price=97),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, 1, 3, 3), fee=FEE_RATE)
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [
        ("entry", 3, 100), ("exit", 1, 97), ("exit", 2, 103),
    ]
    assert out.positions.iloc[-1, 0] == 0
    _record({
        "round": "AG441", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"backend": backend, "version": version},
    })


@pytest.mark.parametrize("mutation", ["partial_fok", "depth_leak_bar3"])
def test_ag441_h3_negative_oracle_mutations(request, mutation: str):
    exp = {
        "fills": [["entry", 5, 100], ["ioc", 2, 95], ["gtc", 3, 104]],
        "positions": [0, 5, 3, 0, 0],
    }
    bad = deepcopy(exp)
    if mutation == "partial_fok":
        bad["fills"] = [["entry", 5, 100], ["fok", 2, 95], ["gtc", 3, 104]]
    else:
        bad["fills"] = [["entry", 5, 100], ["ioc", 2, 95], ["fok", 3, 95]]
        bad["positions"] = [0, 5, 0, 0, 0]
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG441", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected_at_fills",
    })
