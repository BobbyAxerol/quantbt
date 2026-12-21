"""AG401 independent audit (attempt-002 RETEST): BAR1M joint margin — keeps one
stress shock mark fixed and sweeps stress levels strictly across the exact IM
admission boundary (`shock in (15, 20, 21, 25, 40)` with `future in ("65", "100")`)
across both `FEEDBACK_POLICIES`. Predicts admission of order `100` purely from
the independent formula `Decimal("0.12") * 11 * (100 - shock) <= Decimal(109 - 4)`
(NEVER derived from runtime output or hardcoded `shock >= 25`!), verifies exact
order set, `nav`/`scenarios[0]['nav']`/`maintenance_margin` via `Decimal`,
terminal balances, and cold restore!

Hypotheses:
  - H1 [new, ENGINE] (20 cases): feedback in FEEDBACK_POLICIES,
    shock in (15, 20, 21, 25, 40), future in ("65", "100") — independent IM
    formula predicts `shock=20` reject (`105.6 > 105`) and `shock=21` admit
    (`104.28 <= 105`).
  - H2 [regression, ENGINE] (2 cases): reference `test_stressed_admission_changes_the_actual_order_set`
    (`shock in (1, 40)`).
  - H3 [new, GUARD] (2 cases): `pool_and_fx_are_not_user_relabelable` rejects
    relabeled `cross_margin_pool_id=700` and mutated `committed FX`.

Seed: 20261401.
Route: Bar1MCloseStreamV1 checkpoint/restore / joint margin stress.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.core.financial_hedge import BAR_JOINT_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_bar1m_joint_margin import (
    C3,
    END,
    FEEDBACK_POLICIES,
    LATER,
    MINUTE,
    PoolActor,
    _clock,
    _rows,
    case,
    endpoint,
    facts,
    fills,
    prepare_bar1m_close,
    reports,
)

SEED = 20261401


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
@pytest.mark.parametrize("shock", [15, 20, 21, 25, 40])
@pytest.mark.parametrize("future", ["65", "100"])
def test_ag401_h1_joint_margin_stress_sweep_and_restore(
    request, feedback: str, shock: int, future: str
):
    r, m = case(shock, future=future)
    prepared = prepare_bar1m_close(r, m, feedback_policy=feedback)
    assert BAR_JOINT_CAPABILITY in prepared.request.handshake.required_capabilities
    actor = PoolActor()
    out = endpoint().simulate(financial_request=r, market_inputs=m, strategy=actor, feedback_policy=feedback)
    (pool,) = out.native.risk_summary()["actual"]["margin_pools"]
    c3_ids = [int(f["order_id"]) for f in fills(out) if _clock(f)[0] == C3]
    # Independent IM admission oracle (per Codex 09:57:35Z):
    # Initial pool capital is 85 + 24 = 109; orders 29 & 31 charge 2+2 = 4 in fees -> 105 left.
    # Order 100 (10 long lots) + standing 1 long lot = 11 long lots stressed to `shock` from 100,
    # requiring 12% IM margin against `109 - 4`!
    stress_im = Decimal("0.12") * Decimal(11) * Decimal(100 - shock)
    has_100 = stress_im <= Decimal(109 - 4)
    close = [s for s in fills(out) if s["order_id"] == LATER]
    assert not any("unsupported" in (s["reason"] or "") for s in reports(out))

    lots = 10 if has_100 else 0
    # Order 29 (fee 2) + order 31 (fee 2) always fill; order 100 (fee 2) fills iff has_100.
    quote = 85 + 24 - 4 - (2 if has_100 else 0)
    # When future==65 and has_100, LATER closes 2 @ 83.
    if has_100 and future == "65":
        lots -= 2
        quote += 2 * (83 - 100) - 2

    def nav_fn(mark: int) -> Decimal:
        return Decimal(2) * (Decimal(quote) + Decimal(lots + 1) * Decimal(mark - 100) + Decimal(6) * Decimal(110 - mark))

    exp_nav = nav_fn(int(future))
    exp_snav = nav_fn(shock)
    exp_mm = max(Decimal(0), Decimal("0.1") * (exp_nav - exp_snav))

    # Verify cold restore matches
    prefix = PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as runner:
        runner.drain(prefix)
        pkt = runner.checkpoint(caller_schema="ag401", caller_state=json.dumps(prefix.views).encode())
    cold, state = Bar1MCloseStreamV1.restore(prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema="ag401")
    with cold:
        obs = PoolActor(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(obs)
        rec = cold.result(finalize=True)
    restore_ok = facts(rec) == facts(out) and rec.native.risk_summary() == out.native.risk_summary() and obs.views == actor.views

    got = {
        "c3_order_ids": c3_ids,
        "later_count": len(close),
        "quote_avail": int(sum(row["available"] for row in _rows(out, "account.terminal_balances"))),
        "pool_nav": format(Decimal(str(pool["nav"])).normalize(), "f"),
        "scenario_nav": format(Decimal(str(pool["scenarios"][0]["nav"])).normalize(), "f"),
        "mm": format(Decimal(str(round(float(pool["maintenance_margin"]), 8))).normalize(), "f"),
        "restore_ok": restore_ok,
    }
    exp = {
        "c3_order_ids": [29, 100, 31] if has_100 else [29, 31],
        "later_count": 1 if (has_100 and future == "65") else 0,
        "quote_avail": quote,
        "pool_nav": format(exp_nav.normalize(), "f"),
        "scenario_nav": format(exp_snav.normalize(), "f"),
        "mm": format(Decimal(str(round(float(exp_mm), 8))).normalize(), "f"),
        "restore_ok": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["quote_avail"] += 1
    assert _first_diff(bad, exp) == "quote_avail"

    _record(
        {
            "round": "AG401",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "shock": shock, "future": future},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("shock", [1, 40])
def test_ag401_h2_reg_stressed_admission_order_set(request, shock: int):
    r, m = case(shock)
    out = endpoint().simulate(financial_request=r, market_inputs=m, strategy=PoolActor(), feedback_policy=FEEDBACK_POLICIES[0])
    ids = [(f["order_id"], f["fill_delta_lots"]) for f in fills(out) if _clock(f)[0] == C3]
    assert ids == ([(29, 1), (100, 10), (31, 6)] if shock == 40 else [(29, 1), (31, 6)])
    _record(
        {
            "round": "AG401",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"shock": shock},
        }
    )


@pytest.mark.parametrize("guard", ["relabel_pool", "mutate_fx"])
def test_ag401_h3_pool_and_fx_relabel_rejected(request, guard: str):
    r, m = case(40)
    if guard == "relabel_pool":
        with pytest.raises(ValueError, match="pool"):
            prepare_bar1m_close(r, replace(m, cross_margin_pool_id=700), feedback_policy=FEEDBACK_POLICIES[0])
    else:
        risk = r.financial.risk_request
        (s,) = risk.scenarios
        claim = replace(s, frame=replace(s.frame, fx=(s.frame.fx[0], replace(s.frame.fx[1], value=7.0))))
        with pytest.raises(ValueError, match="committed FX"):
            FinancialExecutionRequestV1(financial=replace(r.financial, risk_request=replace(risk, scenarios=(claim,))))
    _record(
        {
            "round": "AG401",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": guard,
        }
    )
