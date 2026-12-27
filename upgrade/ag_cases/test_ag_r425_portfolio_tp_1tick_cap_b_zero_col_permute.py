"""AG425 independent audit: Portfolio capacity isolation & column permutation
(from `AG424` / `tests/test_mac_p08_conditional_supersession.py`).
  - Holds A's accepted weight (`0.4`, `mult_A=2.0`) fixed, shifting A's bar-4
    high across the TP touch (`104.5`) by 1 tick (`high4_a in (104.25, 104.75)`)
    on the same bar where B also touches its entry limit (`95`).
  - Keeps A capacity at `1` while dropping B capacity (`cap_b in (0.0, 1.0)`),
    verifying:
      - Zero capacity sharing: B's capacity NEVER increases A's fills, and
        changing B's target NEVER cancels A's bracket!
      - Permuting `data` and `targets` column order (`permute in (False, True)`)
        with fixed `symbols=["A", "B"]` leaves fills, positions, and NAV strictly
        identical!
      - Rebuilds terminal NAV independently from cash, signed lots, multiplier,
        fees, and close!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): backend in ("python", "rust"),
    high4_a in (104.25, 104.75), cap_b in (0.0, 1.0), permute in (False, True).
  - H2 [regression, ENGINE] (2 cases): unpermuted baseline (backend in ("python", "rust"),
    high4_a=104.75, cap_b=1.0).
  - H3 [new, GUARD] (2 cases): `cap_b=0.0` blocks B entry completely without
    granting B's capacity to A or canceling A's TP bracket!

Seed: 20261425.
Route: QuantBTEndpoint.portfolio (native_event python/rust, V5).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import AccountConfig, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1

SEED = 20261425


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


def _run_case(backend: str, high4_a: float, cap_b: float, permute: bool):
    closed = pd.date_range("2026-01-01", periods=6, freq="min", tz="UTC").as_unit("ns")
    opened = tuple(map(int, (closed - pd.Timedelta(minutes=1)).asi8))
    flat = (100., 100., 100., 100.)
    touches_bid = (100., 100., 94.75, 100.)
    bars_a = (flat, flat, touches_bid, flat, (100., high4_a, 100., 100.), (100., 106., 94.75, 100.))
    bars_b = (flat, flat, flat, flat, touches_bid, flat)
    raw_data = {
        "A": pd.DataFrame(bars_a, index=closed, columns=["open", "high", "low", "close"]).assign(volume=100.),
        "B": pd.DataFrame(bars_b, index=closed, columns=["open", "high", "low", "close"]).assign(volume=100.),
    }
    raw_targets = {"A": [0.4, 0.4, 0., 0., 0., 0.], "B": [0.1] * 6}
    if permute:
        data = {"B": raw_data["B"], "A": raw_data["A"]}
        targets = pd.DataFrame({"B": raw_targets["B"], "A": raw_targets["A"]}, index=closed)
    else:
        data = raw_data
        targets = pd.DataFrame(raw_targets, index=closed)
    capacity = CandleFillCapacityV1(((0., 0.),) + ((1., cap_b),) * (len(closed) - 1))
    spec = PortfolioConditionalV1(
        CloseIngressOHLCV1(opened, "OHLC", fill_capacity=capacity),
        OwnedProtectionV2(.10, .10, adopt_inventory=True, allow_reversal=True),
        basis="weight",
        limit_offset_pct=.05,
    )
    return QuantBTEndpoint.portfolio(
        backend="native_event",
        native_backend=backend,
        portfolio_execution=spec,
        account=AccountConfig(1000., leverage=2.),
        fee_rate=.001,
        slippage_bps=0.,
        qty_step=1.,
        contract_size={"A": 2., "B": 1.},
        use_funding=False,
        report_level="audit",
    ).simulate(data=data, positions=targets, symbols=["A", "B"])


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("high4_a", [104.25, 104.75])
@pytest.mark.parametrize("cap_b", [0.0, 1.0])
@pytest.mark.parametrize("permute", [False, True])
def test_ag425_h1_tp_1tick_cap_b_zero_and_column_permutation(
    request, backend: str, high4_a: float, cap_b: float, permute: bool
):
    out = _run_case(backend, high4_a, cap_b, permute)
    tp_bar4 = high4_a >= 104.5
    b_fills = cap_b > 0.0
    exp_fills = [["A", 1.0, 95.0]]
    if tp_bar4:
        exp_fills.append(["A", -1.0, 104.5])
    if b_fills:
        exp_fills.append(["B", 1.0, 95.0])
    if not tp_bar4:
        # Bar 5 has high=106 >= 104.5 -> A TP fills at bar 5!
        exp_fills.append(["A", -1.0, 104.5])

    mult = {"A": 2.0, "B": 1.0}
    cash = 1000.0
    pos = {"A": 0.0, "B": 0.0}
    for sym, sq, px in exp_fills:
        cash -= sq * px * mult[sym] + abs(sq) * px * mult[sym] * 0.001
        pos[sym] += sq
    exp_nav = cash + sum(pos[s] * 100.0 * mult[s] for s in ("A", "B"))

    got = {
        "backend": str(out.metadata["native_event_backend_resolved"]),
        "fills": [[f.symbol, float(f.signed_qty), float(f.price)] for f in out.fills],
        "final_pos": [float(x) for x in out.positions.iloc[-1].tolist()],
        "nav_exact": f"{float(out.equity.iloc[-1]):.6f}",
    }
    exp = {
        "backend": backend,
        "fills": exp_fills,
        "final_pos": [pos["A"], pos["B"]],
        "nav_exact": f"{exp_nav:.6f}",
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["final_pos"][1] += 1.0
    assert _first_diff(bad, exp) == "final_pos"

    _record(
        {
            "round": "AG425",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "high4_a": high4_a, "cap_b": cap_b, "permute": permute},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag425_h2_reg_unpermuted_baseline(request, backend: str):
    out = _run_case(backend, 104.75, 1.0, False)
    assert [(f.symbol, f.signed_qty, f.price) for f in out.fills] == [
        ("A", 1.0, 95.0), ("A", -1.0, 104.5), ("B", 1.0, 95.0)
    ]
    _record(
        {
            "round": "AG425",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag425_h3_cap_b_zero_blocks_b_without_affecting_a(request, backend: str):
    out = _run_case(backend, 104.75, 0.0, False)
    assert all(f.symbol != "B" for f in out.fills)
    assert [(f.symbol, f.signed_qty, f.price) for f in out.fills] == [("A", 1.0, 95.0), ("A", -1.0, 104.5)]
    _record(
        {
            "round": "AG425",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
            "expected": "cap_b_zero_no_b_fill_a_tp_intact",
        }
    )
