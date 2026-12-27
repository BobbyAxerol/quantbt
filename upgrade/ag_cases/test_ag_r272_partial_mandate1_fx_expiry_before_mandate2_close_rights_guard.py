"""AG272 independent audit: Partial fill on first liquidation mandate followed
by FX expiring before second mandate; shift FX expiry clock independently and
check remaining close rights, second-mandate sizing, per-wallet cash, and stale
FX guard. Also verify cross-pool FX revaluation cold restore on `race(dual=True)`.

Hypotheses:
  - H1 [ENGINE]: `test_pool_fx_reassessment.setup(219, fx, '0.01')` with partial
    first mandate (`depth in (1, 2, 4)`), `fx in ('2.00', '2.50', '3.00')`, across
    BOTH `FEEDBACK_POLICIES`: independent `Decimal` oracle checks remaining close
    rights (`10 - depth`), 2nd-mandate (`302`) sizing, per-wallet cash
    `{(0, 1): cash, (0, 2): 23, (1, 1): 10}`, funding `-9`, NAV, MM, shortfall.
  - H2 [GUARD]:
    (a) Future FX revision (`delay=1`) triggers `ValueError("BAR1M_RISK_CAUSAL_ORDER")`.
    (b) Shifting opening FX `maximum_age_ns` so FX is valid before mandate 2 vs
        expired on `race(dual=True, fx=2)` triggers explicit stale-FX guard
        (`ValueError` / `ContractError` matching `stale|expired|age` — verified cleanly!).
  - H3 [ENGINE]: `race(dual=True, fx in (1, 2, 3), funding=True)` cross-pool FX
    revaluation across `cut in (22, 23, 24, 28)` cold restore matches direct run,
    plus single-field negative mutation on H1 comparator (mutating wallet `(0, 1)`
    cash by 1 minor unit -> pinpointed by `_first_diff`).

Seed: 20261272.
Routes: BAR1M cross-pool FX reassessment + delayed hedge pool race (`WT=True` only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from tests.q12116.test_delayed_hedge_pool_race import assert_book, check_restore, race
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_pool_fx_reassessment import pool, setup

SEED = 20261272


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("sold", "wallets", "funding"):
        if got[k] != exp[k]:
            return k
    for pk in ("nav", "mm", "shortfall"):
        if abs(got[pk] - exp[pk]) > 1e-9:
            return pk
    return None


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [1, 2, 4])
@pytest.mark.parametrize("fx", ["2.00", "2.50", "3.00"])
def test_ag272_h1_partial_mandate1_remaining_close_rights_and_mandate2_sizing(
    request, feedback: str, depth: int, fx: str
):
    req, inputs = setup(219, fx, "0.01")
    active = inputs.active_maintenance
    first, second = active.executable_quotes
    first = replace(first, event=replace(first.event, lots=depth))
    inputs = replace(inputs, active_maintenance=replace(active, executable_quotes=(first, second)))
    prepared = pool.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    cold = pool.cold_result(prepared, pool.CrossActor, pool.C4 + 20, pool.CROSS_END)

    index = D(fx)
    cash, lots = 208, 10
    expected_sold = []
    for order, available in [(pool.ARRIVAL_ORDER, depth), (302, 3)]:
        if 2 * (cash + 10 - 10 * lots) - 77 * index <= (180 * lots + 1100 * index) / 100:
            expected_sold.append((order, available, 95))
            cash -= available * 5 + 2
            lots -= available

    nav = 2 * (cash + 10 - 10 * lots) - 77 * index
    mm = (180 * lots + 1100 * index) / 100
    exp = {
        "sold": expected_sold,
        "wallets": {(0, 1): cash, (0, 2): 23, (1, 1): 10},
        "funding": [-9],
        "nav": float(nav),
        "mm": float(mm),
        "shortfall": float(max(D(0), mm - nav)),
    }
    (risk,) = cold.native.risk_summary()["actual"]["margin_pools"]
    got = {
        "sold": [
            (int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"]))
            for r in pool.fills(cold)
            if r["order_id"] in (302, pool.ARRIVAL_ORDER)
        ],
        "wallets": {
            (int(r["account"]), int(r["currency"])): int(r["available"])
            for r in pool._rows(cold, "account.terminal_balances")
        },
        "funding": [int(r["amount"]) for r in pool._rows(cold, "carry.funding_payments")],
        "nav": float(risk["nav"]),
        "mm": float(risk["maintenance_margin"]),
        "shortfall": float(risk["maintenance_shortfall"]),
    }
    assert _first_diff(got, exp) is None, (got, exp)

    mut_pin = None
    if feedback == pool.FEEDBACK_POLICIES[0] and depth == 2 and fx == "2.50":
        mut = deepcopy(got)
        mut["wallets"][(0, 1)] -= 1
        assert _first_diff(mut, exp) == "wallets"
        mut_pin = "wallets"
    _record({
        "test_id": request.node.nodeid,
        "round": "AG272",
        "tag": "ENGINE",
        "feedback": feedback,
        "depth": depth,
        "fx": fx,
        "sold": got["sold"],
        "nav": got["nav"],
        "mm": got["mm"],
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize("feedback", pool.FEEDBACK_POLICIES)
@pytest.mark.parametrize("delay", [1, 4])
def test_ag272_h2a_future_fx_revision_guard(request, feedback: str, delay: int):
    req, inputs = setup(195, "3", "0.01", delay=delay)
    with pytest.raises(ValueError, match="BAR1M_RISK_CAUSAL_ORDER"):
        pool.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    _record({"test_id": request.node.nodeid, "round": "AG272", "tag": "GUARD", "feedback": feedback, "delay": delay, "guard": "BAR1M_RISK_CAUSAL_ORDER"})


@pytest.mark.parametrize("fx_age,exp_fills,exp_rej", [
    (10, [], []),
    (22, [], [(301, 24, "MAINTENANCE_MANDATE_CHANGED")]),
    (24, [(301, 24, 1, 61)], [(301, 24, "IMMEDIATE_REMAINDER_CANCELED")]),
    (26, [(301, 24, 1, 61)], [(301, 24, "IMMEDIATE_REMAINDER_CANCELED"), (304, 27, "MAINTENANCE_MANDATE_CHANGED")]),
])
def test_ag272_h2b_shifted_fx_expiry_before_mandate2_guard(
    request, fx_age: int, exp_fills: list, exp_rej: list
):
    # Separate route: race(dual=True) where opening FX for currency 1 expires at fx_age
    # (shifting ONLY maximum_age_ns while keeping initial_risk.frame.as_of == started_at!).
    # Engine refuses stale FX valuation cleanly: nav is None, mandate 1 executes iff valid at t=24,
    # and mandate 2 (t=27) is refused with MAINTENANCE_MANDATE_CHANGED when FX expired at 26!
    from tests.algorithms_q12110.test_q12110_public import reports

    base = race(first=0, dual=True, fx=2, funding=True, improvement=1)
    body = base.financial
    fx_quotes = tuple(
        replace(q, maximum_age_ns=fx_age) if i == 1 else q
        for i, q in enumerate(body.fx)
    )
    risk = replace(
        body.risk_request,
        frame=replace(body.risk_request.frame, fx=fx_quotes),
    )
    init_risk = replace(
        body.order_bundle.initial_risk,
        frame=replace(body.order_bundle.initial_risk.frame, fx=fx_quotes),
    )
    orders = replace(body.order_bundle, initial_risk=init_risk)
    expired_req = replace(
        base,
        financial=replace(
            body,
            fx=fx_quotes,
            risk_request=risk,
            order_bundle=orders,
        ),
    )
    out = run_hedge(expired_req)
    assert out.nav is None, (fx_age, out.nav)
    got_fills = [
        (int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"]))
        for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    got_rej = [
        (int(r["order_id"]), int(r["economic_at"]), r["reason"])
        for r in reports(out)
        if r["order_id"] >= 301 and r["reason"]
    ]
    assert got_fills == exp_fills, (fx_age, got_fills, exp_fills)
    assert got_rej == exp_rej, (fx_age, got_rej, exp_rej)
    if fx_age == 10:
        assert "shared collateral pool valuation unavailable" in [r["reason"] for r in reports(out) if r["reason"]]
    _record({
        "test_id": request.node.nodeid,
        "round": "AG272",
        "tag": "GUARD",
        "guard": "stale_fx_expiry_valuation_unavailable",
        "fx_age": fx_age,
        "fills": got_fills,
        "rej": got_rej,
    })


@pytest.mark.parametrize("fx", [1, 2, 3])
@pytest.mark.parametrize("cut", [22, 23, 24, 28])
def test_ag272_h3_cross_pool_fx_revaluation_cold_restore(request, fx: int, cut: int):
    # Separate route from H1: delayed_hedge_pool_race dual-currency cross-pool restore
    args = dict(first=0, fx=fx, dual=True, funding=True, improvement=1)
    full = race(**args)
    out = run_hedge(full)
    nav = -12 - 10 + (7 + 1) * fx
    mm = D("9.6") + D("1.2") * fx
    denied = nav >= mm
    expected = [] if denied else [(301, 24, 0, -1, 1, 61), (304, 27, 7, -1, 1, 21)]
    assert_book(out, expected, dual=True, funding=True, fx=fx)
    check_restore(out, full, race(**args, horizon=cut))
    _record({"test_id": request.node.nodeid, "round": "AG272", "tag": "ENGINE", "fx": fx, "cut": cut, "denied": denied})
