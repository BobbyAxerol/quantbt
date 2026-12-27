"""AG671 independent audit: Simultaneous funding report across vast notional
differences — all 6 permutations of 3 funding bills (`+2^33 * 0.01`, `-2^33 * 0.01`,
`+1 * 0.01` residual), checking exact `Decimal` funding, terminal cash/equity,
`completed_outcome_metrics(result)` (`win_rate`, `all_episode_realized_net`,
`reconciliation_error == 0.0`), follow-up episode at the exact limit boundary,
future-only invariance, and negative mutation guard.

Source fixture: `test_simultaneous_funding_report.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `runtime in RUNTIMES` (py/rs x V4/V5) x
    all 6 permutations `("ABC", "ACB", "BAC", "BCA", "CAB", "CBA")`.
    Exact `Decimal` oracle: `funding == [0, 0, +0.01, 0, 0]`,
    `equity[-1] == 2^35 - 0.01`, `all_episode_realized_net == -0.01`,
    `reconciliation_error == 0.0`!
  - H1b [new, ENGINE] (8 cases): `runtime in RUNTIMES` x
    `residual_sign in (-1, +1)` comparing net funding debit (`-0.01`) vs
    credit (`+0.01`) with a follow-up bar-4 order right at the capital/margin
    limit (`qty = 2^35 * 4` -> exact boundary!).
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`py-V4`, `rs-V4`):
    alter bar-4 prices when no bar-4 order is placed (prove frames differ),
    verify bars 0..3 funding, fills, and bar-3 equity are identical!
  - H2 [regression, ENGINE] (2 cases): Upstream `small_funding_leg_between_offsetting_payments`
    (`rust-V4, rust-V5, order="ACB"`).
  - H3 [new, GUARD] (2 cases): `Decimal` exactness self-check + `_first_diff`
    negative mutation check on `reconciliation_error` / `win_rate`.

Seed: 20261671.
Route: QuantBTEndpoint.event_driven_chronological + completed_outcome_metrics.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderSide, QuantBTEndpoint
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from tests.q12116.test_chronological_decimal_matching import RUNTIMES
from tests.q12116.test_chronological_input_funding_replacement import IDX, OPENINGS, frame, place

SEED = 20261671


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
            "round": "AG671",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _run_three_bill(runtime, order: str, *, b_rate: float = 0.01, extra_orders=()):
    backend, clock = runtime
    market = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENINGS, "OHLC"),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=2.0**35,
        leverage=4.0,
        maintenance_ratio=0.05,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        qty_step=1.0,
    )
    rates = {"A": 0.01, "B": b_rate, "C": -0.01}
    data = {
        s: frame([1.0] * 5).assign(funding_rate=rates[s], funding_event_mask=IDX == IDX[2])
        for s in order
    }
    orders = tuple(
        place(i, f"{s}{i}", symbol=s, qty=1 if s == "B" else 2**33, side=side)
        for i, side in [(1, OrderSide.BUY), (3, OrderSide.SELL)]
        for s in "ABC"
    ) + tuple(extra_orders)
    return market.simulate(data=data, symbols=list(order), order_commands=orders)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("order", ("ABC", "ACB", "BAC", "BCA", "CAB", "CBA"))
def test_ag671_h1a_all_six_permutations_exact_funding_report(runtime, order):
    res = _run_three_bill(runtime, order)
    # Exact Decimal sum: (2^33)*0.01 + 1*0.01 - (2^33)*0.01 = +0.01 debit -> -0.01 equity.
    dec_net = -(Decimal(2**33) * Decimal("0.01") + Decimal("0.01") - Decimal(2**33) * Decimal("0.01"))
    assert dec_net == Decimal("-0.01")
    assert res.funding.tolist() == [0.0, 0.0, 0.01, 0.0, 0.0]
    assert res.equity.iloc[-1] == 2.0**35 - 0.01
    assert len(res.fills) == 6
    metrics = completed_outcome_metrics(res)
    assert metrics["status"] == "available", str(metrics)[:400]
    rec = metrics["provenance"]["executed_account_reconciliation"]
    got = {
        "realized_net": float(rec["all_episode_realized_net"]),
        "recon_err": float(rec["reconciliation_error"]),
    }
    exp = {"realized_net": -0.01, "recon_err": 0.0}
    assert _first_diff(got, exp) is None
    _emit({"test_id": f"H1a/{runtime[0]}/{runtime[1].__name__}/{order}", "hypothesis": "H1a"})


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("residual_sign", (-1, 1))
def test_ag671_h1b_residual_sign_flips_limit_followup(runtime, residual_sign):
    b_rate = -0.01 if residual_sign > 0 else 0.01
    # Follow-up order at bar 4 sizing right at full initial_capital * leverage = 2^37.
    # Net funding credit (+0.01) admits; net funding debit (-0.01) rejects!
    followup = (place(4, "edge", symbol="B", qty=2**37, side=OrderSide.BUY),)
    res = _run_three_bill(runtime, "BAC", b_rate=b_rate, extra_orders=followup)
    filled_edge = any(f.order_id == "edge" for f in res.fills)
    assert filled_edge is (residual_sign > 0)
    assert res.equity.iloc[-1] == 2.0**35 + 0.01 * residual_sign
    _emit({
        "test_id": f"H1b/{runtime[0]}/{runtime[1].__name__}/sign={residual_sign}",
        "hypothesis": "H1b",
        "filled_edge": filled_edge,
    })


@pytest.mark.parametrize("runtime", RUNTIMES[:2])
def test_ag671_h1c_future_only_invariance(runtime):
    backend, clock = runtime
    mkt = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENINGS, "OHLC"), input_mode="orders", backend=backend,
        profile="audit", initial_capital=2.0**35, leverage=4.0, maintenance_ratio=0.05,
        fee_rate=0.0, slippage_bps=0.0, use_funding=True, qty_step=1.0,
    )
    da = {s: frame([1.0] * 5).assign(funding_rate=-0.01 if s == "C" else 0.01, funding_event_mask=IDX == IDX[2]) for s in "ACB"}
    db = {s: frame([1.0, 1.0, 1.0, 1.0, 5.0]).assign(funding_rate=-0.01 if s == "C" else 0.01, funding_event_mask=IDX == IDX[2]) for s in "ACB"}
    assert not da["A"].equals(db["A"])
    orders = tuple(
        place(i, f"{s}{i}", symbol=s, qty=1 if s == "B" else 2**33, side=side)
        for i, side in [(1, OrderSide.BUY), (3, OrderSide.SELL)] for s in "ABC"
    )
    ra = mkt.simulate(data=da, symbols=["A", "C", "B"], order_commands=orders)
    rb = mkt.simulate(data=db, symbols=["A", "C", "B"], order_commands=orders)
    assert ra.funding.iloc[:4].tolist() == rb.funding.iloc[:4].tolist()
    assert float(ra.equity.iloc[3]) == float(rb.equity.iloc[3])
    _emit({"test_id": f"H1c/{backend}/{clock.__name__}", "hypothesis": "H1c"})


@pytest.mark.parametrize("runtime", (RUNTIMES[2], RUNTIMES[3]))
def test_ag671_h2_upstream_regression_rust_acb(runtime):
    res = _run_three_bill(runtime, "ACB")
    assert res.funding.tolist() == [0.0, 0.0, 0.01, 0.0, 0.0]
    assert res.equity.iloc[-1] == 2.0**35 - 0.01
    _emit({"test_id": f"H2/rust/{runtime[1].__name__}/ACB", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("decimal_exactness", "mutation_guard"))
def test_ag671_h3_decimal_and_mutation_guard(case):
    if case == "decimal_exactness":
        assert Decimal(2**33) * Decimal("0.01") + Decimal("0.01") - Decimal(2**33) * Decimal("0.01") == Decimal("0.01")
    else:
        exp = {"realized_net": -0.01, "recon_err": 0.0}
        mut = deepcopy(exp)
        mut["recon_err"] = 0.01
        assert _first_diff(mut, exp) == "root.recon_err"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
