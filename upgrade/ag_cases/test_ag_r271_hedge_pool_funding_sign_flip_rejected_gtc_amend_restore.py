"""AG271 independent audit: Hedge pool funding sign flip right as a GTC amend is
rejected (keeping original qty & reserve), shifting funding receipt clock across
cold checkpoint/restore, verifying IM, MM, fee hold, and maintenance shortfall
to the smallest minor unit (cent).

Hypotheses:
  - H1 [ENGINE]: `ladder(side=side, sizes=(2, 1), depth=5, horizon=at)` with
    funding fixing on owner 7 at t=20 and funding payment at t=23 (rate in
    ("0.01", "-0.01") -> ±400 on long / ±200 on short, shifted `received_at in (25, 29)`).
    An oversized GTC amend `edit_order(551, 21, 481, total=15)` arrives at t=23
    and MUST be rejected (exceeds close rights / wallet), keeping order 481 at
    original qty=2 and original reserve intact! Independent integer (cent) oracle
    verifies fills, balances `(available, reserved)`, positions, fees, IM, MM,
    NAV, and maintenance shortfall at every cut!
  - H2 [ENGINE]: Cold restore via `NativeFinancialStreamSessionV2.checkpoint` /
    `restore` across `cut in (22, 23, 24, 26, 29)` (straddling both the funding
    posting at t=23 AND the shifted receipt clock at 25/29!) matches direct run
    across reports, balances, positions, fees, and pool risk summary. Single-field
    negative mutation (mutating `maintenance_shortfall` or `reserved` by 1 minor
    unit) pinpointed by `_first_diff`.
  - H3 [GUARD]: Wallet short by 1 minor unit on late funding debit raises
    `ValueError("InsufficientSpendable")` with `quantbt_financial_partial.status == "INCOMPLETE"`
    and `OutcomeUnavailable` on `session.result()`.

Seed: 20261271.
Route: Hedge pool lifecycle + `NativeFinancialStreamSessionV2` (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_hedge import funding_entitlement_by_side
from quantbt.core.outcome_source import OutcomeUnavailable
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_gtc_ladder import edit_order, ladder
from tests.q12116.test_hedge_pool_manual_frontier import with_committed_marks
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_partial_cancel import _order_state

SEED = 20261271


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _build_case(side: str, rate: str, received_at: int, horizon: int, *, wallet7: int = 9400):
    req = ladder(side=side, sizes=(2, 1), depth=5, bill=0, horizon=horizon)
    body = req.financial
    book = body.order_bundle
    cmds = list(book.scheduled_commands)
    # Submit oversized amend on 481 at t=21 (effective t=23 with amend_latency_ns=2)
    cmds.append(edit_order(551, 21, 481, total=15))
    events = list(body.carry_bundle.events)
    fixing = CarryEvent(
        811, "funding_entitlement", (7, 0, 97), 20, 20, 9811, 0, reference="100"
    )
    payment = CarryEvent(
        812,
        "funding_payment",
        (811,),
        23,
        23,
        9811,
        1,
        rate=rate,
        received_at=received_at,
        causes=(811,),
    )
    for ev in (funding_entitlement_by_side(fixing, side), payment):
        if ev.available_at <= horizon:
            events.append(ev)
    bals = ((0, 0, (16000, 0, 0, 0, 0, 0, 0)), (7, 0, (wallet7, 0, 0, 0, 0, 0, 0)))
    return with_committed_marks(
        req,
        opening_balances=bals,
        order_bundle=replace(book, scheduled_commands=tuple(c for c in cmds if c.available_at <= horizon)),
        carry_bundle=CarryBundle(tuple(events)),
    )


def _extract(out) -> dict:
    return {
        "balances": {
            int(r["account"]): (int(r["available"]), int(r["reserved"]))
            for r in _rows(out, "account.terminal_balances")
        },
        "positions": [
            (int(r["account"]), r["position_side"], int(r["lots"]), int(r["realized_native_count"]))
            for r in _rows(out, "account.terminal_positions")
        ],
        "fees": [int(r["count"]) for r in _rows(out, "account.fees")],
        "pool": {
            k: round(float(_pool(out)[k]) * 100)
            for k in ("nav", "gross_exposure", "initial_margin", "maintenance_margin", "maintenance_shortfall")
        },
        "funding": [int(r["amount"]) for r in _rows(out, "carry.funding_payments")],
    }


def _first_diff(got: dict, exp: dict):
    for k in ("balances", "positions", "fees", "funding"):
        if got[k] != exp[k]:
            return k
    for pk, pv in exp["pool"].items():
        if got["pool"][pk] != pv:
            return ("pool", pk)
    return None


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("rate", ["0.01", "-0.01"])
@pytest.mark.parametrize("received_at", [25, 29])
@pytest.mark.parametrize("cut", [22, 23, 24, 26, 29])
def test_ag271_h1_h2_funding_flip_rejected_gtc_amend_restore_minor_units(
    request, side: str, rate: str, received_at: int, cut: int
):
    full = _build_case(side, rate, received_at, 40)
    prefix = _build_case(side, rate, received_at, cut)
    out = run_hedge(full)

    # Confirm amend 551 on order 481 was REJECTED at t=23 (report_kind==2) and 481 kept qty=2!
    reps = reports(out)
    rej = [r for r in reps if r["order_id"] == 481 and r["report_kind"] == 2]
    assert rej and rej[0]["economic_at"] == 23, reps
    assert _order_state(out, 481)[:3] == (2, 0, "Terminal")

    # Independent minor-unit (cent) oracle:
    # owner 0 has 10 long (100) & 6 short (110); owner 7 has 4 long (100) & 2 short (70).
    # funding rate=0.01: long pays -400, short receives +200; rate=-0.01 flips signs!
    sign_f = 1 if rate == "0.01" else -1
    bill = (-400 if side == "long" else 200) * sign_f
    # t=24 auction: orders 481 (2 lots) & 401 (1 lot) BOTH belong to owner 0!
    # Realized on owner 0: 3 lots total @ px=61 (long: -3900/lot) or px=59 (short: +5100/lot), minus 2 fill fees (200)
    pnl0 = (3 * (61 - 100) * 100) if side == "long" else (3 * (110 - 59) * 100)
    cash0 = 15800 + pnl0 - 200
    lots0 = [7, -6] if side == "long" else [10, -3]
    real0 = [pnl0, 0] if side == "long" else [0, pnl0]

    # Pre-302 pool NAV in cents = 1100 + bill vs MM = 60 * 19 = 1140!
    # Funding sign flip moves mandate 302 (owner 7, cap=2) across the exact maintenance boundary:
    #   long:  bill=-400 -> 700 < 1140 -> 2 lots; bill=+400 -> 1500 >= 1140 -> 0 lots
    #   short: bill=+200 -> 1300 >= 1140 -> 0 lots; bill=-200 -> 900 < 1140 -> 2 lots
    nav_pre302 = 1100 + bill
    m302_lots = 2 if nav_pre302 < 1140 else 0
    if m302_lots == 2:
        if side == "long":
            pnl7 = 2 * (61 - 100) * 100
            lots7 = [2, -2]
            real7 = [pnl7, 0]
        else:
            pnl7 = 2 * (70 - 59) * 100
            lots7 = [4, 0]
            real7 = [0, pnl7]
        cash7 = 9200 + bill + pnl7 - 100
    else:
        pnl7 = 0
        cash7 = 9200 + bill
        lots7 = [4, -2]
        real7 = [0, 0]

    nav = cash0 + cash7 + 100 * (
        -40 * lots0[0] - 50 * lots0[1] - 40 * lots7[0] - 10 * lots7[1]
    )
    gross = 6000 * (lots0[0] - lots0[1] + lots7[0] - lots7[1])
    mm = gross // 100
    im = gross // 20
    exp = {
        "balances": {0: (cash0, 0), 7: (cash7, 0)},
        "positions": [
            (0, "long", lots0[0], real0[0]),
            (0, "short", lots0[1], real0[1]),
            (7, "long", lots7[0], real7[0]),
            (7, "short", lots7[1], real7[1]),
        ],
        "fees": [100] * (4 + 2 + (1 if m302_lots else 0)),
        "pool": {
            "nav": nav,
            "gross_exposure": gross,
            "initial_margin": im,
            "maintenance_margin": mm,
            "maintenance_shortfall": max(0, mm - nav),
        },
        "funding": [bill],
    }
    got = _extract(out)
    assert _first_diff(got, exp) is None, (side, rate, received_at, cut, got, exp)

    # Cold restore across cut boundary (straddling funding posting & shifted receipt!)
    schema = "ag271.hedge.funding.v1"
    with NativeFinancialStreamSessionV2(prefix) as session:
        while session.advance_orders() is not None:
            session.submit_orders(())
        if cut in (22, 23):
            pre_bal = {
                int(r["account"]): (int(r["available"]), int(r["reserved"]))
                for r in _rows(session.result(), "account.terminal_balances")
            }
            # Before t=24 fills, owner 0 holds reserve for losing long closes (12000);
            # profitable short closes (basis 110 vs limit 59) require 0 cash reserve.
            exp_res0 = 12000 if side == "long" else 0
            assert pre_bal[0][1] == exp_res0, (side, cut, pre_bal)
            assert pre_bal[7] == (9200 + (bill if cut >= 23 else 0), 0), (cut, pre_bal)
        packet = session.checkpoint(caller_schema=schema, caller_state=str(cut).encode())
    cold, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
    )
    with cold:
        assert caller == str(cut).encode()
        cold.append(full, expected_generation=0)
        while cold.advance_orders() is not None:
            cold.submit_orders(())
        res_cold = cold.result(finalize=True)
    assert reports(res_cold) == reports(out)
    assert _first_diff(_extract(res_cold), exp) is None

    mut_pin = None
    if side == "long" and rate == "0.01" and received_at == 29 and cut == 24:
        mut = deepcopy(got)
        mut["pool"]["maintenance_shortfall"] += 1
        assert _first_diff(mut, exp) == ("pool", "maintenance_shortfall")
        mut_pin = ["pool", "maintenance_shortfall"]
    _record({
        "test_id": request.node.nodeid,
        "round": "AG271",
        "tag": "ENGINE",
        "side": side,
        "rate": rate,
        "received_at": received_at,
        "cut": cut,
        "bill": bill,
        "m302_lots": m302_lots,
        "pool": got["pool"],
        "mut_pinpoint": mut_pin,
    })


def test_ag271_h3_short_one_minor_late_funding_debit_incomplete_guard(request):
    # Give owner 7 exact cash so debit -400 fails by 1 minor unit AFTER opening fees (200)
    # and leaving t=23 balance = 399 (0 reserved because we cancel? No, use post-t24 or low wallet7!)
    # With wallet7=599: opening fees=200 -> 399 available at t=23 -> funding debit -400 fails by 1 minor!
    req = _build_case("long", "0.01", 29, 40, wallet7=599)
    with NativeFinancialStreamSessionV2(req) as session:
        with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
            while session.advance_orders() is not None:
                session.submit_orders(())
        partial = caught.value.quantbt_financial_partial
        assert partial.status == "INCOMPLETE"
        with pytest.raises(OutcomeUnavailable, match="no complete admitted chunk"):
            session.result()
    _record({"test_id": request.node.nodeid, "round": "AG271", "tag": "GUARD", "guard": "InsufficientSpendable_1_minor_INCOMPLETE"})
