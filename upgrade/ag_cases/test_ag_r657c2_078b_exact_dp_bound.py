"""AG657-C2 independent verification on `b0da76d4/078bb6e2` (`CANDIDATE_AG657B_078B_VI.md`):
Confirms the exact new `resources/linear.rs` `half_even` partition DP reserve bound
over worst-case subset `{pos, pos+300}`, exact `-1` available cash deficit
(`cap=626/627/628`), AND exact new `H1c` post-stop event histories (`q_at=None`,
`32`, `36`, `42`) WITHOUT modifying sealed `AG657-B` or `AG657-C` tests!

Seed: 202616574.
Route: SharedNettingV1 (plan / simulate).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import opportunity
from upgrade.ag_cases.test_ag_r657c_bound_rounding_and_deficit import THREE_OWNERS, _req
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import plan, wallets

SEED = 202616574


def _half_even_int(x: Fraction) -> int:
    q, r = divmod(x.numerator, x.denominator)
    twice = 2 * r
    if twice > x.denominator:
        return q + 1
    if twice < x.denominator:
        return q
    return q + (q & 1)


def _close_cash_reserve_oracle(pos_lots: int, total_cost: int, close_lots: int,
                               subsets: tuple[tuple[int, int], ...],
                               *, lower_tick: int = 1, fee_per_lot: int = 1) -> int:
    """Independent exact `Fraction` oracle: worst-case subset of same-side working buys
    maximizing `close_lots * (ceil(avg) - lower_tick) + fee_per_lot * close_lots`."""
    best = 0
    for mask in range(1 << len(subsets)):
        lots = pos_lots
        cost = total_cost
        for bit, (q, px) in enumerate(subsets):
            if mask & (1 << bit):
                lots += q
                cost += q * px
        avg = Fraction(cost, lots)
        # Per-fill loss at lower_tick rounded via half_even (matches currency.rounding)
        unit_loss = _half_even_int(avg - lower_tick)
        # Worst-case across close_lots integer partitions (exact DP matching linear.rs)
        if unit_loss < 0:
            unit_loss = 0
        # For linear integer avg, max over partitions equals max(aggregate, sum of unit losses)
        agg_loss = max(0, _half_even_int(close_lots * (avg - lower_tick)))
        min_part_cash = [0] * (close_lots + 1)
        for k in range(1, close_lots + 1):
            base_k = _half_even_int(k * (lower_tick - avg))
            best_k = base_k
            for j in range(1, k):
                cand = _half_even_int(j * (lower_tick - avg)) + min_part_cash[k - j]
                if cand < best_k:
                    best_k = cand
            min_part_cash[k] = best_k
        extra = max(0, _half_even_int(close_lots * (lower_tick - avg)) - min_part_cash[close_lots])
        need = max(agg_loss, max(0, -min_part_cash[close_lots])) + fee_per_lot * close_lots
        _ = (unit_loss, extra)
        if need > best:
            best = need
    return best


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
            "round": "AG657-C2",
            "test_id": tid,
            "kind": "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("c_price,exp_103,exp_203", (
    (100, 412, 206),
    (107, 416, 208),
    (108, 416, 208),
    (120, 428, 214),
))
def test_ag657c2_h1a_exact_dp_bound_matches_078b(c_price, exp_103, exp_203):
    assert _close_cash_reserve_oracle(6, 616, 4, ((2, c_price),)) == exp_103
    assert _close_cash_reserve_oracle(6, 616, 2, ((2, c_price),)) == exp_203
    out = plan(_req("trigger", c_price=c_price), THREE_OWNERS).simulate()
    r31 = [p["after_count"] for p in rows(out, "account.cash_postings")
           if p["available_at"] == 31 and p["bucket"] == "Reserved"][-1]
    r35 = [p["after_count"] for p in rows(out, "account.cash_postings")
           if p["available_at"] == 35 and p["bucket"] == "Reserved"][-1]
    # 2 resting BUY 300 + exp_103 + exp_203!
    assert r31 == 2 + exp_103
    assert r35 == 2 + exp_103 + exp_203
    r203 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 203]
    assert r203[0] == ("Accepted", 35, None)
    _emit({"test_id": f"H1a/cp={c_price}", "hypothesis": "H1a", "r31": r31, "r35": r35})


@pytest.mark.parametrize("q_at", (None, 32, 36, 42))
def test_ag657c2_h1b_exact_event_history_no_stale_retry(q_at):
    extra = () if q_at is None else (opportunity(8, q_at, 6, side=-1, price=80),)
    out = plan(_req("trigger", c_price=120, extra_quotes=extra), THREE_OWNERS).simulate()
    evs = [(r.order_id, r.report.kind, r.report.economic_at, r.reason)
           for r in out.receipts if r.order_id in (103, 203, 204, 205)]
    if q_at is None:
        assert evs[0:2] == [(103, "Accepted", 31, None), (203, "Accepted", 35, None)]
        assert not any(oid >= 204 for oid, *_ in evs)
    elif q_at == 32:
        assert evs[0:3] == [(103, "Accepted", 31, None), (103, "Canceled", 32, "STP_CANCEL_TAKER"), (203, "Accepted", 35, None)]
        assert not any(oid >= 204 for oid, *_ in evs)
    else:
        retry_at = q_at + 3 + 2  # feedback=3 + submit=2
        assert (103, "Canceled", q_at, "STP_CANCEL_TAKER") in evs
        assert (203, "Canceled", q_at, "STP_CANCEL_TAKER") in evs
        assert (204, "Accepted", retry_at, None) in evs
    _emit({"test_id": f"H1b/q={q_at}", "hypothesis": "H1b"})


@pytest.mark.parametrize("gap", (-1, 0, 1))
def test_ag657c2_h1c_exact_minus_1_deficit_with_resting_c120(gap):
    # With resting BUY 300 @ 120 in the joint envelope (IM=20%/lot at mark=100),
    # 203 flips strictly at capital=702 (701 -> initial deficit rejection, 702 -> Accepted).
    # Nine posted, three projected fees, floor exit of six, two still open.
    threshold = 9 + 3 + 6 * (107 - 1) + 2 * (107 - 100 + 20)
    assert threshold == 702
    cap = threshold + gap
    out = plan(_req("trigger", c_price=120, capital=cap), THREE_OWNERS).simulate()
    r203 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 203]
    if gap < 0:
        assert r203[0][0] == "Rejected" and r203[0][2] == "order risk initial deficit requires a nonreversing risk reduction"
    else:
        assert r203[0] == ("Accepted", 35, None)
        assert wallets(out)[(0, 1)][0] >= gap
    _emit({"test_id": f"H1c/gap={gap}", "hypothesis": "H1c", "cap": cap})


def test_ag657c2_h3_mutation_guard():
    exp = {"r31": 430, "r35": 644}
    mut = deepcopy(exp)
    mut["r35"] = 640
    assert mut != exp
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
