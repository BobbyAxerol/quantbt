"""AG357 independent audit: Literal FOK depth shift & IOC remainder — places a
5-lot FOK (`order_id=10, limit=101, t=2`) followed by an IOC (`order_id=11,
limit=102, qty in (2, 7), t=3`) across three ask ladders that ALL sum to 7
total lots while shifting 1 lot across limit `101`:
  - `short_1`: `((100, 2), (101, 2), (102, 3))` -> FOK fails, returns depth/reserve/fee; IOC takes from `100`!
  - `exact`:   `((100, 2), (101, 3), (102, 2))` -> FOK takes `2@100 + 3@101`; IOC takes `2@102`!
  - `surplus_1`: `((100, 2), (101, 4), (102, 1))` -> FOK takes `2@100 + 3@101`; IOC takes `1@101 + 1@102`!
Independently extracts actual `fills` (with `order_id`s), per-fill fees,
FOK cancel reason, balances, reserved bucket, and remaining displayed levels.

Hypotheses:
  - H1a [new, ENGINE] (6 cases): FOK-only at `cut=2` (no duplicate `ioc_qty` cases!),
    case in ("short_1", "exact", "surplus_1"), unit_fee in (0, 2). Verifies exact
    per-level `remaining_levels` and `lots_consumed` read directly from
    `out.native.order_execution.liquidity`.
  - H1b [new, ENGINE] (12 cases): FOK + IOC at `cut=20`, case in ("short_1", "exact",
    "surplus_1"), ioc_qty in (2, 7), unit_fee in (0, 2). Verifies exact `fills`
    (with `order_id`s), per-fill fees, `remaining_levels`, and `lots_consumed`.
  - H2 [regression, ENGINE] (3 cases): `test_actual_literal_fok_chase` (all 3 CASES).
  - H3 [new, GUARD] (2 cases): FOK short on cash (`5*(101+fee)-1`) fails with
    `INSUFFICIENT_NATIVE_CURRENCY` while subsequent affordable IOC `qty=2` fills `2@100` (`unit_fee in (0, 2)`).

Seed: 20261357.
Route: event_driven (native_currency_v1, rust).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, request as dreq
from tests.q12116.test_literal_fok_chase import CASES, _assert_cash_and_postings, _assert_chase_task, _assert_orders_and_liquidity, _records, execute, plans
from tests.q12116.test_order_depth_cash_path import charged

SEED = 20261357

LADDERS = {
    "short_1": ((-1, 100, 2), (-1, 101, 2), (-1, 102, 3)),
    "exact": ((-1, 100, 2), (-1, 101, 3), (-1, 102, 2)),
    "surplus_1": ((-1, 100, 2), (-1, 101, 4), (-1, 102, 1)),
}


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


def _cmd(oid: int, at: int, tif: str, limit: int, qty: int) -> OrderExecutionScheduledCommand:
    return OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=oid, order_id=oid, task_id=oid, revision_id=1,
            action="place", account=0, symbol=0, side=1, style="limit",
            price_ticks=limit, tif=tif, demand_unit="lots", demand_count=qty,
            reduce_only=False, post_only=False,
        ),
        event_id=1000 + oid, source_id=1000 + oid, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
    )


def _sim(levels, cmds, *, cash: int, unit_fee: int, as_of: int):
    req = replace(
        dreq([book_event(1, 1, levels=levels)], cmds, balances=cash, retention="audit"),
        as_of=as_of,
    )
    if unit_fee:
        req = charged(req, unit_fee)
    return req, QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust",
        accounting_backend="native_currency_v1",
    ).simulate(financial_request=req)


def _extract_liquidity(out):
    liq = out.native.order_execution.liquidity
    lvs = _records(liq, "level_keys", "level_sides", "level_values", "level_valid")
    ctrs = dict(zip(liq.counter_names, liq.counters, strict=True))
    rem = [
        [int(r["price_ticks"]), int(r["available_lots"]), int(r["consumed_lots"])]
        for r in sorted(lvs, key=lambda x: x["price_ticks"])
    ]
    return rem, int(ctrs["lots_consumed"])


@pytest.mark.parametrize("case", ["short_1", "exact", "surplus_1"])
@pytest.mark.parametrize("unit_fee", [0, 2])
def test_ag357_h1a_fok_only_cut2_depth_and_reserve_restoration(
    request, case: str, unit_fee: int
):
    levels = LADDERS[case]
    assert sum(q for _, _, q in levels) == 7
    req, out = _sim(levels, [_cmd(10, 2, "fok", 101, 5)], cash=20000, unit_fee=unit_fee, as_of=2)
    fok_cmd = req.order_bundle.scheduled_commands[0].command
    assert fok_cmd.tif == "fok" and fok_cmd.price_ticks == 101 and fok_cmd.demand_count == 5
    assert len(req.order_bundle.scheduled_commands) == 1

    rem_book = [[p, q] for _, p, q in levels]
    exp_fills = []
    if case != "short_1":
        need = 5
        for lv in rem_book:
            if lv[0] <= 101 and need > 0:
                take = min(lv[1], need)
                exp_fills.append([10, lv[0], take])
                lv[1] -= take
                need -= take
    exp_levels = [[p, rem_q, orig_q - rem_q] for (_, p, orig_q), (_, rem_q) in zip(levels, rem_book, strict=True)]
    exp_consumed = sum(x[2] for x in exp_levels)
    exp_fees = [unit_fee] * len(exp_fills) if unit_fee else []
    exp_spent = sum(px * q for _, px, q in exp_fills) + sum(exp_fees)
    exp_fok_reasons = ["FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"] if case == "short_1" else []

    bal = balances(out)
    got_levels, got_consumed = _extract_liquidity(out)
    got = {
        "fills": [[int(oid), int(px), int(q)] for oid, px, q in fills(out)],
        "per_fill_fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "fok_cancel_reasons": [r["reason"] for r in reports(out) if r["order_id"] == 10 and r["report_kind"] == 7 and r["reason"]],
        "remaining_levels": got_levels,
        "lots_consumed": got_consumed,
        "cash_avail": int(bal[0, 0][0]),
        "cash_reserved": int(bal[0, 0][1]),
        "base_avail": int(bal.get((0, 1), (0,) * 7)[0]),
        "nav": int(out.nav),
        "all_working_zero": all(o["working"] == 0 for o in orders(out)),
    }
    exp = {
        "fills": exp_fills,
        "per_fill_fees": exp_fees,
        "fok_cancel_reasons": exp_fok_reasons,
        "remaining_levels": exp_levels,
        "lots_consumed": exp_consumed,
        "cash_avail": 20000 - exp_spent,
        "cash_reserved": 0,
        "base_avail": sum(q for _, _, q in exp_fills),
        "nav": 20000 - sum(exp_fees) + sum((100 - px) * q for _, px, q in exp_fills),
        "all_working_zero": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["remaining_levels"][0][1] += 1
    assert _first_diff(bad, exp) == "remaining_levels"

    _record(
        {
            "round": "AG357",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"case": case, "unit_fee": unit_fee, "cut": 2},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("case", ["short_1", "exact", "surplus_1"])
@pytest.mark.parametrize("ioc_qty", [2, 7])
@pytest.mark.parametrize("unit_fee", [0, 2])
def test_ag357_h1b_fok_plus_ioc_cut20_remainder_and_levels(
    request, case: str, ioc_qty: int, unit_fee: int
):
    levels = LADDERS[case]
    assert sum(q for _, _, q in levels) == 7
    cmds = [_cmd(10, 2, "fok", 101, 5), _cmd(11, 3, "ioc", 102, ioc_qty)]
    req, out = _sim(levels, cmds, cash=20000, unit_fee=unit_fee, as_of=20)
    fok_cmd, ioc_cmd = req.order_bundle.scheduled_commands[0].command, req.order_bundle.scheduled_commands[1].command
    assert fok_cmd.tif == "fok" and fok_cmd.price_ticks == 101 and fok_cmd.demand_count == 5
    assert ioc_cmd.tif == "ioc" and ioc_cmd.price_ticks == 102 and ioc_cmd.demand_count == ioc_qty

    rem_book = [[p, q] for _, p, q in levels]
    exp_fills = []
    if case != "short_1":
        need = 5
        for lv in rem_book:
            if lv[0] <= 101 and need > 0:
                take = min(lv[1], need)
                exp_fills.append([10, lv[0], take])
                lv[1] -= take
                need -= take
    need = ioc_qty
    for lv in rem_book:
        if lv[0] <= 102 and lv[1] > 0 and need > 0:
            take = min(lv[1], need)
            exp_fills.append([11, lv[0], take])
            lv[1] -= take
            need -= take

    exp_levels = [[p, rem_q, orig_q - rem_q] for (_, p, orig_q), (_, rem_q) in zip(levels, rem_book, strict=True)]
    exp_consumed = sum(x[2] for x in exp_levels)
    exp_fees = [unit_fee] * len(exp_fills) if unit_fee else []
    exp_spent = sum(px * q for _, px, q in exp_fills) + sum(exp_fees)
    exp_fok_reasons = ["FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"] if case == "short_1" else []

    bal = balances(out)
    got_levels, got_consumed = _extract_liquidity(out)
    got = {
        "fills": [[int(oid), int(px), int(q)] for oid, px, q in fills(out)],
        "per_fill_fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "fok_cancel_reasons": [r["reason"] for r in reports(out) if r["order_id"] == 10 and r["report_kind"] == 7 and r["reason"]],
        "remaining_levels": got_levels,
        "lots_consumed": got_consumed,
        "cash_avail": int(bal[0, 0][0]),
        "cash_reserved": int(bal[0, 0][1]),
        "base_avail": int(bal.get((0, 1), (0,) * 7)[0]),
        "nav": int(out.nav),
        "all_working_zero": all(o["working"] == 0 for o in orders(out)),
    }
    exp = {
        "fills": exp_fills,
        "per_fill_fees": exp_fees,
        "fok_cancel_reasons": exp_fok_reasons,
        "remaining_levels": exp_levels,
        "lots_consumed": exp_consumed,
        "cash_avail": 20000 - exp_spent,
        "cash_reserved": 0,
        "base_avail": sum(q for _, _, q in exp_fills),
        "nav": 20000 - sum(exp_fees) + sum((100 - px) * q for _, px, q in exp_fills),
        "all_working_zero": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][0][0] = 99
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG357",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"case": case, "ioc_qty": ioc_qty, "unit_fee": unit_fee, "cut": 20},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("name", CASES)
def test_ag357_h2_reg_literal_fok_chase(request, name: str):
    row = next(r for r in plans() if r["name"] == name)
    result = execute(row)
    _assert_cash_and_postings(result, row["expected"])
    _assert_orders_and_liquidity(result, row)
    if name != "FOK_LIMIT":
        _assert_chase_task(result, row["expected"])
    _record(
        {
            "round": "AG357",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"name": name},
        }
    )


@pytest.mark.parametrize("unit_fee", [0, 2])
def test_ag357_h3_fok_insufficient_cash_leaves_depth_for_ioc(request, unit_fee: int):
    cash = 5 * (101 + unit_fee) - 1
    cmds = [_cmd(10, 2, "fok", 101, 5), _cmd(11, 3, "ioc", 102, 2)]
    _, out = _sim(LADDERS["exact"], cmds, cash=cash, unit_fee=unit_fee, as_of=20)
    assert fills(out) == [(11, 100, 2)]
    fok_reasons = [r["reason"] for r in reports(out) if r["order_id"] == 10 and r["reason"]]
    assert fok_reasons == ["INSUFFICIENT_NATIVE_CURRENCY"]
    assert balances(out)[0, 0][:2] == (cash - 200 - unit_fee, 0)
    _record(
        {
            "round": "AG357",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"unit_fee": unit_fee},
            "expected": "INSUFFICIENT_NATIVE_CURRENCY",
        }
    )
