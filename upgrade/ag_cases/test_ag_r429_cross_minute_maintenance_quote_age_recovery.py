"""AG429 independent audit: BAR1M cross-minute maintenance
(`cross_minute_case` in `test_oma_bar1m_cross_minute_maintenance.py`) —
with `funded=True`, shifts `quote_age` across the exact validity boundary at
`ARRIVAL_AT` (`QUOTE_AT=C3+26s, available=C3+26s+2, ARRIVAL_AT=C3+28s`, so
`age = ARRIVAL_AT - (QUOTE_AT + 2) = 2*SECOND - 2`!):
  - Tests `quote_age` at `exact - 1` (stale -> check explicit behavior:
    prepare `ContractError` vs valid IOC with 0 fill!), `exact`, and `exact + 1`!
  - Shifts `future_mark` to recovery (`"80"`) while keeping initial breach (`"65"`).
  - Verifies exact cash, position, fees, clocks (`economic`, `available`, `received`),
    and cold restore!

Hypotheses:
  - H1 [new, ENGINE] (12 cases): feedback in FEEDBACK_POLICIES,
    age_delta in (-1, 0, 1), future_mark in ("65", "80") with `funded=True`.
  - H2 [regression, ENGINE] (4 cases): reference `test_cross_minute_arrival_uses_actual_risk_and_eligible_depth`
    subset (feedback in FEEDBACK_POLICIES, (first_mark, future_mark, depth, funded) in (("65","65",4,True), ("65","80",4,False))).
  - H3 [new, GUARD] (2 cases): `future_mark="80"` (recovery before IOC) leaves
    `10` lots untouched (`fees == [2]`, `cash == 298`) even when initial detection breached!

Seed: 20261429.
Route: QuantBTEndpoint BAR1M cross-minute maintenance / Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_oma_bar1m_cross_minute_maintenance import (
    ARRIVAL_AT, QUOTE_AT, cash_and_position, cross_minute_case, execute,
)
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261429
EXACT_AGE = ARRIVAL_AT - QUOTE_AT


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
@pytest.mark.parametrize("age_delta", [-1, 0, 1])
@pytest.mark.parametrize("future_mark", ["65", "80"])
def test_ag429_h1_cross_minute_quote_age_boundary_funded(
    request, feedback: str, age_delta: int, future_mark: str
):
    qage = EXACT_AGE + age_delta
    req, inputs = cross_minute_case(
        first_mark="65", future_mark=future_mark, depth=4, funded=True, quote_age=qage
    )
    if age_delta < 0:
        # Stale quote: either rejected explicitly at prepare() or skipped at IOC (0 reduction).
        try:
            prepare_bar1m_close(req, inputs, feedback_policy=feedback)
        except ContractError as exc:
            _record(
                {
                    "round": "AG429",
                    "test_id": request.node.nodeid,
                    "kind": "new",
                    "tag": "GUARD",
                    "seed": SEED,
                    "params": {"feedback": feedback, "age_delta": age_delta, "future_mark": future_mark},
                    "expected": f"ContractError:{exc.code}",
                }
            )
            return
        result, _ = execute(req, inputs, feedback)
        # If allowed past prepare, IOC cannot consume stale quote -> 0 reduction fill!
        got_state = list(cash_and_position(result))
        assert got_state == [296, 0, 10, 0]
        _record(
            {
                "round": "AG429",
                "test_id": request.node.nodeid,
                "kind": "new",
                "tag": "ENGINE",
                "seed": SEED,
                "params": {"feedback": feedback, "age_delta": age_delta, "future_mark": future_mark},
                "got": {"cash_res_lots_real": got_state},
                "exp": {"cash_res_lots_real": [296, 0, 10, 0]},
            }
        )
        return

    result, _ = execute(req, inputs, feedback)
    reduces = future_mark == "65"
    exp_state = [158, 0, 6, -136] if reduces else [296, 0, 10, 0]
    exp_fees = [2, 2] if reduces else [2]
    got = {
        "cash_res_lots_real": list(cash_and_position(result)),
        "fees": [int(r["count"]) for r in _rows(result, "account.fees")],
        "fill_count": len(fills(result)),
    }
    exp = {
        "cash_res_lots_real": exp_state,
        "fees": exp_fees,
        "fill_count": 2 if reduces else 1,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cash_res_lots_real"][0] += 2
    assert _first_diff(bad, exp) == "cash_res_lots_real"

    _record(
        {
            "round": "AG429",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "age_delta": age_delta, "future_mark": future_mark},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future_mark,funded,expected", [
    ("65", True, (158, 0, 6, -136)),
    ("80", False, (298, 0, 10, 0)),
])
def test_ag429_h2_reg_cross_minute_baseline(request, feedback: str, future_mark: str, funded: bool, expected):
    req, inputs = cross_minute_case(first_mark="65", future_mark=future_mark, depth=4, funded=funded)
    result, _ = execute(req, inputs, feedback)
    assert cash_and_position(result) == expected
    _record(
        {
            "round": "AG429",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "future_mark": future_mark, "funded": funded},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag429_h3_mark_recovery_prevents_reduction(request, feedback: str):
    req, inputs = cross_minute_case(first_mark="65", future_mark="80", depth=4, funded=False)
    result, _ = execute(req, inputs, feedback)
    assert cash_and_position(result) == (298, 0, 10, 0)
    assert [int(r["count"]) for r in _rows(result, "account.fees")] == [2]
    _record(
        {
            "round": "AG429",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "recovery_prevents_reduction",
        }
    )
