"""AG424 independent audit: Public `QuantBTEndpoint.portfolio` conditional
supersession with `basis='weight'`, non-unit `contract_size` (`A: 2.0, B: 1.0`),
and discrete `qty_step=1.0` (from `tests/test_mac_p08_conditional_supersession.py`
& `AG375`).
  - With `initial_capital=1000`, `price=100`, `mult_A=2.0`, `weight_A=0.4`:
    target quantity at admission = `floor((1000 * 0.4) / (100 * 2.0)) = 2` lots!
    (At `limit_offset_pct=0.05`, limit price is `95`, NOT `100` -> reference price
    at admission frontier is `100`, so `floor(400/200) = 2` lots; `capacity=1` on
    bar 2 fills only `1` lot leaving `1` lot working!).
  - Compares **holding** A's weight (`0.4 -> 0.4`) vs **superseding** A to zero
    (`0.4 -> 0.0`), while B enters at bar 4 (`weight_B=0.1` -> `1` lot @ `95`!)
    and reprices/supersedes after admission!
  - Checks `canceled_qty`, `working_qty`, fills/prices/fees, two-symbol NAV,
    `native_event_backend_resolved`, and clock V4/V5 on BOTH `python` and `rust`!
  - Tagged `ENGINE` because it executes the real public `QuantBTEndpoint.portfolio`!

Hypotheses:
  - H1 [new, ENGINE] (8 cases): backend in ("python", "rust"), (clock, ingress) in
    ((V4, "OPEN"), (V5, "CLOSE")), supersede_a in (False, True).
  - H2 [regression, ENGINE] (4 cases): reference `test_supersession_retires_only_the_old_entry_leaves_and_keeps_actual_protection`
    subset (backend in ("python", "rust"), clock in (V4, V5), basis='units', contract_size=1.0).
  - H3 [new, GUARD] (2 cases): verifies `PortfolioTargetV1(float('nan'))` raises
    `ValueError` and `supersede_a=True` leaves `portfolio-target-0-A` `cancelled_qty == 1.0`.

Seed: 20261424.
Route: QuantBTEndpoint.portfolio (native_event python/rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import AccountConfig, ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1, PortfolioTargetV1

SEED = 20261424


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


def _run_portfolio(backend: str, clock_cls, basis: str, targets_a, *, mult_a: float = 2.0):
    closed = pd.date_range("2026-01-01", periods=6, freq="min", tz="UTC").as_unit("ns")
    opened = tuple(map(int, (closed - pd.Timedelta(minutes=1)).asi8))
    flat = (100., 100., 100., 100.)
    touches_bid = (100., 100., 94.75, 100.)
    bars = {
        "A": (flat, flat, touches_bid, flat, (100., 104.75, 100., 100.), (100., 106., 94.75, 100.)),
        "B": (flat, flat, flat, flat, touches_bid, flat),
    }
    data = {
        sym: pd.DataFrame(rows, index=closed, columns=["open", "high", "low", "close"]).assign(volume=100.)
        for sym, rows in bars.items()
    }
    b_val = 0.1 if basis == "weight" else 1.0
    targets = pd.DataFrame({"A": targets_a, "B": [b_val] * len(closed)}, index=closed)
    capacity = CandleFillCapacityV1(((0., 0.),) + ((1., 1.),) * (len(closed) - 1))
    spec = PortfolioConditionalV1(
        clock_cls(opened, "OHLC", fill_capacity=capacity),
        OwnedProtectionV2(.10, .10, adopt_inventory=True, allow_reversal=True),
        basis=basis,
        limit_offset_pct=.05,
    )
    res = QuantBTEndpoint.portfolio(
        backend="native_event",
        native_backend=backend,
        portfolio_execution=spec,
        account=AccountConfig(1000., leverage=2.),
        fee_rate=.001,
        slippage_bps=0.,
        qty_step=1.,
        contract_size={"A": mult_a, "B": 1.},
        use_funding=False,
        report_level="audit",
    ).simulate(data=data, positions=targets, symbols=["A", "B"])
    return res, closed


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize(
    "clock_cls,ingress",
    [(ChronologicalOHLCV1, "OPEN"), (CloseIngressOHLCV1, "CLOSE")],
    ids=["v4", "v5"],
)
@pytest.mark.parametrize("supersede_a", [False, True])
def test_ag424_h1_weight_multiplier_partial_a_hold_vs_supersede(
    request, backend: str, clock_cls, ingress: str, supersede_a: bool
):
    targets_a = [0.4, 0.4, 0.0, 0.0, 0.0, 0.0] if supersede_a else [0.4] * 6
    out, closed = _run_portfolio(backend, clock_cls, "weight", targets_a, mult_a=2.0)

    outcomes = out.metadata["chronological_command_outcomes_v1"].set_index("order_id")
    a_row = outcomes.loc["portfolio-target-0-A"]
    b_row = outcomes.loc["portfolio-target-0-B"]

    # Multiplier=2.0 on A:
    #   bar 2: A entry fills 1 lot @ 95 (notional=190, fee=0.19).
    #          Mark at bar 2 close=100 -> UPL = 2*1*(100-95) = +10, eq = 1009.81.
    #   bar 4: A TP (104.5) fills -1 lot @ 104.5 (notional=209, fee=0.209, realized=+19).
    #          B entry fills 1 lot @ 95 (notional=95, fee=0.095, UPL=+5).
    #   If supersede_a=True: A's remaining 1 lot is CANCELED at bar 3 (ingress phase: OPEN/CLOSE).
    #   If supersede_a=False: A's remaining 1 lot stays ACTIVE through bar 3, and is retired at bar 4
    #     PATH when the owned TP exit (-1 @ 104.5) closes the protected entry!
    exp_fills = [
        ["A", 1.0, 95.0],
        ["A", -1.0, 104.5],
        ["B", 1.0, 95.0],
    ]
    # Compute exact cash & NAV from fills, multiplier, fee_rate=0.001, and close=100.
    mult = {"A": 2.0, "B": 1.0}
    real_cash = 1000.0
    pos = {"A": 0.0, "B": 0.0}
    for sym, sq, px in exp_fills:
        fee = abs(sq) * px * mult[sym] * 0.001
        real_cash -= sq * px * mult[sym] + fee
        pos[sym] += sq
    exp_nav = real_cash + sum(pos[s] * 100.0 * mult[s] for s in ("A", "B"))

    lc = out.metadata["chronology_lifecycle_v1"]
    cancel_a = lc.query("order_id == 'portfolio-target-0-A' and event_name == 'cancel'")
    assert len(cancel_a) == 1
    got = {
        "backend": str(out.metadata["native_event_backend_resolved"]),
        "fills": [[f.symbol, float(f.signed_qty), float(f.price)] for f in out.fills],
        "a_fill_cancel_work": [float(a_row["fill_qty"]), float(a_row["cancelled_qty"]), float(a_row["working_qty"])],
        "b_fill_cancel_work": [float(b_row["fill_qty"]), float(b_row["cancelled_qty"]), float(b_row["working_qty"])],
        "a_cancel_ts": str(cancel_a["timestamp"].iloc[0]),
        "a_cancel_phase": str(cancel_a["phase"].iloc[0]),
        "nav_exact": f"{float(out.equity.iloc[-1]):.6f}",
    }
    exp = {
        "backend": backend,
        "fills": exp_fills,
        "a_fill_cancel_work": [1.0, 1.0, 0.0],
        "b_fill_cancel_work": [1.0, 0.0, 0.0],
        "a_cancel_ts": str(closed[3] if supersede_a else closed[4]),
        "a_cancel_phase": ingress if supersede_a else "PATH",
        "nav_exact": f"{exp_nav:.6f}",
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["a_cancel_phase"] = "PATH" if supersede_a else ingress
    assert _first_diff(bad, exp) == "a_cancel_phase"

    _record(
        {
            "round": "AG424",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "ingress": ingress, "supersede_a": supersede_a, "mult_a": 2.0},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock_cls", [ChronologicalOHLCV1, CloseIngressOHLCV1], ids=["v4", "v5"])
def test_ag424_h2_reg_supersession_units_baseline(request, backend: str, clock_cls):
    out, _ = _run_portfolio(backend, clock_cls, "units", [2., 2., 0., 0., 0., 0.], mult_a=1.0)
    assert out.metadata["native_event_backend_resolved"] == backend
    assert [(f.symbol, f.signed_qty) for f in out.fills] == [("A", 1.), ("A", -1.), ("B", 1.)]
    assert float(out.equity.iloc[-1]) == pytest.approx(1014.2055, abs=1e-6)
    _record(
        {
            "round": "AG424",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "clock": clock_cls.__name__},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag424_h3_supersede_cancels_1_lot_and_rejects_nan_target(request, backend: str):
    with pytest.raises(ValueError):
        PortfolioTargetV1(float("nan"))
    out, _ = _run_portfolio(backend, CloseIngressOHLCV1, "weight", [0.4, 0.4, 0., 0., 0., 0.], mult_a=2.0)
    outcomes = out.metadata["chronological_command_outcomes_v1"].set_index("order_id")
    assert float(outcomes.loc["portfolio-target-0-A", "cancelled_qty"]) == 1.0
    _record(
        {
            "round": "AG424",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
            "expected": "supersede_cancels_1_lot_nan_rejected",
        }
    )
