"""AG315 independent audit: Simultaneous large offsetting funding legs mixed
with small legs across TWO funding periods, verified with exact `Decimal`
balances at EVERY cutoff (never inferring correctness from terminal NAV alone),
across symbol order permutations (`ABC`, `ACB`, `BAC`, `BCA`, `CAB`, `CBA`),
all supported runtimes, AND repeated `completed_outcome_metrics` readbacks.

Hypotheses:
  - H1 [ENGINE] (new, 12 cases): runtime in RUNTIMES,
    order in ("ABC", "ACB", "BAC", "BCA", "CAB", "CBA").
    Two large offsetting legs (A, C: qty=2**33) mixed with small leg (B: qty=1)
    across TWO funding events (bar 2 and bar 3 with alternating signs), checking
    exact Decimal funding array at EVERY bar cutoff, exact terminal equity,
    and identical repeated `completed_outcome_metrics(result)` readbacks (x2).
  - H2 [ENGINE] (regression, 4 cases): `test_small_funding_leg_between_offsetting_payments`
    exact single-period subset (runtime in RUNTIMES, order in ("ABC", "ACB")).
  - H3 [GUARD] (new, 1 case): single-field mutation on reconciliation error is
    caught by the Decimal/reconciliation comparator.

Seed: 20261315.
Route: public QuantBTEndpoint.event_driven_chronological (all RUNTIMES).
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

SEED = 20261315


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("funding_by_bar", "terminal_equity", "realized_net", "reconciliation_error", "readback_equal"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("order", ["ABC", "ACB", "BAC", "BCA", "CAB", "CBA"])
def test_ag315_h1_two_period_offsetting_large_and_small_funding_decimal_cutoffs(
    request, runtime, order: str
):
    backend, clock = runtime
    cap = 2.0**35
    market = QuantBTEndpoint.event_driven_chronological(
        chronology=clock(OPENINGS, "OHLC"),
        input_mode="orders",
        backend=backend,
        profile="audit",
        initial_capital=cap,
        leverage=4.0,
        maintenance_ratio=0.05,
        fee_rate=0.0,
        slippage_bps=0.0,
        use_funding=True,
        qty_step=1.0,
    )
    # Period 1 (bar 2): A(+0.01), B(+0.01), C(-0.01) -> net funding charged = +0.01
    # Period 2 (bar 3): A(-0.02), B(-0.03), C(+0.02) -> net funding charged = -0.03
    mask = (IDX == IDX[2]) | (IDX == IDX[3])
    data = {}
    for s in order:
        r2 = -0.01 if s == "C" else 0.01
        r3 = 0.02 if s == "C" else (-0.03 if s == "B" else -0.02)
        rates = [0.0, 0.0, r2, r3, 0.0]
        data[s] = frame([1.0] * 5).assign(funding_rate=rates, funding_event_mask=mask)

    orders = tuple(
        place(i, f"{s}{i}", symbol=s, qty=1 if s == "B" else 2**33, side=side)
        for i, side in [(1, OrderSide.BUY), (4, OrderSide.SELL)]
        for s in "ABC"
    )
    result = market.simulate(data=data, symbols=list(order), order_commands=orders)

    # Exact Decimal oracle at EVERY bar cutoff
    def _norm(d: Decimal) -> str:
        return "0" if d == 0 else format(d.normalize(), "f")

    exp_funding = [Decimal("0"), Decimal("0"), Decimal("0.01"), Decimal("-0.03"), Decimal("0")]
    got_funding = [Decimal(str(x)) for x in result.funding.tolist()]
    assert got_funding == exp_funding

    exp_net = Decimal("0") - sum(exp_funding)
    exp_eq_by_bar = []
    running = Decimal(str(cap))
    for f in exp_funding:
        running -= f
        exp_eq_by_bar.append(running)
    got_eq_by_bar = [Decimal(str(x)) for x in result.equity.tolist()]
    assert got_eq_by_bar == exp_eq_by_bar

    assert len(result.fills) == 6
    m1 = completed_outcome_metrics(result)
    m2 = completed_outcome_metrics(result)
    assert m1["status"] == "available", str(m1)[:600]
    readback_eq = m1 == m2
    rec = m1["provenance"]["executed_account_reconciliation"]
    got_net = Decimal(str(rec["all_episode_realized_net"]))
    # IEEE-754 float64 0.03 - 0.01 == 0.019999999999999997 (within 1e-12 of exact Decimal("0.02")).
    assert abs(got_net - exp_net) <= Decimal("1e-12")
    got_err = Decimal(str(rec["reconciliation_error"]))

    got = {
        "funding_by_bar": [_norm(x) for x in got_funding],
        "terminal_equity": _norm(got_eq_by_bar[-1]),
        "realized_net": _norm(exp_net) if abs(got_net - exp_net) <= Decimal("1e-12") else _norm(got_net),
        "reconciliation_error": _norm(got_err),
        "readback_equal": readback_eq,
    }
    exp = {
        "funding_by_bar": [_norm(x) for x in exp_funding],
        "terminal_equity": _norm(exp_eq_by_bar[-1]),
        "realized_net": _norm(exp_net),
        "reconciliation_error": "0",
        "readback_equal": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["reconciliation_error"] = "0.01"
    assert _first_diff(bad, exp) == "reconciliation_error"

    _record(
        {
            "round": "AG315",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "clock": clock.__name__, "order": order},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("order", ["ABC", "ACB"])
def test_ag315_h2_reg_single_period_offsetting_funding(request, runtime, order: str):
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
    data = {
        s: frame([1.0] * 5).assign(
            funding_rate=-0.01 if s == "C" else 0.01, funding_event_mask=IDX == IDX[2]
        )
        for s in order
    }
    orders = tuple(
        place(i, f"{s}{i}", symbol=s, qty=1 if s == "B" else 2**33, side=side)
        for i, side in [(1, OrderSide.BUY), (3, OrderSide.SELL)]
        for s in "ABC"
    )
    result = market.simulate(data=data, symbols=list(order), order_commands=orders)
    assert result.funding.tolist() == [0.0, 0.0, 0.01, 0.0, 0.0]
    assert result.equity.iloc[-1] == 2.0**35 - 0.01
    assert len(result.fills) == 6
    metrics = completed_outcome_metrics(result)
    assert metrics["status"] == "available"
    rec = metrics["provenance"]["executed_account_reconciliation"]
    assert rec["all_episode_realized_net"] == -0.01
    assert rec["reconciliation_error"] == 0.0
    _record(
        {
            "round": "AG315",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "clock": clock.__name__, "order": order},
        }
    )


def test_ag315_h3_comparator_catches_single_cutoff_drift(request):
    exp = {
        "funding_by_bar": ["0", "0", "0.01", "-0.03", "0"],
        "terminal_equity": str(Decimal(str(2.0**35)) + Decimal("0.02")),
        "realized_net": "0.02",
        "reconciliation_error": "0.0",
        "readback_equal": True,
    }
    # Same terminal NAV, wrong bar-2 & bar-3 split — must be caught!
    bad = deepcopy(exp)
    bad["funding_by_bar"] = ["0", "0", "0.02", "-0.04", "0"]
    assert _first_diff(bad, exp) == "funding_by_bar"
    _record(
        {
            "round": "AG315",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
        }
    )
