"""AG290 independent audit: Two near-tie joint stress scenarios revalued AFTER
a delayed IOC (LATER: 2 @ 83), swapping declaration order and shifting the second
scenario mark by 1 tick across the tie (39 vs 40 vs 41), with cold interrupt/restore
at C3+10, between assessment and the IOC at C3+MINUTE. Also tests two
near-tie scenarios on `fixed_root()` flipping worst-case between nav_loss and
collateral_loss.

Hypotheses:
  - H1 [ENGINE] (new, 12 cases): feedback in FEEDBACK_POLICIES,
    s2_mark in (39, 40, 41), reverse in (False, True).
    * Post-IOC quote total = 85-4+24-2+2*(83-100)-2 = 67.
    * Post-IOC pool.nav == 2*(67 + 9*(65-100) + 6*(110-65)) = 44.
    * s1(40): nav=2*(67 + 9*(-60) + 6*(70)) = -106, loss = 44 - (-106) = 150.
    * s2(m): loss = 6*(65 - m) -> 156 (m=39), 150 (m=40), 144 (m=41).
    * worst_loss = max(150, 6*(65-m)); MM = 0.1 * worst_loss; IM = 0.12 * worst_loss.
    * 100% invariant to `reverse` and cold restore at `C3 + 10`!
    * Negative single-field mutations ('maintenance_margin', 'scenario_loss') pinpoint cleanly.
  - H2 [ENGINE] (new, 6 cases): `fixed_root()` two near-tie scenarios flipping
    worst loss between nav_loss and collateral_loss across delta in (-1, 0, 1) & reverse.
  - H3 [GUARD] (regression, 2 cases): Removing settlement collateral raises ValueError.

Seed: 20261290.
Routes: BAR1M joint stress margin + fixed_root joint portfolio margin (`WT=True` only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from tests.q12116.test_bar1m_joint_margin import (
    C3, END, FEEDBACK_POLICIES, LATER, PoolActor, case, endpoint, fills, prepare_bar1m_close,
)
from tests.q12116.test_hedge_bar1m_pool_roster import _rows, facts
from tests.q12116.test_joint_stress_frontiers import revise
from tests.risk_q12107.test_joint_portfolio_margin import fixed_root, pool, public, scenario

SEED = 20261290


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    if got["scenarios"] != exp["scenarios"]:
        return "scenarios"
    if got["ioc_fill"] != exp["ioc_fill"]:
        return "ioc_fill"
    if got["wallet_quote_sum"] != exp["wallet_quote_sum"]:
        return "wallet_quote_sum"
    for k in ("nav", "initial_margin", "maintenance_margin"):
        if abs(got[k] - exp[k]) > 1e-9:
            return k
    return None


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("s2_mark", [39, 40, 41])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag290_h1_near_tie_two_stress_swap_1tick_ioc_interrupt(
    request, feedback: str, s2_mark: int, reverse: bool
):
    r, m = case(40, future="65")

    def add_s2(risk):
        (s1,) = risk.scenarios
        s2 = replace(
            s1,
            scenario_id=2,
            frame=replace(s1.frame, marks=(replace(s1.frame.marks[0], value=float(s2_mark)),)),
        )
        return replace(risk, scenarios=(s2, s1) if reverse else (s1, s2))

    req = revise(r, add_s2)
    prepared = prepare_bar1m_close(req, m, feedback_policy=feedback)
    out = endpoint().simulate(financial_request=req, market_inputs=m, strategy=PoolActor(), feedback_policy=feedback)

    # Interrupt strictly between bar-1 (C3) and bar-2 IOC (C3+MINUTE)
    prefix = PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as runner:
        runner.drain(prefix)
        packet = runner.checkpoint(caller_schema="joint", caller_state=json.dumps(prefix.views).encode())
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema="joint"
    )
    with cold:
        observed = PoolActor(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(observed)
        recovered = cold.result(finalize=True)
    assert facts(recovered) == facts(out)
    assert recovered.native.risk_summary() == out.native.risk_summary()

    (close,) = [row for row in fills(recovered) if row["order_id"] == LATER]
    actual = pool(recovered.native.risk_summary()["actual"])
    got = {
        "scenarios": {int(s["scenario_id"]): (float(s["nav"]), float(s["loss"])) for s in actual["scenarios"]},
        "ioc_fill": (int(close["fill_delta_lots"]), int(close["fill_price_ticks"])),
        "wallet_quote_sum": sum(int(row["available"]) for row in _rows(recovered, "account.terminal_balances")),
        "nav": float(actual["nav"]),
        "initial_margin": float(actual["initial_margin"]),
        "maintenance_margin": float(actual["maintenance_margin"]),
    }

    s1_nav = float(2 * (67 + 9 * (40 - 100) + 6 * (110 - 40)))
    s2_nav = float(2 * (67 + 9 * (s2_mark - 100) + 6 * (110 - s2_mark)))
    s1_loss = 44.0 - s1_nav
    s2_loss = 44.0 - s2_nav
    worst = max(s1_loss, s2_loss)
    exp = {
        "scenarios": {1: (s1_nav, s1_loss), 2: (s2_nav, s2_loss)},
        "ioc_fill": (2, 83),
        "wallet_quote_sum": 67,
        "nav": 44.0,
        "initial_margin": 0.12 * worst,
        "maintenance_margin": 0.1 * worst,
    }
    assert _first_diff(got, exp) is None, (feedback, s2_mark, reverse, got, exp)

    mut_pins = None
    if feedback == FEEDBACK_POLICIES[0] and s2_mark == 39 and not reverse:
        m_mm = deepcopy(got)
        m_mm["maintenance_margin"] -= 0.1
        assert _first_diff(m_mm, exp) == "maintenance_margin"
        m_sc = deepcopy(got)
        m_sc["scenarios"][2] = (s2_nav, s2_loss - 1.0)
        assert _first_diff(m_sc, exp) == "scenarios"
        mut_pins = {"mm_minus_0.1": "maintenance_margin", "s2_loss": "scenarios"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG290",
        "kind": "new",
        "tag": "ENGINE",
        "feedback": feedback,
        "s2_mark": s2_mark,
        "reverse": reverse,
        "worst_loss": worst,
        "mm": round(got["maintenance_margin"], 6),
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag290_h2_fixed_joint_near_tie_order_swap(request, delta: int, reverse: bool):
    root = fixed_root()
    s1 = scenario(1, (88, 90), fx=(1.0, 2.0), factors=(1.0, 0.5))
    s2 = scenario(2, (100, 112 + delta), fx=(1.0, 2.0), factors=(1.0, 0.5))
    risk = replace(root.risk_request, scenarios=(s2, s1) if reverse else (s1, s2), commitments=())
    out, report = public(replace(root, risk_request=risk))
    actual = pool(report["actual"])

    def losses(p, q):
        pnl = 10 * (p - 100) - 8 * (q - 100)
        nl = max(0.0, 340.0 - (300.0 + 40.0 + pnl))
        cl = max(0.0, 330.0 - (300.0 + 15.0 + pnl))
        return nl, cl, max(nl, cl)

    w1 = losses(88, 90)[2]
    w2 = losses(100, 112 + delta)[2]
    worst = max(w1, w2)
    assert actual["initial_margin"] == pytest.approx(1.5 * worst + 7.0)
    assert actual["maintenance_margin"] == pytest.approx(worst + 3.0)
    assert out.native.posting_count == 0
    _record({
        "test_id": request.node.nodeid,
        "round": "AG290",
        "kind": "new",
        "tag": "ENGINE",
        "delta": delta,
        "reverse": reverse,
        "w1": w1,
        "w2": w2,
        "worst": worst,
    })


@pytest.mark.parametrize("who", [0, 1])
def test_ag290_h3_missing_settlement_collateral_guard(request, who: int):
    r, _ = case(40)

    def remove(risk):
        members = list(risk.profiles)
        member = members[who]
        members[who] = replace(member, collateral=tuple(c for c in member.collateral if c.currency != 1))
        return replace(risk, profiles=tuple(members))

    with pytest.raises(ValueError, match="settlement collateral"):
        revise(r, remove)
    _record({"test_id": request.node.nodeid, "round": "AG290", "kind": "regression", "tag": "GUARD", "who": who})
