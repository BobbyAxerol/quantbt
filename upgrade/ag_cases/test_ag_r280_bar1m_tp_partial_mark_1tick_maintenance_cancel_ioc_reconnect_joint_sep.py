"""AG280 independent audit: BAR1M after TP partial (2/4 @ 108 on bar 1 volume=12),
hold capital (300), OHLC, depth IOC (4 @ 66), and FX (2) FIXED while shifting ONLY
mark by 1 tick across the exact maintenance boundary (61 vs 62). Measure protection
cancel order (`MODELED_BAR_MAINTENANCE_CANCEL`), forced IOC quantity, shortfall
before/after, fees, and +20 ns receipt across BOTH feedback policies and reconnect
cuts between seal (C3) and receipt (RECEIPT-1, RECEIPT). Keep capital-shift H1 as
regression and run joint stress margin separately on `bar1m_joint_margin`.

Hypotheses:
  - H1 [ENGINE] (regression — capital/depth matrix from baseline):
    Entry (10 @ 100) + cancel (`MODELED_BAR_MAINTENANCE_CANCEL`, unfilled=4)
    + forced IOC (`66`, depth lots if improving deficit & funded else rejected).
    Strict report order: entry.report_id < cancel.report_id < liquidation.report_id.
  - H1b [ENGINE] (new — post-TP-partial, fixed capital=300, 1-tick mark shift 61 vs 62):
    * After ENTRY (10 @ 100, fee 2) + TP partial (2 @ 108, fee 2): pos=8, cash=312.
    * Pre-maintenance health at mark M: nav=2*(312+8*(M-100)), mm=0.16*M.
      - M=61 -> pre_nav=0.0, pre_mm=9.76 -> shortfall=9.76!
        Breach triggers: MODELED_BAR_MAINTENANCE_CANCEL on TP (order_id=101, filled=2,
        unfilled=2) + forced IOC (order_id=300, 4 @ 66). Strict order:
        entry < tp_partial < cancel < reduction, all clocked (C3, C3, RECEIPT).
        Terminal: cash=(174, 0), lots=4, fees=[2, 2, 2], health=(36.0, 4.88, 0.0).
      - M=62 -> pre_nav=16.0, pre_mm=9.92 -> shortfall=0.0 (healthy, 1 tick above!).
        Zero maintenance cancel/reduction; TP fills remaining 2 @ 108 on bar 2
        (clock C3+MINUTE, C3+MINUTE, RECEIPT+MINUTE).
        Terminal: cash=(326, 0), lots=6, fees=[2, 2, 2], health=(196.0, 7.44, 0.0).
    * Cold restore at cut in (C3, RECEIPT-1, RECEIPT) matches direct identically.
    * Negative single-field mutations pinpoint 'cash' and 'fills'.
  - H2 [ENGINE] (Separate joint-stress run explicitly noted!):
    `bar1m_joint_margin.case(40, future in ('65', '100'))` across BOTH feedback
    policies with cold restore at C3+10 verifying BAR_JOINT_CAPABILITY, cursor FX,
    nav, scenario nav, and maintenance_margin.
  - H3 [GUARD]: Pool relabeling guard raises ValueError('pool').

Seed: 20261280.
Routes: BAR1M active maintenance + separate BAR1M joint margin (`WT=True` only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.financial_hedge import BAR_JOINT_CAPABILITY
from quantbt.core.order_algorithms import ExecutionAlgorithmBundle, FillProfitTarget
from tests.contracts.test_oma_minute_resolution import MINUTE
from tests.q12116 import test_bar1m_joint_margin as joint
from tests.q12116 import test_oma_bar1m_active_maintenance as risk
from tests.q12116.test_oma_risk_actions import actual_health

SEED = 20261280


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "cash", "lots", "fees"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth,capital", [(1, 300), (8, 300), (9, 300), (10, 350)])
@pytest.mark.parametrize("cut", [risk.C3, risk.RECEIPT - 1, risk.RECEIPT])
def test_ag280_h1_maintenance_cancel_ioc_order_and_reconnect_both_feedbacks(
    request, feedback: str, depth: int, capital: int, cut: int
):
    req = risk.active_request()
    req = replace(
        req,
        financial=replace(
            req.financial, opening_balances=((0, 1, (capital, *risk.ZERO[1:])),)
        ),
    )
    cash_after = capital - 4 - 34 * depth
    before = 13 - 2 * (capital - 2 - 350)
    after = 1.3 * (10 - depth) - 2 * (cash_after - 35 * (10 - depth))
    rejection = None
    if after > before:
        rejection = "order risk worsens maintenance deficit"
    elif cash_after < 0:
        rejection = "INSUFFICIENT_NATIVE_CURRENCY"
    closed = 0 if rejection else depth

    inputs = risk.maintenance_inputs(depth=depth, future_high="124")
    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        assert bool(actor.fill_views) == (cut >= risk.RECEIPT)
        checkpoint = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        expected_facts = risk.facts(result)

    (cancel,) = [r for r in risk.reports(result) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    assert cancel["terminal_unfilled_count"] == 4
    entry = risk.fills(result)[0]
    if rejection:
        (liq,) = [r for r in risk.reports(result) if r["order_id"] == risk.REDUCTION and r["reason"] == rejection]
    else:
        liq = risk.fills(result)[1]
    assert entry["report_id"] < cancel["report_id"] < liq["report_id"]
    assert all(risk._clock(x) == (risk.C3, risk.C3, risk.RECEIPT) for x in (entry, cancel, liq))

    (cash_row,) = [r for r in risk._rows(result, "account.terminal_balances") if r["currency"] == 1]
    got = {
        "fills": [(int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])) for f in risk.fills(result)],
        "cash": (int(cash_row["available"]), int(cash_row["reserved"])),
        "lots": sum(int(p["lots"]) for p in risk._rows(result, "account.terminal_positions")),
        "fees": [int(f["count"]) for f in risk._rows(result, "account.fees")],
    }
    exp = {
        "fills": [(risk.ENTRY, 10, 100)] + ([(risk.REDUCTION, closed, 66)] if closed else []),
        "cash": (cash_after if closed else capital - 2, 0),
        "lots": 10 - closed,
        "fees": [2, 2] if closed else [2],
    }
    assert _first_diff(got, exp) is None, (got, exp)

    packet = risk.Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        assert risk.facts(cold.result(finalize=True)) == expected_facts
        assert restored.caller() == actor.caller()

    mut_pin = None
    if feedback == risk.FEEDBACK_POLICIES[0] and depth == 8 and capital == 300 and cut == risk.RECEIPT - 1:
        mut = deepcopy(got)
        mut["cash"] = (mut["cash"][0] - 1, 0)
        mut_pin = _first_diff(mut, exp)
        assert mut_pin == "cash"

    _record({
        "test_id": request.node.nodeid,
        "round": "AG280",
        "kind": "regression",
        "tag": "ENGINE",
        "feedback": feedback,
        "depth": depth,
        "capital": capital,
        "cut": cut,
        "closed": closed,
        "rejection": rejection,
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("mark", ["61", "62"])
@pytest.mark.parametrize("cut", [risk.C3, risk.RECEIPT - 1, risk.RECEIPT])
def test_ag280_h1b_tp_partial_fixed_capital_mark_1tick_threshold_and_reconnect(
    request, feedback: str, mark: str, cut: int
):
    base = risk.active_request()
    orders = base.financial.order_bundle
    (camp,) = orders.algorithm_bundle.tasks
    tp = FillProfitTarget(
        trigger=LevelSpecV1("distance_ticks", 5),
        limit=LevelSpecV1("distance_ticks", 8),
        quantity=QuantitySpecV1("share", 2, 5),
        rounding=RoundingMode.EXACT,
    )
    camp2 = replace(camp, policy=replace(camp.policy, take_profits=(tp,)))
    req = replace(
        base,
        financial=replace(
            base.financial,
            order_bundle=replace(orders, algorithm_bundle=ExecutionAlgorithmBundle(tasks=(camp2,))),
            opening_balances=((0, 1, (300, *risk.ZERO[1:])),),
        ),
    )
    inp = risk.maintenance_inputs(depth=4, first_mark=mark, future_mark=mark, future_high="124")
    bars = [r.to_dict() for r in inp.execution_minutes.rows]
    bars[0]["payload"]["volume"] = "12"
    inputs = replace(inp, execution_minutes=risk.derivative_bundle("a201-exec-tp", (bars,)))

    m_int = int(mark)
    pre_nav = 2.0 * (312 + 8 * (m_int - 100))
    pre_mm = 0.01 * 2.0 * 8 * m_int
    pre_shortfall = max(0.0, pre_mm - pre_nav)
    breached = pre_shortfall > 0.0
    assert breached == (mark == "61")

    prepared = risk.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        assert bool(actor.fill_views) == (cut >= risk.RECEIPT)
        checkpoint = warm.checkpoint(caller_schema=risk.CALLER, caller_state=actor.caller())
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        expected_facts = risk.facts(result)

    fl = risk.fills(result)
    (cash_row,) = [r for r in risk._rows(result, "account.terminal_balances") if r["currency"] == 1]
    got = {
        "fills": [(int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])) for f in fl],
        "cash": (int(cash_row["available"]), int(cash_row["reserved"])),
        "lots": sum(int(p["lots"]) for p in risk._rows(result, "account.terminal_positions")),
        "fees": [int(f["count"]) for f in risk._rows(result, "account.fees")],
    }
    health = actual_health(result)
    if breached:
        exp = {
            "fills": [(risk.ENTRY, 10, 100), (101, 2, 108), (risk.REDUCTION, 4, 66)],
            "cash": (174, 0),
            "lots": 4,
            "fees": [2, 2, 2],
        }
        (cancel,) = [r for r in risk.reports(result) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
        assert (cancel["order_id"], cancel["filled_count"], cancel["terminal_unfilled_count"]) == (101, 2, 2)
        assert fl[0]["report_id"] < fl[1]["report_id"] < cancel["report_id"] < fl[2]["report_id"]
        assert all(risk._clock(x) == (risk.C3, risk.C3, risk.RECEIPT) for x in (*fl, cancel))
        assert health == pytest.approx((36.0, 4.88, 0.0))
    else:
        exp = {
            "fills": [(risk.ENTRY, 10, 100), (101, 2, 108), (101, 2, 108)],
            "cash": (326, 0),
            "lots": 6,
            "fees": [2, 2, 2],
        }
        assert not [r for r in risk.reports(result) if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
        assert not [r for r in risk.reports(result) if r["order_id"] == risk.REDUCTION]
        assert risk._clock(fl[0]) == (risk.C3, risk.C3, risk.RECEIPT)
        assert risk._clock(fl[1]) == (risk.C3, risk.C3, risk.RECEIPT)
        assert risk._clock(fl[2]) == (risk.C3 + MINUTE, risk.C3 + MINUTE, risk.RECEIPT + MINUTE)
        assert health == pytest.approx((196.0, 7.44, 0.0))

    assert _first_diff(got, exp) is None, (feedback, mark, cut, got, exp)

    packet = risk.Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        assert risk.facts(cold.result(finalize=True)) == expected_facts
        assert restored.caller() == actor.caller()

    mut_pins = None
    if feedback == risk.FEEDBACK_POLICIES[0] and mark == "61" and cut == risk.RECEIPT - 1:
        mut_cash = deepcopy(got)
        mut_cash["cash"] = (mut_cash["cash"][0] - 1, 0)
        assert _first_diff(mut_cash, exp) == "cash"
        mut_fill = deepcopy(got)
        mut_fill["fills"].pop()
        assert _first_diff(mut_fill, exp) == "fills"
        mut_pins = {"cash_minus_1": "cash", "drop_forced_ioc": "fills"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG280",
        "kind": "new",
        "tag": "ENGINE",
        "feedback": feedback,
        "mark": mark,
        "cut": cut,
        "pre_shortfall": round(pre_shortfall, 6),
        "post_health": [round(float(x), 6) for x in health],
        "breached": breached,
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("feedback", joint.FEEDBACK_POLICIES)
@pytest.mark.parametrize("future", ["65", "100"])
def test_ag280_h2_separate_bar1m_joint_margin_stress_and_restore(
    request, feedback: str, future: str
):
    # Separate joint-stress route from H1/H1b
    r, m = joint.case(40, future=future)
    prepared = joint.prepare_bar1m_close(r, m, feedback_policy=feedback)
    assert BAR_JOINT_CAPABILITY in prepared.request.handshake.required_capabilities
    actor = joint.PoolActor()
    out = joint.endpoint().simulate(financial_request=r, market_inputs=m, strategy=actor, feedback_policy=feedback)
    (pool,) = out.native.risk_summary()["actual"]["margin_pools"]
    lots = 10 - (2 if future == "65" else 0)
    quote = 85 - 4 + 24 - 2 + (2 * (83 - 100) - 2 if future == "65" else 0)
    nav_fn = lambda mk: 2 * (quote + (lots + 1) * (mk - 100) + 6 * (110 - mk))
    assert pool["nav"] == nav_fn(int(future))
    assert pool["scenarios"][0]["nav"] == nav_fn(40)
    assert pool["maintenance_margin"] == pytest.approx(0.1 * (nav_fn(int(future)) - nav_fn(40)))

    prefix = joint.PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=joint.C3 + 10) as runner:
        runner.drain(prefix)
        packet = runner.checkpoint(caller_schema="joint", caller_state=json.dumps(prefix.views).encode())
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema="joint"
    )
    with cold:
        observed = joint.PoolActor(json.loads(state))
        cold.append(joint.END, expected_generation=0)
        cold.drain(observed)
        recovered = cold.result(finalize=True)
    assert joint.facts(recovered) == joint.facts(out)
    assert recovered.native.risk_summary() == out.native.risk_summary()
    _record({
        "test_id": request.node.nodeid,
        "round": "AG280",
        "kind": "regression",
        "tag": "ENGINE",
        "mechanism": "separate_bar1m_joint_margin",
        "feedback": feedback,
        "future": future,
        "nav": pool["nav"],
        "stress_nav": pool["scenarios"][0]["nav"],
    })


def test_ag280_h3_joint_pool_relabel_guard(request):
    r, m = joint.case(40)
    with pytest.raises(ValueError, match="pool"):
        joint.prepare_bar1m_close(
            r,
            replace(m, cross_margin_pool_id=700),
            feedback_policy=joint.FEEDBACK_POLICIES[0],
        )
    _record({"test_id": request.node.nodeid, "round": "AG280", "kind": "new", "tag": "GUARD", "guard": "joint_pool_relabel"})
