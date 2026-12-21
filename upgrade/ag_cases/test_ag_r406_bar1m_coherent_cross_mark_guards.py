"""AG406. Cross-market marks and coverage guards."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.liquidity_execution import MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_oma_bar1m_coherent_cross_market import (
    _rows,
    coherent_cross_case,
    endpoint,
    fills,
)

SEED = 20261406


class _NoOp:
    def on_order_event(self, _ctx):
        pass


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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mode", ["basis", "staggered-healthy"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag406_h1_cross_market_basis_vs_staggered_healthy(
    request, feedback: str, mode: str, path: str
):
    req, market = coherent_cross_case(mode=mode, path=path, depth=4)
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    assert MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY in prepared.request.handshake.required_capabilities

    res = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=_NoOp(), feedback_policy=feedback
    )
    (pool,) = res.native.risk_summary()["actual"]["margin_pools"]
    got_fills = [[int(r["order_id"]), int(r["fill_delta_lots"])] for r in fills(res)]
    got_bal = sorted([int(r["account"]), int(r["available"]), int(r["reserved"])] for r in _rows(res, "account.terminal_balances") if r["currency"] == 1)
    got_pos = sorted([int(r["account"]), int(r["instrument"]), int(r["lots"]), int(r["realized_native_count"])] for r in _rows(res, "account.terminal_positions"))

    # Independent expected values from _pool_oracle geometry (FX=2):
    if mode == "basis":
        exp_has_red, exp_count = True, 3
        exp_bal = [[0, 174, 0], [1, 10, 0]]
        exp_pos = [[0, 0, 6, -20], [0, 1, -10, 0]]
        exp_nav = "48"
        exp_mm = "32.8"
    else:
        exp_has_red, exp_count = False, 2
        exp_bal = [[0, 196, 0], [1, 10, 0]]
        exp_pos = [[0, 0, 10, 0], [0, 1, -10, 0]]
        exp_nav = "212"
        exp_mm = "38"

    got = {
        "has_reduction": any(oid >= 300 for oid, _ in got_fills),
        "fill_count": len(got_fills),
        "balances": got_bal,
        "positions": got_pos,
        "pool_nav": format(Decimal(str(pool["nav"])).normalize(), "f"),
        "pool_mm": format(Decimal(str(round(float(pool["maintenance_margin"]), 8))).normalize(), "f"),
    }
    exp = {
        "has_reduction": exp_has_red,
        "fill_count": exp_count,
        "balances": exp_bal,
        "positions": exp_pos,
        "pool_nav": exp_nav,
        "pool_mm": exp_mm,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["has_reduction"] = not bad["has_reduction"]
    assert _first_diff(bad, exp) == "has_reduction"

    _record(
        {
            "round": "AG406",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "mode": mode, "path": path},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag406_h2_reg_common_reverse_layers(request, feedback: str):
    req, market = coherent_cross_case(mode="common", reverse=True, depth=0)
    res = endpoint().simulate(financial_request=req, market_inputs=market, strategy=_NoOp(), feedback_policy=feedback)
    assert len(fills(res)) == 2
    _record(
        {
            "round": "AG406",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )


@pytest.mark.parametrize("guard", ["manifest_mismatch", "missing_mark", "stale_mark"])
def test_ag406_h3_missing_stale_and_manifest_guards(request, guard: str):
    if guard == "manifest_mismatch":
        from tests.contracts.test_oma_minute_resolution import bundle
        req, market = coherent_cross_case(mode="staggered-healthy")
        cm = market.cross_market
        mp = cm.mark_points
        raw_rows = [r.to_dict() for r in mp.source.rows]
        raw_rows[-1]["effective_to_ns"] -= 1
        with pytest.raises(
            (ValueError, Exception),
            match="ACTUAL_COVERAGE_MISMATCH|COVERAGE_GAP|COVERAGE|POINT_RISK_QUALIFICATION",
        ):
            bad_src = bundle("ag406-bad-manifest", (raw_rows,))
            bad_market = replace(market, cross_market=replace(cm, mark_points=replace(mp, source=bad_src)))
            prepare_bar1m_close(req, bad_market, feedback_policy=FEEDBACK_POLICIES[0])
    else:
        req, market = coherent_cross_case(
            missing_mark=(guard == "missing_mark"),
            stale_mark=(guard == "stale_mark"),
        )
        with pytest.raises((ValueError, Exception)):
            prepare_bar1m_close(req, market, feedback_policy=FEEDBACK_POLICIES[0])
    _record(
        {
            "round": "AG406",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": f"prepare_rejected_{guard}",
        }
    )
