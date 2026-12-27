"""AG434 independent audit: BAR1M intraminute funding
(`test_oma_bar1m_intraminute_funding.py`). With `mark="81"`, `entry=10 @ 100`,
`capital=200`, zero fees, tests `bill in (1, 2, 3)` (`rate in ("0.001", "0.002",
"0.003")`) across `depth in (0, 1, 3)` at `price=82`:
  - Computes pre-reduction `equity = 2 * (10 - bill)` (`18, 16, 14`) and
    `MM = 2 * 0.01 * 81 * 10 = 16.2` independently (`FX=2`, NOT hardcoding 4 lots!).
  - At `bill=1`: `18 >= 16.2` (healthy -> `0` reduction lots!).
  - At `bill=2`: `16 < 16.2` (deficit `0.2` -> reduces `min(depth, 1)` lot @ 82!).
  - At `bill=3`: `14 < 16.2` (deficit `2.2` -> reduces `min(depth, ceil_lots)` lots @ 82!).
  - Also shifts `payment_received` (`PAYMENT_AT + 2` vs `PAYMENT_AT + 10`) keeping
    fixing and reduction authority identical, plus `entry_after_entitlement=True`
    guard!

Hypotheses:
  - H1 [new, ENGINE] (18 cases): feedback in FEEDBACK_POLICIES,
    rate in ("0.001", "0.002", "0.003"), depth in (0, 1, 3).
  - H1b [new, ENGINE] (4 cases): shift `payment_received in (PAYMENT_AT + 2, PAYMENT_AT + 10)`
    at `rate="0.002", depth=3` across `FEEDBACK_POLICIES`.
  - H2 [regression, ENGINE] (2 cases): `funded=False, depth=4` control across `FEEDBACK_POLICIES`.
  - H3 [new, GUARD] (2 cases): `entry_after_entitlement=True` produces `0` funding
    amount and `0` reduction across `FEEDBACK_POLICIES`.

Seed: 20261434.
Route: QuantBTEndpoint BAR1M intraminute funding.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_oma_bar1m_intraminute_funding import (
    PAYMENT_AT,
    execute,
    market,
)
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261434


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


def _expected_reduction_lots(bill: int, depth: int, max_lots: int = 4) -> int:
    # FX=2; initial cash=200, entry 10@100, mark=81, MM ratio=1% -> MM = 16.2.
    # Pre-reduction equity = 2*(10 - bill):
    #   - bill=1 -> equity=18 >= 16.2 (healthy -> 0 reduction!)
    #   - bill=2 -> equity=16 < 16.2 (deficit 0.2 -> mandate fires up to max_lots=4, fills min(depth, 4))
    #   - bill=3 -> equity=14 < 16.2 (deficit 2.2 -> mandate fires up to max_lots=4, fills min(depth, 4))
    eq = Decimal(2) * Decimal(10 - bill)
    mm = Decimal(2) * Decimal("0.01") * Decimal(81) * Decimal(10)
    return 0 if eq >= mm else min(depth, max_lots)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate", ["0.001", "0.002", "0.003"])
@pytest.mark.parametrize("depth", [0, 1, 3])
def test_ag434_h1_funding_bill_1_2_3_and_depth_0_1_3(
    request, feedback: str, rate: str, depth: int
):
    bill = int(Decimal(rate) * Decimal(1000))
    inputs = market(depth=depth, funded=True, rate=rate, mark="81")
    result, _ = execute(inputs, feedback)
    exp_red = _expected_reduction_lots(bill, depth)
    exp_lots = 10 - exp_red
    exp_cash = 200 - bill + exp_red * (82 - 100)
    (bal,) = _rows(result, "account.terminal_balances")
    (pos,) = _rows(result, "account.terminal_positions")
    (pay,) = _rows(result, "carry.funding_payments")

    got = {
        "funding_amount": int(pay["amount"]),
        "red_lots": int(sum(f["fill_delta_lots"] for f in fills(result) if f["order_id"] != 100)),
        "terminal_lots": int(pos["lots"]),
        "cash_avail": int(bal["available"]),
    }
    exp = {
        "funding_amount": -bill,
        "red_lots": exp_red,
        "terminal_lots": exp_lots,
        "cash_avail": exp_cash,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["funding_amount"] = 0
    assert _first_diff(bad, exp) == "funding_amount"

    _record(
        {
            "round": "AG434",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "bill": bill, "rate": rate, "depth": depth},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("pay_recv", [PAYMENT_AT + 2, PAYMENT_AT + 10])
def test_ag434_h1b_shift_payment_receipt_preserves_fixing_and_reduction(
    request, feedback: str, pay_recv: int
):
    inputs = market(depth=3, funded=True, rate="0.002", mark="81", payment_received=pay_recv)
    result, _ = execute(inputs, feedback)
    (pay,) = _rows(result, "carry.funding_payments")
    (pos,) = _rows(result, "account.terminal_positions")
    assert int(pay["amount"]) == -2
    assert int(pos["lots"]) == 10 - _expected_reduction_lots(2, 3)
    _record(
        {
            "round": "AG434",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "pay_recv": pay_recv},
            "expected": "fixing_and_reduction_invariant_to_receipt",
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag434_h2_reg_unfunded_depth4_control(request, feedback: str):
    result, _ = execute(market(depth=4, funded=False, mark="81"), feedback)
    assert _rows(result, "carry.funding_payments") == []
    (pos,) = _rows(result, "account.terminal_positions")
    assert int(pos["lots"]) == 10
    _record(
        {
            "round": "AG434",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag434_h3_entry_after_entitlement_zero_funding(request, feedback: str):
    result, _ = execute(market(depth=3, funded=True, entry_after_entitlement=True, mark="81"), feedback)
    (pay,) = _rows(result, "carry.funding_payments")
    (pos,) = _rows(result, "account.terminal_positions")
    assert int(pay["amount"]) == 0
    assert int(pos["lots"]) == 10
    _record(
        {
            "round": "AG434",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "zero_funding_zero_reduction",
        }
    )
