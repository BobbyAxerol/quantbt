"""AG375 independent audit: Portfolio conditional target sizing — uses
`basis='weight'` with non-unit contract multiplier (`mult in (2.0, 5.0)`),
discrete lot step (`qty_step in (0.5, 1.0)`), and exact `Decimal` oracle
(per Codex 05:53:11Z REVIEW). Properly wires `_cancel_state` on the controller
harness and separates:
  - `case_class == "zero"` (`exp_qty1 == 0`, e.g. `mult=5, weight=0.4, step=1.0 -> 0.8 -> 0`):
    verifies `target_satisfied` cancel on bar 1 with NO fake partial fill!
  - `case_class == "full"` (`exp_qty1 == step`): fills exact 1 step on bar 1, then
    bar 2 cancels with `target_satisfied` (`residual == 0.0`) and never flips direction!
  - `case_class == "partial"` (`exp_qty1 > step`): fills 1 step on bar 1, then
    shifts `equity` OR `price` on bar 2 and verifies remaining residual stays locked
    in units computed at initial admission (`exp_qty1 - step`), same direction (`BUY`)!

Explicitly tagged `CONTROLLER` because `H1`/`H2` exercise
`quantbt.backends.portfolio_target.resolve` directly (per GOAL_AG366_375_VI.md).

Hypotheses:
  - H1 [new, CONTROLLER] (16 cases): mult in (2.0, 5.0), qty_step in (0.5, 1.0),
    shift_kind in ("nav_up", "price_up"), weight in (0.4, 0.6).
  - H2 [regression, CONTROLLER] (3 cases): `test_target_sizing_uses_actual_frontier_equity_and_price`
    subset (basis in ("units", "notional", "weight")).
  - H3 [new, GUARD] (3 cases): `PortfolioTargetV1` rejects nonphysical targets
    (`True`, `inf`, `nan`) with `ValueError`.

Seed: 20261375.
Route: quantbt.backends.portfolio_target.resolve (CONTROLLER — NOT claimed as ENGINE).
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, ROUND_FLOOR
import json
import os
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt.api.portfolio_conditional import lower_targets
from quantbt.backends.native_event import _ReactiveOrderState
from quantbt.backends.portfolio_target import resolve
from quantbt.core.portfolio_conditional import PortfolioTargetV1
from quantbt.core.schema import OrderSide
from tests.q12116.test_portfolio_conditional import setup

SEED = 20261375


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


@pytest.mark.parametrize("mult", [2.0, 5.0])
@pytest.mark.parametrize("step", [0.5, 1.0])
@pytest.mark.parametrize("shift_kind", ["nav_up", "price_up"])
@pytest.mark.parametrize("weight", [0.4, 0.6])
def test_ag375_h1_weight_multiplier_discrete_residual_frozen(
    request, mult: float, step: float, shift_kind: str, weight: float
):
    idx, spec = setup("weight")
    commands = lower_targets(spec, pd.DataFrame({"A": [weight] * 4}, index=idx), idx, ["A"])
    assert len(commands) == 1 and commands[0].timestamp == idx[1]
    state = _ReactiveOrderState(commands[0], 0, 0, active=True, working_qty=1.0)
    cancels: list[tuple[int, str, str]] = []
    owner = NS(
        _chronology_prices=np.array([100.0]),
        contract_sizes=np.array([mult]),
        equity=1000.0,
        strategy_inventory=NS(quantity=lambda *_: 0.0),
        constraints=NS(qty_step=np.array([step])),
        _chronology_source_commands=[],
        _event=lambda *a: None,
        _cancel_state=lambda bar, st, reason, status, cmd: cancels.append((int(bar), str(reason), str(status))),
        _active_snapshot_dirty=False,
    )

    # Exact Decimal oracle (no float epsilon).
    d_raw = (Decimal(str(weight)) * Decimal("1000")) / (Decimal("100") * Decimal(str(mult)))
    d_step = Decimal(str(step))
    d_qty1 = (d_raw / d_step).to_integral_value(rounding=ROUND_FLOOR) * d_step
    exp_qty1 = float(d_qty1)

    ok1 = bool(resolve(owner, 1, state))
    qty1 = float(state.working_qty) if ok1 else 0.0
    side1 = state.command.side.name if ok1 else None

    if d_qty1 == 0:
        case_class = "zero"
        ok2 = False
        qty2 = 0.0
        side2 = None
        exp_ok2 = False
        exp_qty2 = 0.0
        exp_cancels = [[1, "target_satisfied"]]
    else:
        partial = float(d_step)
        if shift_kind == "nav_up":
            owner.equity = 2500.0
        else:
            owner._chronology_prices[0] = 200.0
        owner.strategy_inventory.quantity = lambda *_: partial
        ok2 = bool(resolve(owner, 2, state))
        qty2 = float(state.working_qty) if ok2 else 0.0
        side2 = state.command.side.name if ok2 else None
        if d_qty1 == d_step:
            case_class = "full"
            exp_ok2 = False
            exp_qty2 = 0.0
            exp_cancels = [[2, "target_satisfied"]]
        else:
            case_class = "partial"
            exp_ok2 = True
            exp_qty2 = float(d_qty1 - d_step)
            exp_cancels = []

    got = {
        "case_class": case_class,
        "admitted_1": ok1,
        "side_1": side1,
        "qty_at_admission": round(qty1, 8),
        "admitted_2": ok2,
        "side_2": side2,
        "residual_after_partial": round(qty2, 8),
        "cancel_reasons": [[b, r] for b, r, _ in cancels],
        "route_tag": "CONTROLLER",
    }
    exp = {
        "case_class": case_class,
        "admitted_1": exp_qty1 > 0.0,
        "side_1": "BUY" if exp_qty1 > 0.0 else None,
        "qty_at_admission": round(exp_qty1, 8),
        "admitted_2": exp_ok2,
        "side_2": "BUY" if exp_ok2 else None,
        "residual_after_partial": round(exp_qty2, 8),
        "cancel_reasons": exp_cancels,
        "route_tag": "CONTROLLER",
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    if case_class == "partial":
        bad["side_2"] = "SELL"
        assert _first_diff(bad, exp) == "side_2"
    else:
        bad["cancel_reasons"] = []
        assert _first_diff(bad, exp) == "cancel_reasons"

    _record(
        {
            "round": "AG375",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "CONTROLLER",
            "seed": SEED,
            "params": {
                "mult": mult,
                "step": step,
                "shift_kind": shift_kind,
                "weight": weight,
                "case_class": case_class,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("basis,value,qty", [("units", 2.0, 2.0), ("notional", 200.0, 2.0), ("weight", 0.2, 2.0)])
def test_ag375_h2_reg_target_sizing_baseline(request, basis: str, value: float, qty: float):
    idx, spec = setup(basis)
    cmds = lower_targets(spec, pd.DataFrame({"A": [value] * 4}, index=idx), idx, ["A"])
    state = _ReactiveOrderState(cmds[0], 0, 0, active=True, working_qty=1.0)
    owner = NS(
        _chronology_prices=np.array([100.0]),
        contract_sizes=np.ones(1),
        equity=1000.0,
        strategy_inventory=NS(quantity=lambda *_: 0.0),
        constraints=NS(qty_step=np.zeros(1)),
        _chronology_source_commands=[],
        _event=lambda *a: None,
        _cancel_state=lambda *a: pytest.fail("unexpected cancel in baseline"),
        _active_snapshot_dirty=False,
    )
    assert resolve(owner, 1, state) and state.working_qty == qty and state.command.side is OrderSide.BUY
    _record(
        {
            "round": "AG375",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "CONTROLLER",
            "seed": SEED,
            "params": {"basis": basis, "value": value},
        }
    )


@pytest.mark.parametrize("value", [True, float("inf"), float("nan")])
def test_ag375_h3_nonphysical_target_rejected(request, value):
    with pytest.raises(ValueError):
        PortfolioTargetV1(value)
    _record(
        {
            "round": "AG375",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"value": str(value)},
            "expected": "ValueError",
        }
    )
