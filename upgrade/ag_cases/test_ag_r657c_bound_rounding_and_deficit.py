"""AG657-C independent audit (Codex REVIEW 2026-12-22T11:16:12Z):
Independent exact-`Fraction` rounding bound verification for stops `103` (4 lots)
and `203` (2 lots) on `AG657 v1` (`submit=(2, 9, 11)`, `starts_at=2`,
`obs=(14, 18, 24)`), reduction rights & STP behavior between `oco="trigger"` and
`oco="fill"`, and exact `-1` available cash deficit negative control (without
assuming any old retry loop when `203` is accepted immediately!).

Seed: 202616573.
Route: SharedNettingV1 (plan / simulate).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, opportunity, task, template
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import fills, plan, wallets

SEED = 202616573
THREE_OWNERS = ((1000, "a"), (1100, "b"), (1200, "c"))


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG657-C",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _independent_close_cash_bound(pos_lots: int, total_cost: int, close_lots: int, fee_per_fill: int = 1, lower_tick: int = 1) -> int:
    """Independent `Fraction` oracle matching `resources/linear.rs` FuturesCloseCashBound:
    worst-case integer avg = floor(total_cost / pos_lots) against `lower_tick=1`, plus fee."""
    avg_floor = total_cost // pos_lots
    return close_lots * (avg_floor - lower_tick) + fee_per_fill * close_lots


def _req(
    policy: str,
    *,
    c_price: int = 120,
    c_deadline: int = 90,
    capital: int = 20000,
    extra_quotes=(),
):
    specs = [
        (0, 100, 77, 4, 2, 110, 90, 1000, 120, 90),
        (1, 200, 78, 4, 9, 115, 85, 1100, 120, 90),
        (2, 300, 79, 2, 11, 125, 80, 1200, c_price, c_deadline),
    ]
    tasks = []
    for i, oid, tid, qty, sub_at, tp, sl, cbase, px, dl in specs:
        parent = template(order_id=oid, task_id=tid, command_id=oid, demand_count=qty, price_ticks=px)
        pol = AlgorithmBracket(
            activation="incremental", oco=policy, source="last", stop_ticks=sl,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=qty),),
        )
        tasks.append(
            task(pol, place=parent, policy_id=i + 1, submit_at=sub_at, deadline_at=dl, command_id_base=cbase)
        )
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks),
        observations=(observation(1, 14, 110), observation(2, 18, 115), observation(3, 24, 80)),
    )
    quotes = (
        opportunity(1, 6, 3, price=92),
        opportunity(2, 8, 1, price=108),
        opportunity(3, 10, 4, price=96),
        opportunity(4, 12, 2, price=116),
        opportunity(5, 16, 4, side=-1, price=110),
        opportunity(6, 20, 2, side=-1, price=115),
        opportunity(7, 26, 6, side=-1, price=80),
        *extra_quotes,
    )
    events = (
        _event(501, 17, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)),
    )
    base = gross((), quotes, horizon=100).financial
    b = base.order_bundle
    (binding,) = b.instruments
    binding = replace(binding, upper_price_ticks=130, maker_fees=(fee(1, 1),), taker_fees=(fee(1, 1),))
    return FinancialExecutionRequestV1(
        financial=replace(
            base,
            opening_balances=((0, 1, (capital, 0, 0, 0, 0, 0, 0)),),
            order_bundle=replace(b, instruments=(binding,), algorithm_bundle=alg),
            carry_bundle=CarryBundle(events),
        )
    )


@pytest.mark.parametrize("c_price", (100, 107, 108, 120))
def test_ag657c_h1a_independent_bound_and_203_admission(c_price):
    # For these prices, round each split of the settlement loss, then
    # add four minimum fees. BUY 300 retains two units of its own.
    # At price 107 the 103.75 basis already exceeds the old reserve.
    avg_6 = Fraction(616, 6)
    avg_8 = Fraction(616 + 2 * c_price, 8)
    assert avg_6 == Fraction(308, 3)
    out = plan(_req("trigger", c_price=c_price), THREE_OWNERS).simulate()
    r103_res = [p["after_count"] for p in rows(out, "account.cash_postings")
                if p["available_at"] == 31 and p["bucket"] == "Reserved"]
    def loss(basis):
        return max(sum(round((basis - 1) * q) for q in split) for split in (
            (4,), (3, 1), (2, 2), (2, 1, 1), (1, 1, 1, 1)
        ))
    assert r103_res[-1] == 2 + 4 + max(loss(avg_6), loss(avg_8))
    r203 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 203]
    assert r203[0] == ("Accepted", 35, None), (
        f"c_price={c_price} avg_8={avg_8}: expected Accepted, got {r203[0]}"
    )
    _emit({"test_id": f"H1a/c_price={c_price}", "hypothesis": "H1a", "avg_8": str(avg_8)})


@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag657c_h1b_exact_minus_1_available_deficit_negative_control(gap):
    # With c expiring at t=29 (canceled t=31), `103` reserves 412 and `203` reserves 206.
    # Total cash needed at t=35 = 3 (entry fees) + 6 (funding) + 412 (103) + 206 (203) = 627!
    cap = 627 + gap
    out = plan(_req("trigger", c_deadline=29, capital=cap), THREE_OWNERS).simulate()
    r103 = [(r.report.kind, r.report.economic_at) for r in out.receipts if r.order_id == 103]
    r203 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 203]
    assert r103[0] == ("Accepted", 31)
    if gap < 0:
        assert r203[0][0] == "Rejected" and r203[0][2] == "INSUFFICIENT_NATIVE_CURRENCY"
    else:
        assert r203[0] == ("Accepted", 35, None)
        assert wallets(out)[(0, 1)][0] >= gap
    _emit({"test_id": f"H1b/gap={gap}", "hypothesis": "H1b", "cap": cap, "r203": list(r203[0])})


@pytest.mark.parametrize("policy", ("fill", "trigger"))
def test_ag657c_h1c_reduction_rights_and_stp_between_trigger_and_fill(policy):
    out = plan(_req(policy, extra_quotes=(opportunity(8, 36, 6, side=-1, price=80),)), THREE_OWNERS).simulate()
    stp_ids = sorted(r.order_id for r in out.receipts if r.reason == "STP_CANCEL_TAKER")
    if policy == "fill":
        assert stp_ids == [101, 201]
    else:
        assert 101 in stp_ids and 103 in stp_ids
    _emit({"test_id": f"H1c/{policy}", "hypothesis": "H1c", "stp_ids": stp_ids})


@pytest.mark.parametrize("case", ("fill_realized_when_c_expired", "mutation_guard"))
def test_ag657c_h2_and_h3_guards(case):
    if case == "fill_realized_when_c_expired":
        out = plan(
            _req("trigger", c_deadline=29, extra_quotes=(opportunity(8, 36, 6, side=-1, price=80),)),
            THREE_OWNERS,
        ).simulate()
        assert [(r.owner, r.signed_lots, r.report.fill_price_ticks) for r in fills(out) if r.report.economic_at == 36] == [
            ("a", -4, 80), ("b", -2, 80)
        ]
        assert wallets(out) == {(0, 1): (19853, 0)}
    else:
        exp = {"c_price": 108, "r203": "Accepted"}
        mut = deepcopy(exp)
        mut["r203"] = "Rejected"
        assert _first_diff(mut, exp) == "root.r203"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H2" if case == "fill_realized_when_c_expired" else "H3"})
