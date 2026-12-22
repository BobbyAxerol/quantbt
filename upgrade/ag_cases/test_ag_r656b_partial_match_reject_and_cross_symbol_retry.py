"""AG656-B independent audit on candidate `b0da76d4/a4da3cbe` (`CANDIDATE_WR_ARTIFACT_VI.md`):
Match-time rejection AFTER a partial fill AND competing retry across a SECOND
symbol `"Y"` sharing the same account margin pool. Distinguishes initial `qty`,
executed `fill_qty`, and residual `working_qty` explicitly — never infers
`working_qty` from equity!

Hypotheses:
  - H1a [new, ENGINE] (8 cases): `version in (4, 5)` x `backend in ("python", "rust")`
    x `retry_mode in ("no_retry", "retry_same_bar_next_seq")`.
    Exact power-of-2 math (`leverage=16.0, fee=1/64, price=64`):
      - Single-symbol partial fill then match-time cancel/reject of IOC remainder:
        * `a = LIMIT BUY 1 @ 62` rests on bar 1 (reserves `IM=3.875 + fee=62/64`).
        * `other = MARKET BUY 3 IOC` arrives on bar 2 with `capacity=1` (fills
          `fill_qty=1.0`, remaining `2.0` canceled/rejected!).
        * Verify `qty == 3.0`, `fill_qty == 1.0`, **`working_qty == 0.0`**, AND
          if `retry` submits `other2 = MARKET BUY 1 IOC` on bar 3 with insufficient
          margin, verify `other2` is `REJECTED` with `fill_qty == 0.0`,
          **`working_qty == 0.0`**!
  - H1b [new, ENGINE] (4 cases): `version in (4, 5)` x `backend in ("python", "rust")`
    Cross-symbol contention (`symbols=["X", "Y"]`):
      - On `"X"`: `a = LIMIT BUY 1 @ 62`, `b = LIMIT BUY 1 @ 58` (`oco_group_id="entries"`),
        `rep = FOK REPLACE a -> BUY 2 @ 64` (`total=10.0`).
      - On `"Y"`: `other_y = MARKET BUY 1 IOC` (`price=64`, `total=5.0`).
      - With `capital=14.0` (`short by 1-lot fee`): `rep` consumes `10.0`, leaving
        `4.0 < 5.0`, so `other_y` on `"Y"` is placed (`ACTIVE`) then match-time
        `REJECTED` (`REJECT_INSUFFICIENT_MARGIN`)!
      - Verify `other_y`: `qty == 1.0`, `fill_qty == 0.0`, **`working_qty == 0.0`**,
        `command_outcome` matches receipt, and zero working qty on `"X"` and `"Y"`.
  - H2 [regression, ENGINE] (2 cases): Exact `AG656` `before_replace` / `short_by_1lot_fee`
    control (`version in (4, 5), backend="rust"`).
  - H3 [new, GUARD] (2 cases): Explicit lifecycle schema check (reports missing
    fields instead of guessing) + `_first_diff` negative mutation guard.

Seed: 202616562.
Route: QuantBTEndpoint.event_driven_chronological (input_mode="orders").
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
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
from tests.q12116.test_r3_b_chronology import _command, _commands, _market

SEED = 202616562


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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG656-B",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _run_multi(data, symbols, orders, version, backend, *, capacity, fee, capital=1000.0, leverage=16.0):
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    ref = data[symbols[0]] if isinstance(data, dict) else data
    openings = tuple((ref.index - pd.Timedelta(hours=4)).asi8.tolist())
    cap = CandleFillCapacityV1(capacity)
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
    out = ep.simulate(data=data, symbols=symbols, order_commands=orders)
    assert out.metadata["native_event_backend_resolved"] == backend
    return out


def _two_sym_market():
    x = _market((64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (62, 62, 62, 62), (62, 62, 62, 62))
    y = _market((64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64))
    return {"X": x, "Y": y}


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("retry_mode", ("no_retry", "retry_bar3"))
def test_ag656b_h1a_partial_ioc_and_match_reject_working_qty_zero(version, backend, retry_mode):
    fee = 1.0 / 64.0
    lev = 16.0
    # Capital = 14.0:
    #   bar 2: other (MARKET BUY 3 IOC, capacity=1) fills 1.0 @ 64 (IM=4.0, fee=1.0), remainder 2.0 canceled!
    #   a (LIMIT BUY 1 @ 62) rests and fills on bar 3 @ 62 (IM=3.875, fee=62/64).
    #   If retry_bar3: other2 (MARKET BUY 2 IOC) needs 10.0 > free (9.0 - 4.84375 = 4.15625) -> match REJECT!
    data = _market((64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (62, 62, 62, 62), (62, 62, 62, 62))
    a = _command(data, 1, "a", side=OrderSide.BUY, kind=OrderType.LIMIT, price=62.0, qty=1.0)
    other = _command(data, 2, "other", side=OrderSide.BUY, kind=OrderType.MARKET, qty=3.0, tif=TimeInForce.IOC)
    orders = [a, other]
    if retry_mode == "retry_bar3":
        other2 = _command(data, 3, "other2", side=OrderSide.BUY, kind=OrderType.MARKET, qty=2.0, tif=TimeInForce.IOC)
        orders.append(other2)
    out = _run_multi(
        data, ["X"], orders, version, backend,
        capacity=((0.0,), (1.0,), (1.0,), (4.0,), (4.0,)),
        fee=fee, capital=14.0, leverage=lev,
    )
    audit = _commands(out)
    # Explicit requested_qty / fill_qty / working_qty separation!
    row_other = audit.loc["other"]
    assert float(row_other["requested_qty"]) == 3.0
    assert float(row_other["fill_qty"]) == 1.0
    assert float(row_other["working_qty"]) == 0.0
    if retry_mode == "retry_bar3":
        row_other2 = audit.loc["other2"]
        assert float(row_other2["requested_qty"]) == 2.0
        assert float(row_other2["fill_qty"]) == 0.0
        assert float(row_other2["working_qty"]) == 0.0
        events = out.metadata["chronology_lifecycle_v1"]
        rej2 = events.loc[(events["event_name"] == "reject") & (events["order_id"] == "other2")]
        assert not rej2.empty
        assert rej2["reject_code"].tolist() == [REJECT_INSUFFICIENT_MARGIN]
    assert not audit["working_qty"].any()
    _emit({"test_id": f"H1a/v{version}/{backend}/{retry_mode}", "hypothesis": "H1a"})


@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag656b_h1b_cross_symbol_retry_match_reject_working_qty_zero(version, backend):
    fee = 1.0 / 64.0
    lev = 16.0
    data = _two_sym_market()
    ref = data["X"]
    a = _command(ref, 1, "a", side=OrderSide.BUY, kind=OrderType.LIMIT,
                 price=62.0, qty=1.0, oco_group_id="entries")
    b = _command(ref, 1, "b", side=OrderSide.BUY, kind=OrderType.LIMIT,
                 price=58.0, qty=1.0, oco_group_id="entries")
    rep = _command(ref, 2, "new", action=OrderAction.REPLACE, target_order_id="a",
                   side=OrderSide.BUY, kind=OrderType.LIMIT, price=64.0, qty=2.0,
                   tif=TimeInForce.FOK, oco_group_id="entries")
    other_y = replace(
        _command(ref, 2, "other_y", side=OrderSide.BUY, kind=OrderType.MARKET,
                 qty=1.0, tif=TimeInForce.IOC),
        symbol="Y",
    )
    out = _run_multi(
        data, ["X", "Y"], [a, b, rep, other_y], version, backend,
        capacity=((0.0, 0.0), (3.0, 3.0), (4.0, 4.0), (4.0, 4.0), (4.0, 4.0)),
        fee=fee, capital=14.0, leverage=lev,
    )
    audit = _commands(out)
    assert not audit["working_qty"].any(), f"non-zero working_qty:\n{audit[['command_outcome','requested_qty','fill_qty','working_qty','reject_code']]}"
    row_y = audit.loc["other_y"]
    assert float(row_y["requested_qty"]) == 1.0
    assert float(row_y["fill_qty"]) == 0.0
    assert float(row_y["working_qty"]) == 0.0
    assert int(row_y["reject_code"]) == REJECT_INSUFFICIENT_MARGIN
    events = out.metadata["chronology_lifecycle_v1"]
    rej_y = events.loc[(events["event_name"] == "reject") & (events["order_id"] == "other_y")]
    assert rej_y["reject_code"].tolist() == [REJECT_INSUFFICIENT_MARGIN]
    # Exact Fraction check for `new` (2@64 -> fee=2.0, bar3 mark=62 -> upl=-4.0, eq=8.0)
    assert Fraction(str(float(out.equity.iloc[-1]))) == Fraction(8)
    _emit({"test_id": f"H1b/v{version}/{backend}", "hypothesis": "H1b"})


@pytest.mark.parametrize("version", (4, 5))
def test_ag656b_h2_ag656_regression_before_replace(version):
    fee = 1.0 / 64.0
    lev = 16.0
    data = _market((64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (62, 62, 62, 62), (62, 62, 62, 62))
    a = _command(data, 1, "a", side=OrderSide.BUY, kind=OrderType.LIMIT, price=62.0, qty=1.0, oco_group_id="entries")
    b = _command(data, 1, "b", side=OrderSide.BUY, kind=OrderType.LIMIT, price=58.0, qty=1.0, oco_group_id="entries")
    rep = _command(data, 2, "new", action=OrderAction.REPLACE, target_order_id="a",
                   side=OrderSide.BUY, kind=OrderType.LIMIT, price=64.0, qty=2.0,
                   tif=TimeInForce.FOK, oco_group_id="entries")
    other = _command(data, 2, "other", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0, tif=TimeInForce.IOC)
    out = _run_multi(
        data, ["X"], [a, b, other, rep], version, "rust",
        capacity=((0.0,), (3.0,), (4.0,), (4.0,), (4.0,)),
        fee=fee, capital=14.0, leverage=lev,
    )
    audit = _commands(out)
    assert not audit["working_qty"].any()
    _emit({"test_id": f"H2/v{version}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("required_audit_cols", "mutation_guard"))
def test_ag656b_h3_guards_and_mutation(case):
    if case == "required_audit_cols":
        fee = 1.0 / 64.0
        data = _market((64, 64, 64, 64), (64, 64, 64, 64), (64, 64, 64, 64), (62, 62, 62, 62), (62, 62, 62, 62))
        other = _command(data, 2, "other", side=OrderSide.BUY, kind=OrderType.MARKET, qty=1.0, tif=TimeInForce.IOC)
        out = _run_multi(
            data, ["X"], [other], 4, "rust",
            capacity=((0.0,), (1.0,), (1.0,), (1.0,), (1.0,)),
            fee=fee, capital=14.0, leverage=16.0,
        )
        audit = _commands(out)
        assert audit.index.name == "order_id"
        for col in ("command_outcome", "requested_qty", "fill_qty", "cancelled_qty", "working_qty", "reject_code"):
            assert col in audit.columns, f"missing audit column: {col}"
    else:
        exp = {"qty": 3.0, "fill_qty": 1.0, "working_qty": 0.0}
        mut = deepcopy(exp)
        mut["working_qty"] = 2.0
        assert _first_diff(mut, exp) == "root.working_qty"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
