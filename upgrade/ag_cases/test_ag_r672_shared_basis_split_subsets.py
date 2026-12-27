"""AG672 independent audit (`GOAL_AG672_679_VI.md` + `CANDIDATE_AG657B_078B_VI.md`):
Splits the basis-raising resting buy into TWO orders on opposite sides of the
old physical average entry (`616 / 6 = 102.6667`):
  - `c_lo`: `BUY 2 @ 90` (BELOW old avg -> lowers long avg to `(616+180)/8 = 99.5`)
  - `c_hi`: `BUY 2 @ 126` (ABOVE old avg -> raises long avg to `(616+252)/8 = 108.5`)
  - `{c_lo, c_hi}`: `(616+180+252)/10 = 104.8` (< `hi_only = 108.5`!)

Compares ALL 4 subsets (`none`, `lo_only`, `hi_only`, `both`) x owner orderings
(`reverse in (False, True)`), checking exact `resources/linear.rs` `half_even`
partition DP reserves for BOTH stops `103` (4 lots) and `203` (2 lots) even when
unfilled, plus `-1/0` margin boundary on `hi_only` and `both`, future-only
invariance, upstream regression, and mutation guard.

Seed: 20261672.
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
from tests.q12116.test_shared_basis_competition import with_book
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import BRACKETS, plan, twins, wallets

SEED = 20261672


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


def _half_even_int(x: Fraction) -> int:
    q, r = divmod(x.numerator, x.denominator)
    twice = 2 * r
    if twice > x.denominator:
        return q + 1
    if twice < x.denominator:
        return q
    return q + (q & 1)


def _worst_subset_reserve(pos_lots: int, total_cost: int, close_lots: int,
                          resting: tuple[tuple[int, int], ...],
                          *, lower_tick: int = 1, fee_per_lot: int = 1) -> tuple[int, Fraction]:
    """Independent exact `Fraction` oracle over ALL 2^N subsets of same-side working buys."""
    best_need = 0
    best_avg = Fraction(total_cost, pos_lots)
    for mask in range(1 << len(resting)):
        lots = pos_lots
        cost = total_cost
        for bit, (q, px) in enumerate(resting):
            if mask & (1 << bit):
                lots += q
                cost += q * px
        avg = Fraction(cost, lots)
        if avg > best_avg:
            best_avg = avg
        agg_loss = max(0, _half_even_int(close_lots * (avg - lower_tick)))
        min_part_cash = [0] * (close_lots + 1)
        for k in range(1, close_lots + 1):
            best_k = _half_even_int(k * (lower_tick - avg))
            for j in range(1, k):
                cand = _half_even_int(j * (lower_tick - avg)) + min_part_cash[k - j]
                if cand < best_k:
                    best_k = cand
            min_part_cash[k] = best_k
        need = max(agg_loss, max(0, -min_part_cash[close_lots])) + fee_per_lot * close_lots
        if need > best_need:
            best_need = need
    return best_need, best_avg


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
            "round": "AG672",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _subset_req(subset: str, *, capital: int = 20000, extra_quote=None):
    # Base owners a (4 lots) & b (2 lots) -> pos=+6, cost=616, avg=102.6667.
    # Optional resting buys on opposite sides of 102.6667:
    #   c_lo (oid=300): BUY 2 @ 90
    #   c_hi (oid=400): BUY 2 @ 126
    specs = [
        (0, 100, 77, 4, 2, 110, 90, 1000, 120),
        (1, 200, 78, 4, 9, 115, 85, 1100, 120),
    ]
    owners = [(1000, "a"), (1100, "b")]
    resting: list[tuple[int, int]] = []
    if subset in ("lo_only", "both"):
        specs.append((2, 300, 79, 2, 11, 125, 80, 1200, 90))
        owners.append((1200, "c"))
        resting.append((2, 90))
    if subset in ("hi_only", "both"):
        specs.append((len(specs), 400, 80, 2, 11, 128, 80, 1300, 126))
        owners.append((1300, "d"))
        resting.append((2, 126))
    tasks = []
    for i, oid, tid, qty, sub_at, tp, sl, cbase, px in specs:
        parent = template(order_id=oid, task_id=tid, command_id=oid, demand_count=qty, price_ticks=px)
        pol = AlgorithmBracket(
            activation="incremental", oco="trigger", source="last", stop_ticks=sl,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=qty),),
        )
        tasks.append(task(pol, place=parent, policy_id=i + 1, submit_at=sub_at, command_id_base=cbase))
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks),
        observations=(observation(1, 14, 110), observation(2, 18, 115), observation(3, 24, 80)),
    )
    quotes = [
        opportunity(1, 6, 3, price=92),
        opportunity(2, 8, 1, price=108),
        opportunity(3, 10, 4, price=96),
        opportunity(4, 12, 2, price=116),
        opportunity(5, 16, 4, side=-1, price=110),
        opportunity(6, 20, 2, side=-1, price=115),
        opportunity(7, 26, 6, side=-1, price=80),
    ]
    if extra_quote is not None:
        quotes.append(extra_quote)
    events = (
        _event(501, 17, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)),
    )
    base = gross((), tuple(quotes), horizon=100).financial
    b = base.order_bundle
    (binding,) = b.instruments
    binding = replace(binding, upper_price_ticks=130, maker_fees=(fee(1, 1),), taker_fees=(fee(1, 1),))
    req = FinancialExecutionRequestV1(
        financial=replace(
            base,
            opening_balances=((0, 1, (capital, 0, 0, 0, 0, 0, 0)),),
            order_bundle=replace(b, instruments=(binding,), algorithm_bundle=alg),
            carry_bundle=CarryBundle(events),
        )
    )
    return req, tuple(owners), tuple(resting)


@pytest.mark.parametrize("subset", ("none", "lo_only", "hi_only", "both"))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag672_h1a_all_four_subsets_stop_reserves(subset, reverse):
    req, owners, resting = _subset_req(subset)
    exp_103, best_avg = _worst_subset_reserve(6, 616, 4, resting)
    exp_203, _ = _worst_subset_reserve(6, 616, 2, resting)
    rest_fee = 2 * len(resting)
    out = plan(req, owners[::-1] if reverse else owners).simulate()

    r103 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 103]
    r203 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 203]
    assert r103[0] == ("Accepted", 31, None)
    assert r203[0] == ("Accepted", 35, None), (
        f"subset={subset} reverse={reverse} best_avg={best_avg}: 203 rejected {r203[0]}"
    )
    res_31 = [p["after_count"] for p in rows(out, "account.cash_postings")
              if p["available_at"] == 31 and p["bucket"] == "Reserved"][-1]
    res_35 = [p["after_count"] for p in rows(out, "account.cash_postings")
              if p["available_at"] == 35 and p["bucket"] == "Reserved"][-1]
    assert res_31 == rest_fee + exp_103, f"subset={subset} res_31={res_31} exp={rest_fee + exp_103}"
    assert res_35 == rest_fee + exp_103 + exp_203, f"subset={subset} res_35={res_35} exp={rest_fee + exp_103 + exp_203}"
    _emit({
        "test_id": f"H1a/{subset}/rev={reverse}",
        "hypothesis": "H1a",
        "best_avg": str(best_avg),
        "res_31": res_31,
        "res_35": res_35,
    })


@pytest.mark.parametrize("subset", ("hi_only", "both"))
@pytest.mark.parametrize("gap", (-1, 0))
def test_ag672_h1b_exact_minus_1_boundary_on_worst_subset(subset, gap):
    _, owners, pending = _subset_req(subset)
    # Exact joint initial-margin envelope flip at mark=100 (IM=20%/lot):
    #   hi_only (c_hi BUY 2 @ 126): 713 -> Rejected (initial deficit), 714 -> Accepted
    #   both    (c_lo 90 + c_hi 126): 735 -> Rejected (initial deficit), 736 -> Accepted
    # One fee per projected order. Round the two realized postings
    # separately, but keep residual UPL fractional through the IM check.
    from math import ceil

    residual = sum(q for q, _ in pending)
    basis = Fraction(616 + sum(q * px for q, px in pending), 6 + residual)
    loss = sum(round((basis - 1) * q) for q in (4, 2))
    fees = len(pending) + 2
    boundary = ceil(9 + fees + loss + residual * (basis - 100 + 20))
    assert boundary == {"hi_only": 714, "both": 736}[subset]
    req, _, _ = _subset_req(subset, capital=boundary + gap)
    out = plan(req, owners).simulate()
    r203 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 203]
    if gap < 0:
        assert r203[0][0] == "Rejected" and r203[0][2] == "order risk initial deficit requires a nonreversing risk reduction"
    else:
        assert r203[0] == ("Accepted", 35, None)
        assert wallets(out)[(0, 1)][0] >= 0
    _emit({"test_id": f"H1b/{subset}/gap={gap}", "hypothesis": "H1b", "boundary": boundary})


@pytest.mark.parametrize("subset", ("lo_only", "hi_only"))
def test_ag672_h1c_future_only_invariance(subset):
    ra, owners, _ = _subset_req(subset, extra_quote=opportunity(8, 60, 1, side=-1, price=70))
    rb, _, _ = _subset_req(subset, extra_quote=opportunity(8, 60, 1, side=-1, price=125))
    assert ra.financial.order_bundle.opportunities != rb.financial.order_bundle.opportunities
    oa = plan(ra, owners).simulate()
    ob = plan(rb, owners).simulate()
    assert [r for r in oa.receipts if r.report.economic_at <= 35] == [
        r for r in ob.receipts if r.report.economic_at <= 35
    ]
    _emit({"test_id": f"H1c/{subset}", "hypothesis": "H1c"})


@pytest.mark.parametrize("fix", (16, 17))
def test_ag672_h2_upstream_regression_two_owner_oco(fix):
    quotes = (
        opportunity(1, 6, 5, price=92),
        opportunity(2, 10, 3),
        opportunity(3, 16, 2, side=-1, price=110),
        opportunity(4, 26, 9, side=-1, price=85),
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)),
    )
    out = plan(with_book(twins("trigger"), quotes, fee(1, 1), events), BRACKETS[::-1]).simulate()
    a = 5 - int(fix > 16) * 2
    assert out.funding[0].payment.entitled_lots == (("a", a), ("b", 3))
    _emit({"test_id": f"H2/fix={fix}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("non_monotonic_max_avg", "mutation_guard"))
def test_ag672_h3_guards_and_mutation(case):
    if case == "non_monotonic_max_avg":
        _, avg_none = _worst_subset_reserve(6, 616, 4, ())
        _, avg_lo = _worst_subset_reserve(6, 616, 4, ((2, 90),))
        _, avg_hi = _worst_subset_reserve(6, 616, 4, ((2, 126),))
        _, avg_both = _worst_subset_reserve(6, 616, 4, ((2, 90), (2, 126)))
        assert avg_hi == Fraction(868, 8) == avg_both  # worst subset of {lo, hi} IS {hi} = 108.5!
        assert avg_none == Fraction(616, 6) == avg_lo  # worst subset of {lo} IS {} = 102.667!
        assert Fraction(616 + 180 + 252, 10) < avg_hi
    else:
        exp = {"subset": "both", "best_avg": "217/2"}
        mut = deepcopy(exp)
        mut["best_avg"] = "1048/10"
        assert _first_diff(mut, exp) == "root.best_avg"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
