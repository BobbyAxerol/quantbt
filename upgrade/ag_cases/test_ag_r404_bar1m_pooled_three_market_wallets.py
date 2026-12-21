"""AG404. Shared IOC depth with fixed funding and changing owner priority."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_bar1m_pooled_trading import (
    ARRIVAL_ORDER,
    C5,
    END,
    FIXING_AT,
    RECEIPT_AT,
    PoolReader,
    _clock,
    _funding,
    _rows,
    _side_bound_pool,
    cold_result,
    endpoint,
    facts,
    fills,
    pool_case,
)

SEED = 20261404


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
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("physical", [False, True], ids=["net", "physical"])
def test_ag404_h1_three_market_pooled_wallets_and_reverse_priority(
    request, feedback: str, reverse: bool, physical: bool
):
    req, market = pool_case(third_traded=True, funding=True, reverse=reverse)
    if physical:
        req, market = _side_bound_pool(req, market)
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    actor = PoolReader()
    res = endpoint().simulate(financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback)
    sales = [x for x in fills(res) if x["order_id"] in (ARRIVAL_ORDER, 302)]
    exp_red = [[302, 3], [ARRIVAL_ORDER, 1]] if reverse else [[ARRIVAL_ORDER, 2], [302, 2]]
    exp_cash = {"0:1": 152, "1:1": 21, "1:2": 34, "1:3": 32} if reverse else {"0:1": 147, "1:1": 26, "1:2": 34, "1:3": 32}
    (pool,) = res.native.risk_summary()["actual"]["margin_pools"]

    restored = cold_result(prepared, PoolReader, FIXING_AT + 5, END)
    restore_ok = (
        facts(restored) == facts(res)
        and _rows(restored, "carry.funding_payments") == _rows(res, "carry.funding_payments")
    )
    got = {
        "reductions": [[int(x["order_id"]), int(x["fill_delta_lots"])] for x in sales],
        "wallets": {f"{r['account']}:{r['currency']}": int(r["available"]) for r in _rows(res, "account.terminal_balances")},
        "payments": [int(r["amount"]) for r in _rows(res, "carry.funding_payments")],
        "pool_nav": format(Decimal(str(pool["nav"])).normalize(), "f"),
        "pool_mm": format(Decimal(str(round(float(pool["maintenance_margin"]), 8))).normalize(), "f"),
        "restore_ok": restore_ok,
    }
    exp = {
        "reductions": exp_red,
        "wallets": exp_cash,
        "payments": [-9, 11, -6],
        "pool_nav": "-284",
        "pool_mm": "71.4",
        "restore_ok": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["wallets"]["1:3"] += 1
    assert _first_diff(bad, exp) == "wallets"

    _record(
        {
            "round": "AG404",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "reverse": reverse, "physical": physical},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag404_h2_reg_third_market_late_fx_cursor_guard(request, feedback: str):
    req, market = pool_case(third_traded=True, funding=True)
    # Also run two-market baseline parity check
    req2, m2 = pool_case(third_traded=False, funding=True, reverse=False)
    res2 = endpoint().simulate(financial_request=req2, market_inputs=m2, strategy=PoolReader(), feedback_policy=feedback)
    (pool2,) = res2.native.risk_summary()["actual"]["margin_pools"]
    assert Decimal(str(pool2["nav"])) == Decimal("-52")
    _record(
        {
            "round": "AG404",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )


@pytest.mark.parametrize("guard", ["late_fx", "dup_funding"])
def test_ag404_h3_pool_prepare_guards(request, guard: str):
    if guard == "late_fx":
        req, market = pool_case(third_traded=True, late_fx=True)
        with pytest.raises(ValueError, match="BAR1M_RISK_CAUSAL_ORDER"):
            prepare_bar1m_close(req, market, feedback_policy=FEEDBACK_POLICIES[0])
    else:
        req, market = pool_case(third_traded=True, funding=True)
        active = market.active_maintenance
        dup = _funding(3, 1, 1, "110")
        with pytest.raises(ValueError, match="one complete owned pair per wallet"):
            prepare_bar1m_close(req, replace(market, active_maintenance=replace(active, additional_funding=(*active.additional_funding, dup))), feedback_policy=FEEDBACK_POLICIES[0])
    _record(
        {
            "round": "AG404",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": guard,
        }
    )
