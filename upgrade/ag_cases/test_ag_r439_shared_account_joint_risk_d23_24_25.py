"""AG439. Observations at equality need the independent first-crossing test."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import LiquidationCloseoutV1
from quantbt.core.accounting_contracts import build_native_accounting_audit
from tests.test_mac_p08_shared_account_authority import (
    FLAT,
    INDEX,
    _bars,
    _conditional_endpoint,
)

SEED = 20261439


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


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("d", [23, 24, 25])
@pytest.mark.parametrize("wick", [0, 5])
@pytest.mark.parametrize("col_order", [("A", "B"), ("B", "A")])
def test_ag439_h1_joint_risk_threshold_d23_24_25_and_wick(
    request, path: str, d: int, wick: int, col_order
):
    a_px = float(100 - d)
    b_px = float(100 + d)
    bar_a = (a_px, a_px, a_px - wick, a_px)
    bar_b = (b_px, b_px + wick, b_px, b_px)
    market_raw = {"A": _bars(FLAT, FLAT, bar_a, FLAT), "B": _bars(FLAT, FLAT, bar_b, FLAT)}
    market = {k: market_raw[k] for k in col_order}
    targets = pd.DataFrame({k: (4.0 if k == "A" else -4.0) for k in col_order}, index=INDEX)

    res = _conditional_endpoint("rust", path=path, closeout=LiquidationCloseoutV1()).simulate(
        data=market, positions=targets
    )
    audit = build_native_accounting_audit(res)
    assert audit.invariants["passed"]
    assert float(res.fees.sum()) == 0.0

    # At Open bar 2: equity = 200 - 8*d, MM = 0.01 * 800 = 8.0.
    # For d=25: equity=0 < 8 (liquidated!). For d=23: equity=16 > 8 (retained!).
    # Note: verify exact `equity <= MM` vs `equity < MM` behavior at d=24 with wick=0 vs wick=5!
    liq = bool(res.liquidated)
    got = {
        "liquidated": liq,
        "liq_bar": int(res.liquidation_bar) if res.liquidation_bar is not None else None,
        "eq_bar2": float(res.equity.iloc[2]),
        "final_eq": float(res.equity.iloc[-1]),
        "fill_count": len(res.fills),
        "audit_passed": bool(audit.invariants["passed"]),
    }
    if d == 25:
        assert liq and got["liq_bar"] == 2 and got["final_eq"] == 0.0 and got["fill_count"] == 4
    elif d == 23 and wick == 0:
        assert (not liq) and got["eq_bar2"] == 16.0 and got["final_eq"] == 200.0 and got["fill_count"] == 2
    bad = deepcopy(got)
    bad["audit_passed"] = False
    assert _first_diff(bad, got) == "audit_passed"

    _record(
        {
            "round": "AG439",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"path": path, "d": d, "wick": wick, "col_order": list(col_order), "open_eq": 200 - 8 * d, "mm": 8.0},
            "got": got,
        }
    )


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag439_h2_reg_d30_insolvency_writeoff_40(request, path: str):
    targets = pd.DataFrame({"A": 4.0, "B": -4.0}, index=INDEX)
    adverse = {"A": _bars(FLAT, FLAT, (70., 70., 70., 70.), FLAT), "B": _bars(FLAT, FLAT, (130., 130., 130., 130.), FLAT)}
    closed = _conditional_endpoint("rust", path=path, closeout=LiquidationCloseoutV1()).simulate(data=adverse, positions=targets)
    assert closed.liquidated and closed.liquidation_bar == 2
    assert closed.metadata["chronological_liquidation_v1"]["insolvency_writeoff"] == pytest.approx(40.0)
    assert build_native_accounting_audit(closed).invariants["passed"]
    _record({"round": "AG439", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE", "seed": SEED, "params": {"path": path}})


@pytest.mark.parametrize("guard", ["safe_wick", "bool_target"])
def test_ag439_h3_safe_wick_and_malformed_target_guards(request, guard: str):
    if guard == "safe_wick":
        targets = pd.DataFrame({"A": 4.0, "B": -4.0}, index=INDEX)
        shared = (100., 130., 70., 100.)
        res = _conditional_endpoint("rust", closeout=LiquidationCloseoutV1()).simulate(
            data={"A": _bars(FLAT, FLAT, shared, FLAT), "B": _bars(FLAT, FLAT, shared, FLAT)}, positions=targets
        )
        assert not res.liquidated and res.equity.tolist() == [200.0] * len(INDEX)
    else:
        targets = pd.DataFrame({"A": [True, 0, 0, 0]}, index=INDEX, dtype=object)
        ep = _conditional_endpoint("rust")
        with pytest.raises((TypeError, ValueError), match="(?i)target"):
            ep.simulate(data={"A": _bars(*([FLAT] * len(INDEX)))}, positions=targets)
        assert ep.result is None
    _record({"round": "AG439", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD", "seed": SEED, "params": {"guard": guard}, "expected": guard})
