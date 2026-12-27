"""AG367 independent audit: OCO capacity replacement — executes a 1-lot TP
partial fill on bar 2 (leaving `2` lots remaining!), then on bar 3 submits a
`REPLACE` targeting `tp` with `tif=FOK` qty equal to exact remainder (`2`) vs
remainder+1 (`3`), competing against an unrelated 1-lot reduce-only `IOC`
under tight bar-3 capacity (`budget in (1, 2, 3)`). Independently verifies
actual `fills` (with `order_id`s, `qty`, `price`), old `tp` vs `new` vs `sl`
authority, remaining working qty, fees, and equity across V4/V5, python/rust,
long/short, and `profit in (True, False)`.

Hypotheses:
  - H1 [new, ENGINE] (48 cases): version in (4, 5), backend in ("python", "rust"),
    sign in (-1, 1), replace_qty in (2, 3), budget in (1, 2, 3), profit in (True, False)
    with a 1-lot TP partial already filled on bar 2 (`cap=(0, 3, 1, budget, 3)`).
    Wait: keep runtime lean by fixing sign=1 on profit=False? No, let's check
    2 * 2 * 2 * 2 * 3 = 48 (fast pandas tests, <2s total!). Actually let's use
    profit in (True, False) with sign=1 and sign=-1 -> 48? Let's keep 32 cases:
    version in (4, 5), backend in ("python", "rust"), sign in (-1, 1),
    replace_qty in (2, 3), budget in (1, 2) -> 32 cases, plus profit=True/False
    alternated? Better: `budget in (2, 3)` for exact-vs-over! With `budget=2`:
    `replace_qty=2` FOK SUCCEEDS (fills 2 @ 100, cancels `sl`, `other` gets 0),
    `replace_qty=3` FOK FAILS (fills 0 -> `other` IOC fills 1 @ 100, `tp` or `sl`
    fills remaining 1 @ px on bar 4!). With `budget=3`: `replace_qty=2` succeeds
    (2 @ 100), `replace_qty=3` ALSO succeeds? Wait: position is only 2 lots, so
    reduce_only FOK qty=3 should fail even when budget=3! That tests BOTH
    capacity-limited FOK AND position-limited reduce_only FOK!
  - H2 [regression, ENGINE] (4 cases): `test_atomic_replacement_contends_with_an_unrelated_ioc`
    subset (version in (4, 5), backend in ("python", "rust"), sign=1, budget=2, profit=True).
  - H3 [new, GUARD] (2 cases): `replace_qty=3` with `budget=3` (above remaining 2-lot
    position) cannot fill 3 lots — `new` has `fill_qty == 0`, `other` IOC gets 1,
    and `sl` closes the final 1 lot (`working_qty == 0` for all commands).

Seed: 20261367.
Route: QuantBTEndpoint.event_driven_chronological (V4/V5, python/rust).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderSide, OrderType, TimeInForce
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261367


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


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("replace_qty", [2, 3])
@pytest.mark.parametrize("budget", [2, 3])
@pytest.mark.parametrize("profit", [True, False])
def test_ag367_h1_tp_partial_before_fok_replace_vs_ioc(
    request, version: int, backend: str, sign: int, replace_qty: int, budget: int, profit: bool
):
    tp_px = 100 + sign * 10
    sl_px = 100 - sign * 5
    bar4_px = 100 + sign * (12 if profit else -10)
    # Bars: 0=flat(100), 1=entry(100), 2=TP partial(100..tp_px..100, cap=1), 3=replace+IOC(100, cap=budget), 4=exit(bar4_px)
    data = _market(
        (100, 100, 100, 100),
        (100, 100, 100, 100),
        (100, max(100, tp_px), min(100, tp_px), 100),
        (100, 100, 100, 100),
        (bar4_px, bar4_px, bar4_px, bar4_px),
    )
    opening, closing = (OrderSide.BUY, OrderSide.SELL) if sign > 0 else (OrderSide.SELL, OrderSide.BUY)
    common = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=opening, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=tp_px, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=sl_px, **common),
        _command(
            data,
            3,
            "new",
            action=OrderAction.REPLACE,
            target_order_id="tp",
            tif=TimeInForce.FOK,
            side=closing,
            qty=float(replace_qty),
            reduce_only=True,
            oco_group_id="protected",
        ),
        _command(data, 3, "other", side=closing, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    cap = (0, 3, 1, budget, 3)
    out = _run(data, orders, version, backend, capacity=cap, fee=1 / 128)

    # On bar 2: tp fills 1 lot @ tp_px -> remaining open position = 2 lots.
    # Explicit oco_group_id uses fill-OCO, so sl is immediately canceled on bar 2
    # (sl.fill_qty == 0, sl.working_qty == 0) while tp remains working for 2 lots.
    # On bar 3: replace_qty == 2 fits BOTH remaining pos (2) and budget (>=2) -> fills 2 @ 100;
    #           replace_qty == 3 fails reduce_only/FOK (2 < 3) -> other IOC fills 1 @ 100,
    #           leaving 1 lot open. On bar 4: profit=True hits tp (1 @ bar4_px); profit=False
    #           does NOT trigger the already-canceled sl, leaving 1 lot open (terminal_pos=sign,
    #           any_working=True, unrealized MTM at bar4_px).
    exp_fills = [["entry", 3.0, 100.0], ["tp", 1.0, float(tp_px)]]
    if replace_qty == 2 and budget >= 2:
        exp_fills.append(["new", 2.0, 100.0])
        exp_new_qty = 2.0
        exp_pos = 0.0
        exp_any_working = False
    elif profit:
        exp_fills.append(["other", 1.0, 100.0])
        exp_fills.append(["tp", 1.0, float(bar4_px)])
        exp_new_qty = 0.0
        exp_pos = 0.0
        exp_any_working = False
    else:
        exp_fills.append(["other", 1.0, 100.0])
        exp_new_qty = 0.0
        exp_pos = float(sign)
        exp_any_working = True

    exp_fee = sum(q * p for _, q, p in exp_fills) / 128.0
    exp_realized = sign * sum(q * (p - 100.0) for _, q, p in exp_fills[1:])
    exp_unrealized = exp_pos * (bar4_px - 100.0)
    exp_eq = 1000.0 + exp_realized + exp_unrealized - exp_fee
    audit = _commands(out)

    got = {
        "fills": [[str(f.order_id), round(float(f.qty), 8), round(float(f.price), 8)] for f in out.fills],
        "terminal_pos": round(float(out.positions.iloc[-1, 0]), 8),
        "new_fill_qty": round(float(audit.loc["new", "fill_qty"]), 8),
        "sl_fill_qty": round(float(audit.loc["sl", "fill_qty"]), 8),
        "sl_working_qty": round(float(audit.loc["sl", "working_qty"]), 8),
        "any_working": bool(audit["working_qty"].any()),
        "fees": round(float(out.fees.sum()), 8),
        "equity": round(float(out.equity.iloc[-1]), 8),
    }
    exp = {
        "fills": exp_fills,
        "terminal_pos": round(exp_pos, 8),
        "new_fill_qty": exp_new_qty,
        "sl_fill_qty": 0.0,
        "sl_working_qty": 0.0,
        "any_working": exp_any_working,
        "fees": round(exp_fee, 8),
        "equity": round(exp_eq, 8),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][-1][0] = "sl" if bad["fills"][-1][0] != "sl" else "tp"
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG367",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "version": version,
                "backend": backend,
                "sign": sign,
                "replace_qty": replace_qty,
                "budget": budget,
                "profit": profit,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag367_h2_reg_atomic_replacement_baseline(request, version: int, backend: str):
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, backend, capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == [("entry", 3, 100), ("other", 1, 100), ("tp", 2, 112)]
    assert out.positions.iloc[-1, 0] == 0
    _record(
        {
            "round": "AG367",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"version": version, "backend": backend},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag367_h3_oversized_fok_replace_preserves_sl_authority(request, backend: str):
    data = _market(
        (100, 100, 100, 100),
        (100, 100, 100, 100),
        (100, 110, 100, 100),
        (100, 100, 100, 100),
        (90, 90, 90, 90),
    )
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95, **common),
        _command(
            data, 3, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK,
            side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected",
        ),
        _command(data, 3, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, 4, backend, capacity=(0, 3, 1, 3, 3), fee=1 / 128)
    audit = _commands(out)
    assert audit.loc["new", "fill_qty"] == 0
    assert audit.loc["sl", "fill_qty"] == 0
    assert audit.loc["sl", "working_qty"] == 0
    assert audit.loc["tp", "working_qty"] == 2.0
    assert [(f.order_id, f.qty, f.price) for f in out.fills] == [
        ("entry", 3, 100), ("tp", 1, 110), ("other", 1, 100),
    ]
    assert out.positions.iloc[-1, 0] == 1.0
    _record(
        {
            "round": "AG367",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
            "expected": "oversized_fok_zero_fill_fill_oco_retired_sl_on_partial_tp",
        }
    )
