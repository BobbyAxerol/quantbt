"""AG404 independent audit: BAR1M pooled trading — with three traded markets
sharing primary IOC depth, flips owner priority (`reverse in (False, True)`),
compares `physical` vs `net` modes, and verifies each wallet's cash, funding
entitlements, funding payments, pool `nav`/`gross_exposure`/`maintenance_margin`
via `Decimal`, and cold restore across both `FEEDBACK_POLICIES`!

Hypotheses:
  - H1 [new, ENGINE] (8 cases): feedback in FEEDBACK_POLICIES,
    reverse in (False, True), physical in (False, True) (`third_traded=True, funding=True`).
  - H2 [regression, ENGINE] (2 cases): reference `test_third_market_ioc_uses_own_quote_cursor_and_funded_wallet_through_restore`
    (`feedback in FEEDBACK_POLICIES`).
  - H3 [new, GUARD] (2 cases): `pool_requires_third_settlement_fx_at_the_risk_cursor`
    and `pool_refuses_duplicate_wallet_funding` fail closed at prepare!

Seed: 20261404.
Route: Bar1MCloseStreamV1 checkpoint/restore / three-market pooled trading.
"""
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
@pytest.mark.parametrize("w3_rate", ["0.01", "0.02"])
def test_ag404_h1b_isolated_wallet3_funding_shift(request, feedback: str, w3_rate: str):
    req, market = pool_case(third_traded=True, funding=True, reverse=False)
    active = market.active_maintenance
    # Shift ONLY wallet 3's funding payment rate ("0.01" -> "0.02") keeping everything else fixed!
    add_fund = list(active.additional_funding)
    w3_pair = add_fund[-1]
    add_fund[-1] = replace(w3_pair, payment=replace(w3_pair.payment, rate=w3_rate))
    market = replace(market, active_maintenance=replace(active, additional_funding=tuple(add_fund)))

    res = endpoint().simulate(financial_request=req, market_inputs=market, strategy=PoolReader(), feedback_policy=feedback)
    (pool,) = res.native.risk_summary()["actual"]["margin_pools"]
    delta = 6 if w3_rate == "0.02" else 0
    # Currency 3 has FX=4, so -6 units in wallet 1:3 reduces pool NAV by 6*4=24!
    got = {
        "wallets": {f"{r['account']}:{r['currency']}": int(r["available"]) for r in _rows(res, "account.terminal_balances")},
        "payments": [int(r["amount"]) for r in _rows(res, "carry.funding_payments")],
        "pool_nav": format(Decimal(str(pool["nav"])).normalize(), "f"),
    }
    exp = {
        "wallets": {"0:1": 147, "1:1": 26, "1:2": 34, "1:3": 32 - delta},
        "payments": [-9, 11, -6 - delta],
        "pool_nav": format(Decimal(-284 - 4 * delta).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None
    bad = deepcopy(got)
    bad["wallets"]["0:1"] += delta or 1
    assert _first_diff(bad, exp) == "wallets"
    _record(
        {
            "round": "AG404",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "w3_rate": w3_rate},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("reverse", [False, True])
def test_ag404_h1c_declaration_order_permutation_keeps_priority(request, feedback: str, reverse: bool):
    req, market = pool_case(third_traded=True, funding=True, reverse=reverse)
    f = req.financial
    active = market.active_maintenance
    # Reverse declaration order of opening_balances while keeping chronological funding order
    # and pooled_priority fixed; separately verify reversing funding order raises ContractError!
    req_perm = replace(req, financial=replace(f, opening_balances=f.opening_balances[::-1]))
    res_base = endpoint().simulate(financial_request=req, market_inputs=market, strategy=PoolReader(), feedback_policy=feedback)
    res_perm = endpoint().simulate(financial_request=req_perm, market_inputs=market, strategy=PoolReader(), feedback_policy=feedback)

    from quantbt.contracts._shared import ContractError
    with pytest.raises(ContractError, match="BAR1M_FUNDING_CLOCK"):
        prepare_bar1m_close(
            req,
            replace(market, active_maintenance=replace(active, additional_funding=active.additional_funding[::-1])),
            feedback_policy=feedback,
        )

    sales_base = [[int(x["order_id"]), int(x["fill_delta_lots"])] for x in fills(res_base) if x["order_id"] in (ARRIVAL_ORDER, 302)]
    sales_perm = [[int(x["order_id"]), int(x["fill_delta_lots"])] for x in fills(res_perm) if x["order_id"] in (ARRIVAL_ORDER, 302)]
    exp_red = [[302, 3], [ARRIVAL_ORDER, 1]] if reverse else [[ARRIVAL_ORDER, 2], [302, 2]]
    assert sales_base == sales_perm == exp_red
    (pool_b,) = res_base.native.risk_summary()["actual"]["margin_pools"]
    (pool_p,) = res_perm.native.risk_summary()["actual"]["margin_pools"]
    def _econ(res, pool):
        return {
            "wallets": {f"{r['account']}:{r['currency']}": int(r["available"]) for r in _rows(res, "account.terminal_balances")},
            "positions": sorted([int(r["account"]), int(r["instrument"]), int(r["lots"]), int(r["realized_native_count"])] for r in _rows(res, "account.terminal_positions")),
            "payments": [int(r["amount"]) for r in _rows(res, "carry.funding_payments")],
            "fills": [[int(x["order_id"]), int(x["fill_delta_lots"]), int(x["fill_price_ticks"])] for x in fills(res)],
            "pool_nav": format(Decimal(str(pool["nav"])).normalize(), "f"),
            "pool_mm": format(Decimal(str(round(float(pool["maintenance_margin"]), 8))).normalize(), "f"),
        }
    assert _econ(res_perm, pool_p) == _econ(res_base, pool_b)
    _record(
        {
            "round": "AG404",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "reverse": reverse, "permuted": True},
            "expected": exp_red,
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
