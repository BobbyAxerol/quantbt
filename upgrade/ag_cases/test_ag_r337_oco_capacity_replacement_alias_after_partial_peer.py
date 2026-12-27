"""AG337 independent audit: OCO capacity replacement — peer `tp` partially fills
1 of 4 lots at bar 2 (`capacity=1`, retiring OCO alias `sl`). `OrderAction.REPLACE`
FOK (`new`) targets retired alias `sl` at `replace_bar in (2, 3)`, while an
unrelated owner `beta` IOC (`other`, `qty=2`) contends at bar 3 (`budget in (1, 2)`).
Verifies exact integer `reject_code` (`[3]`), FIFO fill order, fees, equity,
`working_qty=0`, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (32 cases): backend in (python, rust), version in (4, 5),
    sign in (1, -1), replace_bar in (2, 3), budget in (1, 2).
  - H2 [regression, ENGINE] (4 cases): `test_atomic_replacement_contends_with_an_unrelated_ioc`
    subset (backend in (python, rust), budget in (1, 3), version=4, sign=1, profit=True).
  - H3 [new, GUARD] (2 cases): non-owner `beta` `OrderAction.REPLACE` FOK targeting
    `alpha`'s live `tp` is rejected without disturbing `tp` (backend in (python, rust)).

Seed: 20261337.
Route: event_driven_chronological (python & rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261337


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "reject_codes", "final_pos", "fees", "equity", "working_sum"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("replace_bar", [2, 3])
@pytest.mark.parametrize("budget", [1, 2])
def test_ag337_h1_replace_retired_oco_alias_after_partial_peer(
    request, backend: str, version: int, sign: int, replace_bar: int, budget: int
):
    px_tp = 100 + sign * 10
    data = _market(*[(v, v, v, v) for v in (100, 100, px_tp, px_tp, px_tp)])
    op, cl = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common = dict(side=cl, qty=4.0, reduce_only=True, oco_group_id="protected", strategy_id="alpha")
    orders = [
        _command(data, 1, "entry", side=op, qty=4.0, strategy_id="alpha"),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=px_tp, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=100 - sign * 5, **common),
        _command(
            data, replace_bar, "new", action=OrderAction.REPLACE, target_order_id="sl",
            tif=TimeInForce.FOK, **common,
        ),
        _command(
            data, 3, "other", side=cl, qty=2.0, reduce_only=True,
            tif=TimeInForce.IOC, strategy_id="beta",
        ),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 4, 1, budget, 4), fee=1 / 128)
    rem3 = 3 - budget
    exp_fills = [
        ["entry", 4.0, 100.0],
        ["tp", 1.0, float(px_tp)],
        ["tp", float(budget), float(px_tp)],
        ["tp", float(rem3), float(px_tp)],
    ]
    exp_fee = sum(q * p for _, q, p in exp_fills) / 128.0
    exp_eq = 1000.0 + sign * 4.0 * (px_tp - 100.0) - exp_fee
    ev = out.metadata["chronology_lifecycle_v1"]
    got = {
        "fills": [[f.order_id, float(f.qty), float(f.price)] for f in out.fills],
        "reject_codes": [int(c) for c in ev.loc[ev.event_name == "reject", "reject_code"].tolist()],
        "final_pos": float(out.positions.iloc[-1, 0]),
        "fees": round(float(out.fees.sum()), 12),
        "equity": round(float(out.equity.iloc[-1]), 12),
        "working_sum": float(_commands(out)["working_qty"].sum()),
    }
    exp = {
        "fills": exp_fills,
        "reject_codes": [3],
        "final_pos": 0.0,
        "fees": round(exp_fee, 12),
        "equity": round(exp_eq, 12),
        "working_sum": 0.0,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["reject_codes"] = [99]
    assert _first_diff(bad, exp) == "reject_codes"

    _record(
        {
            "round": "AG337",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "backend": backend,
                "clock": f"V{version}",
                "sign": sign,
                "replace_bar": replace_bar,
                "budget": budget,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("budget", [1, 3])
def test_ag337_h2_reg_atomic_replacement_ioc(request, backend: str, budget: int):
    px = 112
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, px, px)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, **common),
        _command(
            data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp",
            tif=TimeInForce.FOK, **common,
        ),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, 4, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    expected = [("entry", 3, 100)]
    if budget >= 3:
        expected.append(("new", 3, 100))
    else:
        expected.extend([("other", 1, 100), ("tp", 2, px)])
    assert [(row.order_id, row.qty, row.price) for row in out.fills] == expected
    assert out.positions.iloc[-1, 0] == 0
    _record(
        {
            "round": "AG337",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "budget": budget},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag337_h3_non_owner_replace_rejected(request, backend: str):
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0, strategy_id="alpha"),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, strategy_id="alpha", **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, strategy_id="alpha", **common),
        _command(
            data, 2, "bad_rep", action=OrderAction.REPLACE, target_order_id="tp",
            tif=TimeInForce.FOK, strategy_id="beta", **common,
        ),
    ]
    out = _run(data, orders, 4, backend, capacity=(0, 3, 3, 3, 3), fee=1 / 128)
    assert [(row.order_id, float(row.qty), float(row.price)) for row in out.fills] == [
        ("entry", 3.0, 100.0),
        ("tp", 3.0, 112.0),
    ]
    ev = out.metadata["chronology_lifecycle_v1"]
    assert ev.event_name.tolist().count("reject") == 1
    _record(
        {
            "round": "AG337",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
        }
    )
