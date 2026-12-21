"""AG360 independent audit: Partial maker -> amend to taker racing another
order's IOC (`ord 11`, `t=6`, `lots=2` @ `104`) across ask depth `(104, 3)`,
then `CANCEL` (`cmd 13`, `t=12`). Moves `amend_latency_ns in (0, 2, 4)` so
amend's effective time (`4 + am_lat`) crosses `t=6`.

Note on scope:
  - Under modeled `OrderExecutionProfile`, `amend_latency_ns` moves BOTH
    `effective_at` (`4 + am_lat`) AND `received_at` (`4 + am_lat + feedback`)
    together — this route does NOT freeze ACK receipt independently of `effective_at`.
  - Cash route supports distinct `maker_fees=1, taker_fees=3` (H1a).
  - Multi-owner `gross` route rejects distinct maker/taker fees with explicit
    guard `"pending order risk completion has ambiguous fee role"` (H3), and
    reconciles owner allocations under uniform fee `2` (H1b).

Hypotheses:
  - H1a [new, ENGINE] (12 cases): cash route with distinct `maker_fees=1, taker_fees=3`,
    am_lat in (0, 4), feedback in (0, 3), cut in (5, 7, 12).
  - H1b [new, ENGINE] (8 cases): multi-owner `gross` route with uniform fee `2`,
    am_lat in (0, 4), ioc_lots in (1, 2), reverse in (False, True).
  - H2 [regression, ENGINE] (4 cases): `test_partial_maker_to_taker_reprice_then_cancel`
    subset (gap in (-1, 1), unit_fee=1, delay in (0, 3)).
  - H3 [new, GUARD] (2 cases): multi-owner `gross` route with distinct maker/taker
    fees emits explicit `"pending order risk completion has ambiguous fee role"`
    on competing IOC (`am_lat in (0, 4)`).

Seed: 20261360.
Route: cash depth route (distinct maker/taker fees) + multi-owner gross route.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionCommand as OEC,
    OrderExecutionScheduledCommand as OESC,
)
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as lrq, run
from tests.q12116.test_modeled_immediate_match_frontier import _command as mcmd
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import charged, check_cash, fee as dfee
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_shared_owned_orders import fills as sallocs, plan as splan, wallets as swallets

SEED = 20261360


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


@pytest.mark.parametrize("am_lat", [0, 2, 4])
@pytest.mark.parametrize("feedback", [0, 3])
@pytest.mark.parametrize("cut", [5, 7, 12])
def test_ag360_h1a_cash_route_distinct_maker_taker_amend_race(
    request, am_lat: int, feedback: int, cut: int
):
    all_cmds = [
        place(10, 1, lots=5, price=100),
        place(12, 4, action="amend", order_id=10, revision_id=2, demand_unit="lots", demand_count=6, price_ticks=104),
        place(11, 6, tif="ioc", price=104, lots=2),
        place(13, 12, action="cancel", order_id=10),
    ]
    evs = [
        book_event(1, 1, levels=((1, 100, 1), (-1, 104, 3))),
        book_event(2, 3, kind="trade", trade_id=90, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
    ]
    raw = lrq(evs, [c for c in all_cmds if c.available_at <= cut], balances=1000, feedback_latency=feedback)
    ob = raw.order_bundle
    inst0 = replace(ob.instruments[0], maker_fees=(dfee(0, 1),), taker_fees=(dfee(0, 3),))
    prof = replace(ob.profile, submit_latency_ns=0, amend_latency_ns=am_lat, cancel_latency_ns=0, feedback_latency_ns=feedback)
    req = replace(raw, as_of=cut, order_bundle=replace(ob, profile=prof, instruments=(inst0,)))
    assert req.order_bundle.profile.amend_latency_ns == am_lat
    assert req.order_bundle.profile.feedback_latency_ns == feedback
    assert req.order_bundle.instruments[0].maker_fees[0].minimum_count == 1
    assert req.order_bundle.instruments[0].taker_fees[0].minimum_count == 3

    out = run(req)
    eff = 4 + am_lat
    exp_fills = [[10, 100, 2]]
    exp_fees = [1]
    if cut == 5:
        if am_lat == 0:
            exp_fills.append([10, 104, 3])
            exp_fees.append(3)
            exp_reserved = 104 + 3
        else:
            exp_reserved = 3 * (100 + 3)
    elif cut == 7:
        if am_lat <= 2:
            exp_fills.append([10, 104, 3])
            exp_fees.append(3)
            exp_reserved = 104 + 3
        else:
            exp_fills.append([11, 104, 2])
            exp_fees.append(3)
            exp_reserved = 3 * (100 + 3)
    else:
        if am_lat <= 2:
            exp_fills.append([10, 104, 3])
            exp_fees.append(3)
        else:
            exp_fills.extend([[11, 104, 2], [10, 104, 1]])
            exp_fees.extend([3, 3])
        exp_reserved = 0

    bal = balances(out)
    got_fills = [[int(oid), int(px), int(q)] for oid, px, q in fills(out)]
    got_fees = [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    got_fill_clocks = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["received_at"])]
        for r in reports(out)
        if r["report_kind"] == 3
    ]
    exp_fill_clocks = []
    for oid, px, _ in exp_fills:
        if oid == 10 and px == 100:
            econ = 3
        elif oid == 10:
            econ = 4 + am_lat
        else:
            econ = 6
        exp_fill_clocks.append([oid, econ, econ + feedback])
    got = {
        "fills": got_fills,
        "per_fill_fees": got_fees,
        "fill_report_clocks": got_fill_clocks,
        "cash_avail": int(bal[0, 0][0]),
        "cash_reserved": int(bal[0, 0][1]),
        "base_avail": int(bal[0, 1][0]),
    }
    exp_spent = sum(px * q for _, px, q in exp_fills) + sum(exp_fees)
    exp = {
        "fills": exp_fills,
        "per_fill_fees": exp_fees,
        "fill_report_clocks": exp_fill_clocks,
        "cash_avail": 1000 - exp_spent - exp_reserved,
        "cash_reserved": exp_reserved,
        "base_avail": sum(q for _, _, q in exp_fills),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][0][0] = 11
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG360",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": "cash_distinct_fees", "am_lat": am_lat, "feedback": feedback, "cut": cut, "eff": eff},
            "got": got,
            "exp": exp,
        }
    )


def _gross_race_req(am_lat: int, ioc_lots: int, *, distinct_fees: bool):
    bk = lrq(
        [
            book_event(1, 1, levels=((1, 100, 1), (-1, 104, 3))),
            book_event(2, 3, kind="trade", trade_id=90, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
        ],
        [],
    ).order_bundle.liquidity_bundle
    a = mcmd(10, 1, 0, 1, 5, 100, tif="gtc")
    am = OESC(
        command=OEC(action="amend", order_id=10, command_id=12, revision_id=2, demand_unit="lots", demand_count=6, price_ticks=104),
        event_id=12, source_id=12, source_sequence=0, economic_at=4, available_at=4, received_at=4,
    )
    b = mcmd(11, 6, 0, 1, ioc_lots, 104, tif="ioc")
    cxl = OESC(
        command=OEC(action="cancel", order_id=10, command_id=13),
        event_id=13, source_id=13, source_sequence=0, economic_at=12, available_at=12, received_at=12,
    )
    f = gross((a, am, b, cxl), fees=(dfee(1, 2),), horizon=20).financial
    ob = f.order_bundle
    inst0 = (
        replace(ob.instruments[0], maker_fees=(dfee(1, 1),), taker_fees=(dfee(1, 3),))
        if distinct_fees
        else ob.instruments[0]
    )
    prof = replace(ob.profile, submit_latency_ns=0, amend_latency_ns=am_lat, cancel_latency_ns=0, feedback_latency_ns=3)
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=replace(ob, profile=prof, instruments=(inst0,), liquidity_bundle=bk))
    )


@pytest.mark.parametrize("am_lat", [0, 4])
@pytest.mark.parametrize("ioc_lots", [1, 2])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag360_h1b_gross_multi_owner_uniform_fee_amend_race(
    request, am_lat: int, ioc_lots: int, reverse: bool
):
    req = _gross_race_req(am_lat, ioc_lots, distinct_fees=False)
    owners = ((10, "A"), (12, "A"), (13, "A"), (11, "B"))
    val = splan(req, owners[::-1] if reverse else owners)
    out = reconcile(val) if reverse else val.simulate()

    exp_fills = [[10, 100, 2]]
    exp_allocs = [["A", 2, 2]]
    if am_lat == 0:
        exp_fills.append([10, 104, 3])
        exp_allocs.append(["A", 3, 2])
    else:
        exp_fills.extend([[11, 104, ioc_lots], [10, 104, 3 - ioc_lots]])
        exp_allocs.extend([["B", ioc_lots, 2], ["A", 3 - ioc_lots, 2]])
    exp_cash = 20000 - 2 * len(exp_fills)
    got = {
        "fills": [[int(oid), int(px), int(q)] for oid, px, q in fills(out.physical)],
        "allocs": [[str(r.owner), int(r.signed_lots), int(r.report.fees[0][1])] for r in sallocs(out)],
        "wallet": [int(swallets(out)[(0, 1)][0]), int(swallets(out)[(0, 1)][1])],
    }
    exp = {
        "fills": exp_fills,
        "allocs": exp_allocs,
        "wallet": [exp_cash, 0],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["allocs"][0][0] = "B"
    assert _first_diff(bad, exp) == "allocs"

    _record(
        {
            "round": "AG360",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": "gross_uniform_fee", "am_lat": am_lat, "ioc_lots": ioc_lots, "reverse": reverse},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("gap", [-1, 1])
@pytest.mark.parametrize("delay", [0, 3])
def test_ag360_h2_reg_partial_maker_to_taker_reprice(request, gap: int, delay: int):
    unit_fee = 1
    initial = 200 + unit_fee + 4 * (104 + unit_fee) + gap
    cmds = [
        place(10, 2, lots=5, price=100),
        place(11, 4, action="amend", order_id=10, revision_id=2, demand_unit="lots", demand_count=6, price_ticks=104),
        place(12, 5, action="cancel", order_id=10),
    ]
    evs = [
        book_event(1, 1, levels=((1, 100, 1), (-1, 103, 1), (-1, 104, 2), (-1, 106, 1))),
        book_event(2, 3, kind="trade", trade_id=90, aggressor_side=-1, price_ticks=100, lots=3, previous=1),
    ]
    out = run(charged(lrq(evs, cmds, balances=initial, feedback_latency=delay), unit_fee))
    expected = [(10, 100, 2)] + ([(10, 103, 1), (10, 104, 2)] if gap >= 0 else [])
    check_cash(out, expected, initial, 0, unit_fee)
    _record(
        {
            "round": "AG360",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"gap": gap, "delay": delay},
        }
    )


@pytest.mark.parametrize("am_lat", [0, 4])
def test_ag360_h3_gross_distinct_fees_rejects_ambiguous_role(request, am_lat: int):
    req = _gross_race_req(am_lat, 2, distinct_fees=True)
    out = splan(req, ((10, "A"), (12, "A"), (13, "A"), (11, "B"))).simulate()
    b_reps = [r for r in reports(out.physical) if r["order_id"] == 11 and r["report_kind"] == 2]
    assert len(b_reps) == 1
    assert b_reps[0]["reason"] == "pending order risk completion has ambiguous fee role"
    _record(
        {
            "round": "AG360",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"am_lat": am_lat},
            "expected": "pending order risk completion has ambiguous fee role",
        }
    )
