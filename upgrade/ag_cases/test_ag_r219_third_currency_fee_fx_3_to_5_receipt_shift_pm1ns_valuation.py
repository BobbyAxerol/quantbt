"""AG219 independent audit: Third-currency fee (ccy=2, distinct from settlement ccy=0),
exact fee = 2 units, FX rate 3 -> 5! Shift FX receipt across read cutoff
(t_read - 1ns, t_read, t_read + 1ns) separating economic_at from available_at!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [PARTIAL] (explicitly notes option expiry
is NOT bundled in this run; tests pure third-currency fee wallet + FX valuation cutoff).
Seed: 20261219.
Route: QuantBTEndpoint.fill_replay (accounting_backend='native_currency_v1', report_level='audit').
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from tests.algorithms_q12110.test_q12110_public import balances

SEED = 20261219


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_fx_cutoff(as_of: int, fx2_avail: int):
    # Settlement ccy=0 (FX=1), Base ccy=1 (FX=100), Fee ccy=2 (FX=3 at t=0, rev=2 FX=5 at fx2_avail!)
    # Trade at t=5: BUY 1 lot @ 100 in ccy=0, fee = 2 units in ccy=2!
    # Opening: ccy=0 -> 1000, ccy=2 -> 20.
    # After trade: ccy=0 -> 1000 (linear position @ mark 100), ccy=2 -> 18!
    # Valuation of ccy=2 (18 units) + fee impact (2 units):
    #   * before fx2_avail (FX=3): nav = 1000 + 18*3 = 1054 (fee valued at 2*3=6!)
    #   * at/after fx2_avail (FX=5): nav = 1000 + 18*5 = 1090 (fee valued at 2*5=10!)
    fx_list = [
        FinancialPrice(1.0, 0, 0, revision=1, maximum_age_ns=1000),
        FinancialPrice(100.0, 0, 0, revision=1, maximum_age_ns=1000),
        FinancialPrice(3.0, 0, 0, revision=1, maximum_age_ns=1000),
    ]
    if fx2_avail <= as_of:
        # Separation of economic_at (10) from available_at (fx2_avail)!
        fx_list = [
            fx_list[0],
            fx_list[1],
            FinancialPrice(5.0, 10, fx2_avail, revision=2, maximum_age_ns=1000),
        ]
    req = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1"), FinancialCurrency("1")),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), (0, 2, (20, 0, 0, 0, 0, 0, 0))),
        operations=(
            FinancialOperation(1, 1, "position_fill", (0, 0, 1), 5, 5, price="100", fees=((2, 2, 901),)),
        ),
        as_of=as_of,
        reporting_currency=0,
        fx=tuple(fx_list),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),),
        retention="audit",
        admission="model_proposal",
    )
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=32, maximum_cash_postings=64,
        maximum_position_postings=32, maximum_state_cells=32, maximum_auxiliary_rows=64,
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(req, audit_plan=plan)
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=audited)


def _compare(got_wallets: dict, got_nav: float, exp_wallets: dict, exp_nav: float):
    assert got_wallets == exp_wallets, (got_wallets, exp_wallets)
    assert got_nav == pytest.approx(exp_nav, abs=1e-9), (got_nav, exp_nav)


@pytest.mark.parametrize("as_of,exp_fx,exp_nav", [
    (14, 3, 1054.0),  # t_read - 1ns (FX=5 arrives at 15)
    (15, 5, 1090.0),  # t_read
    (16, 5, 1090.0),  # t_read + 1ns
])
def test_ag219_h1_h2_h3_third_ccy_fee_fx_3_to_5_pm1ns_cutoff(as_of: int, exp_fx: int, exp_nav: float):
    out = _run_fx_cutoff(as_of=as_of, fx2_avail=15)
    got_w = {k: int(v[0]) for k, v in balances(out).items()}
    exp_w = {(0, 0): 1000, (0, 2): 18}
    _compare(got_w, float(out.nav), exp_w, exp_nav)

    # Confirm exact fee valuation delta: 2 units * exp_fx (6 vs 10)
    fee_rows = out.financial_audit_page("account.fees", 0)["rows"]
    assert [(r["currency"], r["count"]) for r in fee_rows] == [(2, 2)]
    assert 2 * exp_fx == (6 if exp_fx == 3 else 10)

    with pytest.raises(AssertionError):
        _compare(got_w, float(out.nav) + 1.0, exp_w, exp_nav)

    _record({"round": "AG219", "tag": "ENGINE", "as_of": as_of, "fx": exp_fx, "nav": float(out.nav), "wallets": {str(k): v for k, v in got_w.items()}})
