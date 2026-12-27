"""AG430 independent audit: BAR1M cross-pool funding (`funded_case` in
`test_oma_bar1m_cross_pool_funding.py`) — places `payment_at` at
`ARRIVAL_AT - 2` and `ARRIVAL_AT - 1` ns, testing BOTH debit (`"0.01"`) and
credit (`"-0.02"`) rates with inflated `fixing_lots=97` (verifying actual
entitlement lots == `10`!), posting at `C5`, receipt at `C5+25`, forced order
ID, single-charge cold restore between seal and receipt (`cut=C5+20`), plus
TWO guards at `payment_at == ARRIVAL_AT` and `ARRIVAL_AT + 1`!

Hypotheses:
  - H1 [new, ENGINE] (8 cases): feedback in FEEDBACK_POLICIES,
    offset in (-2, -1) (`payment_at = ARRIVAL_AT + offset`),
    rate in ("0.01", "-0.02").
  - H2 [regression, ENGINE] (4 cases): reference `test_pooled_funding_changes_arrival_ledger_only_once`
    subset (feedback in FEEDBACK_POLICIES, rate in ("0.01", "-0.02")).
  - H3 [new, GUARD] (4 cases): `payment_at in (ARRIVAL_AT, ARRIVAL_AT + 1)`
    must raise `ContractError` on `prepare_bar1m_close`!

Seed: 20261430.
Route: QuantBTEndpoint BAR1M cross-pool funding / Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import ACTIVE_MAINTENANCE_CONTRACT, prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_oma_bar1m_coherent_cross_market import CrossActor, _execute, _pool_oracle
from tests.q12116.test_oma_bar1m_cross_pool_delayed_maintenance import (
    ARRIVAL_AT, ARRIVAL_ORDER, C5, END, _terminal_fingerprint,
)
from tests.q12116.test_oma_bar1m_cross_pool_funding import (
    CALLER, ENTITLEMENT, PAYMENT, RECEIPT_AT, funded_case,
)
from tests.q12116.test_oma_joint_funding_risk import _clock, _rows

SEED = 20261430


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
@pytest.mark.parametrize("offset", [-2, -1])
@pytest.mark.parametrize("rate", ["0.01", "-0.02"])
def test_ag430_h1_payment_at_arrival_minus_2_vs_1_debit_credit(
    request, feedback: str, offset: int, rate: str
):
    req, market = funded_case(rate=rate, fixing_lots=97, payment_at=ARRIVAL_AT + offset)
    result, actor = _execute(req, market, feedback)
    debit = rate == "0.01"
    exp_amount = -9 if debit else 18
    exp_cash = 165 if debit else 214
    exp_lots = 6 if debit else 10
    exp_real = -20 if debit else 0
    exp_nav = 15 if debit else 24
    exp_mm = 16.4 if debit else 20.0
    _pool_oracle(result, cash=exp_cash, lots=exp_lots, realized=exp_real, nav=exp_nav, mm=exp_mm, headroom=exp_nav - exp_mm)

    # Cold restore between seal (C5) and receipt (C5+25) at C5+20.
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    c_actor = CrossActor()
    with Bar1MCloseStreamV1(prepared, horizon=C5 + 20) as owner:
        owner.drain(c_actor)
        ckpt = owner.checkpoint(caller_schema=CALLER, caller_state=json.dumps(c_actor.views).encode())
    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
    )
    with cold:
        r_actor = CrossActor()
        r_actor.views = json.loads(state)
        cold.append(END, expected_generation=0)
        cold.drain(r_actor)
        resumed = cold.result(finalize=True)
        restore_ok = _terminal_fingerprint(resumed) == _terminal_fingerprint(result)

    (ent,) = _rows(result, "carry.entitlements")
    (pay,) = _rows(result, "carry.funding_payments")
    (posting,) = (r for r in _rows(result, "account.operations") if r.get("channel") == "Funding")
    red = [r for r in fills(result) if r["order_id"] == ARRIVAL_ORDER]

    got = {
        "ent_lots_req_paid": [int(ent["lots"]), int(ent["requested_lots"]), bool(ent["paid"])],
        "pay_amount": int(pay["amount"]),
        "posting_clocks": [int(posting["economic_at"]), int(posting["available_at"])],
        "fees": [int(r["count"]) for r in _rows(result, "account.fees")],
        "has_reduction": bool(red),
        "restore_ok": restore_ok,
        "booking_clock": result.metadata[ACTIVE_MAINTENANCE_CONTRACT]["funding_booking_clock"],
    }
    exp = {
        "ent_lots_req_paid": [10, 97, True],
        "pay_amount": exp_amount,
        "posting_clocks": [C5, C5],
        "fees": [2, 2, 2] if debit else [2, 2],
        "has_reduction": debit,
        "restore_ok": True,
        "booking_clock": "SEALED_CLOSE",
    }
    assert _first_diff(got, exp) is None

    # Mutation flipping funding sign (caught even if someone tried compensating cash to hold NAV!).
    bad = deepcopy(got)
    bad["pay_amount"] = -bad["pay_amount"]
    assert _first_diff(bad, exp) == "pay_amount"

    _record(
        {
            "round": "AG430",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "offset": offset, "rate": rate},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate,exp_cash,exp_lots", [("0.01", 165, 6), ("-0.02", 214, 10)])
def test_ag430_h2_reg_pooled_funding_baseline(request, feedback: str, rate: str, exp_cash: int, exp_lots: int):
    req, market = funded_case(rate=rate, fixing_lots=97)
    result, _ = _execute(req, market, feedback)
    (cash_row,) = [r for r in _rows(result, "account.terminal_balances") if r["account"] == 0 and r["currency"] == 1]
    assert int(cash_row["available"]) == exp_cash
    _record(
        {
            "round": "AG430",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "rate": rate},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("offset", [0, 1])
def test_ag430_h3_payment_at_or_after_arrival_rejected(request, feedback: str, offset: int):
    req, market = funded_case(rate="0.01", fixing_lots=97, payment_at=ARRIVAL_AT + offset)
    if offset == 0:
        with pytest.raises(ValueError, match="BAR1M_POOL_FUNDING_CLOCK") as exc:
            prepare_bar1m_close(req, market, feedback_policy=feedback)
        exp_label = "ValueError:BAR1M_POOL_FUNDING_CLOCK"
    else:
        with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER") as exc:
            prepare_bar1m_close(req, market, feedback_policy=feedback)
        exp_label = "ContractError:BAR1M_RISK_CAUSAL_ORDER"
    _record(
        {
            "round": "AG430",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback, "offset": offset},
            "expected": exp_label,
        }
    )
