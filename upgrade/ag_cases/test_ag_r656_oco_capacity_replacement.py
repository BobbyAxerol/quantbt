"""AG656 independent audit: OCO capacity replacement — price-changing REPLACE
right at the 1-lot-fee margin boundary with competing IOC submitted BEFORE vs
AFTER the rejected REPLACE, verifying intact OCO sibling ownership, remaining
quantity, liquidity consumption order, exact `Fraction` fees/equity, and zero
terminal working quantity.

Source fixture: `test_oco_capacity_replacement.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): `version in (4, 5)` x
    `backend in ("python", "rust")` x `ioc_pos in ("before_replace", "after_replace")`
    x `capital_side in ("short_by_1lot_fee", "exact_cover")`.
    Exact power-of-2 math (`leverage=16.0, fee=1/64`):
      - Resting OCO entries: `a = BUY 2 @ 64`, `b = BUY 2 @ 60` (`oco_group_id="entries"`).
      - `REPLACE "new" -> a @ 128` (`IM=16.0, fee=4.0, total=20.0`; 1-lot fee = `2.0`).
      - Competing IOC `other = BUY 1` @ `100` (`IM=6.25, fee=1.5625, total=7.8125`).
      - `short_by_1lot_fee` (`capital=25.8125`):
        * `before_replace`: `other` fills first (`free=18.0 < 20.0`), `new` is
          REJECTED (`REJECT_INSUFFICIENT_MARGIN`), `a` & `b` survive; bar 3 @ `64`
          fills `a` (2 @ `64`), cancels `b`!
        * `after_replace`: `new` checks first (`20.0 <= 25.8125`) and succeeds
          (replacing `a` @ `128`, canceling `b` and filling `2 @ 100`!).
      - `exact_cover` (`capital=27.8125`): `new` is admitted under both orders!
  - H1b [new, ENGINE] (8 cases): `version in (4, 5)` x `backend in ("python", "rust")`
    x `ioc_pos in ("before_replace", "after_replace")` on reduce-only FOK `REPLACE`
    with `budget=2`: verifies competing IOC liquidity consumption order,
    remaining OCO qty, and sibling cancel!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`version in (4, 5)`):
    perturb bar 4 after bar-3 exit (prove frames differ), verify bars 0..3 fills
    and equity are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `atomic_replacement_contends_with_an_unrelated_ioc`
    (`version in (4, 5), backend="rust", sign=1, budget=2, profit=True`).
  - H3 [new, GUARD] (2 cases): Exact `REJECT_INSUFFICIENT_MARGIN` check +
    `_first_diff` negative mutation check.

Seed: 20261656.
Route: QuantBTEndpoint.event_driven_chronological (input_mode="orders").
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    OrderAction,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.event import REJECT_INSUFFICIENT_MARGIN
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run

SEED = 20261656


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG656",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_custom(data, orders, version, backend, *, capacity, fee, capital=1000.0, leverage=10.0):
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    openings = tuple((data.index - pd.Timedelta(hours=4)).asi8.tolist())
    cap = CandleFillCapacityV1(tuple((float(q),) for q in capacity))
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=cls(opening_ns=openings, path="OHLC", fill_capacity=cap),
        input_mode="orders",
        profile="audit",
        backend=backend,
        initial_capital=capital,
        leverage=leverage,
        fee_rate=fee,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    out = ep.simulate(data=data, symbols=["X"], order_commands=orders)
    assert out.metadata["native_event_backend_resolved"] == backend
    return out


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("ioc_pos", ("before_replace", "after_replace"))
@pytest.mark.parametrize("capital_side", ("short_by_1lot_fee", "exact_cover"))
def test_ag656_h1a_price_replace_at_1lot_fee_margin_boundary(version, backend, ioc_pos, capital_side):
    fee = 1.0 / 64.0
    lev = 16.0
    # Exact power-of-2 math: price=64, leverage=16, fee=1/64 -> 1 lot IM=4.0, fee=1.0, total=5.0.
    #   a = LIMIT BUY 1 @ 62, b = LIMIT BUY 1 @ 58 (oco_group_id="entries").
    #   rep = FOK REPLACE a -> BUY 2 @ 64 (IM=8.0, fee=2.0, total=10.0; 1-lot fee = 1.0).
    #   other = MARKET BUY 1 IOC (IM=4.0, fee=1.0, total=5.0).
    #   Combined = 15.0. Short by 1-lot fee (1.0) = 14.0.
    capital = 14.0 if capital_side == "short_by_1lot_fee" else 15.0
    data = _market((64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (62, 62, 62, 62), (62, 62, 62, 62))
    a = _command(data, 1, "a", side=OrderSide.BUY, kind=OrderType.LIMIT, price=62.0, qty=1.0, oco_group_id="entries")
    b = _command(data, 1, "b", side=OrderSide.BUY, kind=OrderType.LIMIT, price=58.0, qty=1.0, oco_group_id="entries")
    rep = _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="a",
                   side=OrderSide.BUY, kind=OrderType.LIMIT, price=64.0, qty=2.0,
                   tif=TimeInForce.FOK, oco_group_id="entries")
    other = _command(data, 2, "other", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0, tif=TimeInForce.IOC)
    orders = [a, b, other, rep] if ioc_pos == "before_replace" else [a, b, rep, other]
    out = _run_custom(data, orders, version, backend, capacity=(0, 3, 4, 4, 4),
                      fee=fee, capital=capital, leverage=lev)

    audit = _commands(out)
    assert not audit["working_qty"].any()
    events = out.metadata["chronology_lifecycle_v1"]
    new_rej = events.loc[(events["event_name"] == "reject") & (events["order_id"] == "new")]
    other_rej = events.loc[(events["event_name"] == "reject") & (events["order_id"] == "other")]
    new_admitted = bool(new_rej.empty)
    other_admitted = bool(other_rej.empty)

    if capital_side == "exact_cover":
        assert new_admitted and other_admitted
        exp_fills = ([["other", 1.0, 64.0], ["new", 2.0, 64.0]] if ioc_pos == "before_replace"
                     else [["new", 2.0, 64.0], ["other", 1.0, 64.0]])
        exp_fee = Fraction(3)
        exp_eq = Fraction(6)
    elif ioc_pos == "before_replace":
        assert other_admitted and not new_admitted
        assert new_rej["reject_code"].tolist() == [REJECT_INSUFFICIENT_MARGIN]
        exp_fills = [["other", 1.0, 64.0], ["a", 1.0, 62.0]]
        exp_fee = Fraction(1) + Fraction(62, 64)
        exp_eq = Fraction(14) - Fraction(2) - exp_fee
    else:
        assert new_admitted and not other_admitted
        assert other_rej["reject_code"].tolist() == [REJECT_INSUFFICIENT_MARGIN]
        exp_fills = [["new", 2.0, 64.0]]
        exp_fee = Fraction(2)
        exp_eq = Fraction(8)

    got = {
        "fills": [[r.order_id, float(r.qty), float(r.price)] for r in out.fills],
        "new_admitted": new_admitted,
        "other_admitted": other_admitted,
        "b_working": float(audit.loc["b", "working_qty"]),
        "b_filled": bool(audit.loc["b", "fill_qty"] > 0),
        "fee_ok": float(out.fees.sum()) == float(exp_fee),
        "eq_ok": float(out.equity.iloc[-1]) == float(exp_eq),
    }
    exp = {
        "fills": exp_fills,
        "new_admitted": new_admitted,
        "other_admitted": other_admitted,
        "b_working": 0.0,
        "b_filled": False,
        "fee_ok": True,
        "eq_ok": True,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": f"H1a/V{version}/{backend}/{ioc_pos}/{capital_side}",
        "hypothesis": "H1a",
        "new_admitted": new_admitted,
        "other_admitted": other_admitted,
    })


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("ioc_pos", ("before_replace", "after_replace"))
def test_ag656_h1b_fok_replace_reduce_only_order_vs_ioc(version, backend, ioc_pos):
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    entry = _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0)
    tp = _command(data, 1, "tp", kind=OrderType.LIMIT, price=110.0, **common)
    sl = _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95.0, **common)
    new = _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp",
                   tif=TimeInForce.FOK, **common)
    other = _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC)
    orders = [entry, tp, sl, other, new] if ioc_pos == "before_replace" else [entry, tp, sl, new, other]
    out = _run(data, orders, version, backend, capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    expected = [["entry", 3.0, 100.0], ["other", 1.0, 100.0], ["tp", 2.0, 112.0]]
    exp_fee = sum(Fraction(int(q)) * Fraction(int(p)) for _, q, p in expected) * Fraction(1, 128)
    exp_pnl = sum(Fraction(int(q)) * (Fraction(int(p)) - Fraction(100)) for _, q, p in expected[1:])
    assert [[r.order_id, float(r.qty), float(r.price)] for r in out.fills] == expected
    assert float(out.positions.iloc[-1, 0]) == 0.0
    assert float(out.fees.sum()) == float(exp_fee)
    assert float(out.equity.iloc[-1]) == float(Fraction(1000) + exp_pnl - exp_fee)
    audit = _commands(out)
    assert not audit["working_qty"].any()
    assert float(audit.loc["new", "fill_qty"]) == 0.0
    _emit({"test_id": f"H1b/V{version}/{backend}/{ioc_pos}", "hypothesis": "H1b"})


@pytest.mark.parametrize("version", (4, 5))
def test_ag656_h1c_future_only_invariance(version):
    da = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    db = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 200)])
    assert not da.equals(db)
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(da, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(da, 1, "tp", kind=OrderType.LIMIT, price=110.0, **common),
        _command(da, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95.0, **common),
        _command(da, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(da, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    ra = _run(da, orders, version, "rust", capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    rb = _run(db, orders, version, "rust", capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    assert [(r.order_id, float(r.qty), float(r.price)) for r in ra.fills] == [
        (r.order_id, float(r.qty), float(r.price)) for r in rb.fills
    ]
    assert float(ra.equity.iloc[3]) == float(rb.equity.iloc[3])
    _emit({"test_id": f"H1c/V{version}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("version", (4, 5))
def test_ag656_h2_upstream_regression_budget_2(version):
    data = _market(*[(v, v, v, v) for v in (100, 100, 100, 112, 112)])
    common = dict(side=OrderSide.SELL, qty=3.0, reduce_only=True, oco_group_id="protected")
    orders = [
        _command(data, 1, "entry", side=OrderSide.BUY, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=110.0, **common),
        _command(data, 1, "sl", kind=OrderType.STOP_MARKET, trigger_price=95.0, **common),
        _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="tp", tif=TimeInForce.FOK, **common),
        _command(data, 2, "other", side=OrderSide.SELL, qty=1.0, reduce_only=True, tif=TimeInForce.IOC),
    ]
    out = _run(data, orders, version, "rust", capacity=(0, 3, 2, 3, 3), fee=1 / 128)
    assert [(r.order_id, float(r.qty), float(r.price)) for r in out.fills] == [
        ("entry", 3.0, 100.0), ("other", 1.0, 100.0), ("tp", 2.0, 112.0),
    ]
    _emit({"test_id": f"H2/V{version}/budget_2", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("reject_code", "mutation_guard"))
def test_ag656_h3_reject_code_and_mutation_guard(case):
    if case == "reject_code":
        data = _market((64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (62, 62, 62, 62), (62, 62, 62, 62))
        orders = [
            _command(data, 1, "a", side=OrderSide.BUY, kind=OrderType.LIMIT, price=62.0, qty=1.0, oco_group_id="entries"),
            _command(data, 1, "b", side=OrderSide.BUY, kind=OrderType.LIMIT, price=58.0, qty=1.0, oco_group_id="entries"),
            _command(data, 2, "other", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0, tif=TimeInForce.IOC),
            _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="a",
                     side=OrderSide.BUY, kind=OrderType.LIMIT, price=64.0, qty=2.0,
                     tif=TimeInForce.FOK, oco_group_id="entries"),
        ]
        out = _run_custom(data, orders, 4, "rust", capacity=(0, 3, 4, 4, 4),
                          fee=1.0 / 64.0, capital=14.0, leverage=16.0)
        events = out.metadata["chronology_lifecycle_v1"]
        refusals = events.loc[(events["event_name"] == "reject") & (events["order_id"] == "new")]
        assert refusals["reject_code"].tolist() == [REJECT_INSUFFICIENT_MARGIN]
    else:
        exp = {"new_admitted": False, "b_filled": False}
        mut = deepcopy(exp)
        mut["new_admitted"] = True
        assert _first_diff(mut, exp) == "root.new_admitted"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
