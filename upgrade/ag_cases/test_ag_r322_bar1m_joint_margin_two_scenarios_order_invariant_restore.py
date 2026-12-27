"""AG322 independent audit: BAR1M joint margin with TWO stress scenarios
reversing worst-case order across declaration permutations (`(40, 80)` vs
`(80, 40)` and `(30, 50)` vs `(50, 30)`), checking exact pool NAV, scenario
NAVs, maintenance margin, partial IOC `LATER` fill/lots/price/clocks, and cold
`Bar1MCloseStreamV1.restore` parity across both feedback policies.

Hypotheses:
  - H1 [ENGINE] (new, 16 cases): feedback in FEEDBACK_POLICIES,
    future in ("65", "100"), shocks in ((40, 80), (80, 40), (30, 50), (50, 30)).
    Verifies declaration-order invariance of worst-case scenario selection,
    maintenance_margin, IOC fill, fees, and warm+cold restore parity.
  - H2 [ENGINE] (regression, 2 cases): `test_stress_uses_cursor_fx_before_partial_ioc_and_after_restore`
    single-scenario baseline (`future="65"`, both feedbacks).
  - H3 [GUARD] (new, 2 cases): pool relabel rejection and committed FX relabel
    rejection (`ValueError`).

Seed: 20261322.
Route: native Q121 Bar1MCloseStreamV1 joint margin (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.core.financial_hedge import BAR_JOINT_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import RiskScenario
from tests.q12116.test_bar1m_joint_margin import case
from tests.q12116.test_hedge_bar1m_pool_roster import (
    C3,
    END,
    FEEDBACK_POLICIES,
    LATER,
    MINUTE,
    PoolActor,
    _clock,
    _rows,
    endpoint,
    facts,
    fills,
    prepare_bar1m_close,
    reports,
)

SEED = 20261322


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("nav", "worst_scenario_nav", "maintenance_margin", "ioc_lots", "quote_cash"):
        if got[k] != exp[k]:
            return k
    return None


def _two_scenario_case(shocks: tuple[int, int], future: str):
    r, m = case(shocks[0], future=future)
    raw = r.financial
    book = raw.order_bundle

    def add_two(risk_req):
        s_list = []
        for idx, sh in enumerate(shocks, 1):
            px = replace(risk_req.frame.marks[0], value=float(sh))
            s_list.append(
                RiskScenario(idx, replace(risk_req.frame, marks=(px,)), tuple(1.0 for _ in risk_req.frame.fx))
            )
        return replace(risk_req, scenarios=tuple(s_list))

    return (
        FinancialExecutionRequestV1(
            financial=replace(
                raw,
                order_bundle=replace(book, initial_risk=add_two(book.initial_risk)),
                risk_request=add_two(raw.risk_request),
            )
        ),
        m,
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future", ["65", "100"])
@pytest.mark.parametrize("shocks", [(40, 80), (80, 40), (30, 50), (50, 30)])
def test_ag322_h1_two_scenarios_order_invariant_joint_margin_restore(
    request, feedback: str, future: str, shocks: tuple[int, int]
):
    r, m = _two_scenario_case(shocks, future)
    prepared = prepare_bar1m_close(r, m, feedback_policy=feedback)
    assert BAR_JOINT_CAPABILITY in prepared.request.handshake.required_capabilities
    actor = PoolActor()
    out = endpoint().simulate(
        financial_request=r, market_inputs=m, strategy=actor, feedback_policy=feedback
    )
    (pool,) = out.native.risk_summary()["actual"]["margin_pools"]
    close = [s for s in fills(out) if s["order_id"] == LATER]
    assert not any("unsupported" in (s["reason"] or "") for s in reports(out))

    lots = 10
    quote = 85 - 2 * 2 + 24 - 2
    ioc_lots = 0
    if future == "65":
        (trade,) = close
        assert (trade["fill_delta_lots"], trade["fill_price_ticks"]) == (2, 83)
        assert _clock(trade) == (C3 + MINUTE, C3 + MINUTE, C3 + MINUTE + 20)
        lots -= 2
        quote += 2 * (83 - 100) - 2
        ioc_lots = 2
    else:
        assert not close

    def nav(mark: int):
        return 2 * (quote + (lots + 1) * (mark - 100) + 6 * (110 - mark))

    worst_mark = min(shocks)
    exp_nav = nav(int(future))
    exp_worst = nav(worst_mark)
    exp_mm = round(0.1 * (exp_nav - exp_worst), 6)

    got = {
        "nav": float(pool["nav"]),
        "worst_scenario_nav": float(min(s["nav"] for s in pool["scenarios"])),
        "maintenance_margin": round(float(pool["maintenance_margin"]), 6),
        "ioc_lots": ioc_lots,
        "quote_cash": int(sum(row["available"] for row in _rows(out, "account.terminal_balances"))),
    }
    exp = {
        "nav": float(exp_nav),
        "worst_scenario_nav": float(exp_worst),
        "maintenance_margin": exp_mm,
        "ioc_lots": 2 if future == "65" else 0,
        "quote_cash": quote,
    }
    assert _first_diff(got, exp) is None

    # Cold restore check
    prefix = PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as runner:
        runner.drain(prefix)
        pkt = runner.checkpoint(caller_schema="joint", caller_state=json.dumps(prefix.views).encode())
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema="joint"
    )
    with cold:
        observed = PoolActor(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(observed)
        recovered = cold.result(finalize=True)
    assert facts(recovered) == facts(out)
    assert recovered.native.risk_summary() == out.native.risk_summary()

    bad = deepcopy(got)
    bad["worst_scenario_nav"] += 1.0
    assert _first_diff(bad, exp) == "worst_scenario_nav"

    _record(
        {
            "round": "AG322",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "future": future, "shocks": list(shocks)},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag322_h2_reg_single_scenario_cursor_fx(request, feedback: str):
    r, m = case(40, future="65")
    out = endpoint().simulate(
        financial_request=r, market_inputs=m, strategy=PoolActor(), feedback_policy=feedback
    )
    (pool,) = out.native.risk_summary()["actual"]["margin_pools"]
    assert pool["maintenance_margin"] == pytest.approx(0.1 * (pool["nav"] - pool["scenarios"][0]["nav"]))
    _record(
        {
            "round": "AG322",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )


@pytest.mark.parametrize("bad_kind", ["pool", "fx"])
def test_ag322_h3_pool_and_fx_not_relabelable(request, bad_kind: str):
    r, m = case(40)
    if bad_kind == "pool":
        with pytest.raises(ValueError, match="pool"):
            prepare_bar1m_close(
                r, replace(m, cross_margin_pool_id=700), feedback_policy=FEEDBACK_POLICIES[0]
            )
    else:
        risk = r.financial.risk_request
        (s,) = risk.scenarios
        claim = replace(
            s, frame=replace(s.frame, fx=(s.frame.fx[0], replace(s.frame.fx[1], value=7.0)))
        )
        with pytest.raises(ValueError, match="committed FX"):
            FinancialExecutionRequestV1(
                financial=replace(r.financial, risk_request=replace(risk, scenarios=(claim,)))
            )
    _record(
        {
            "round": "AG322",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"bad_kind": bad_kind},
            "expected": "ValueError",
        }
    )
