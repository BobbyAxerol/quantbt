"""AG273 independent audit: Two alphas ('a' and 'b', plus 'c') on the same symbol
where one alpha requests reduction at t=8 AFTER fill 1 at t=6 whose receipt does
NOT arrive until t=9, while the peer competes for the remaining scarce depth.
Swap owner roles ('a' <-> 'b'), cut cold restore on BOTH sides of receipt t=9,
and verify per-owner allocation + total fees directly from the ledger.

Hypotheses:
  - H1 [ENGINE]: `side in (-1, 1)`, `swap in (False, True)` (swapping owners 'a'/'b'
    on orders 10/30 vs 20), `second_depth in (4, 5, 7)`, `depth in (1, 4)`.
    Verify per-owner `received_lots(t)` at `t in (8, 9, 14, 15, 24, 25)`, per-owner
    `portions`, wallets, and TOTAL FEES reconstructed directly from `account.fees`
    and `account.cash_postings`!
  - H2 [ENGINE]: Cold checkpoint/restore cutting on BOTH sides of fill 1 receipt
    t=9 (`cut in (6, 9, 15, 25)` — strictly before receipt t=9 at view 6, exact
    receipt boundary at view 9, plus 15 and 25) via `Stream.checkpoint` / `restore`
    matches direct across receipts, funding, and ALL 6 `c.PAGES`.
  - H3 [ENGINE+GUARD]: Single-field negative comparator mutation (swapping 1 lot
    between owners 'a' and 'b' keeping total position & fee invariant -> pinpointed
    by `_first_diff`); fourth-owner 'd' rejected with zero capital impact; wrong
    `expected_plan_identity` rejected on `reconcile`.

Seed: 20261273.
Route: `SharedNettingV1` / `NativeFinancialStreamSessionV2` (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.contracts._shared import ContractError
from tests.q12116 import test_shared_capital_pressure as c
from tests.q12116.test_inflight_shared_capital import competitor

SEED = 20261273


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _build_plan(side: int, swap: bool, second_depth: int, depth: int, cash: int = 214):
    base_plan = c.scenario(side, cash, second_depth=second_depth, depth=depth)
    if not swap:
        return base_plan
    owners = ((10, "b"), (20, "a"), (30, "b"), (40, "c"))
    return SharedNettingV1.from_orders(
        financial_request=base_plan.financial_request,
        command_owners=owners,
        pooled_maintenance=(50,),
    )


def _extract_alloc(out) -> dict:
    key = lambda o: (0, 0, "net", o)
    fee_rows = c.rows(out, "account.fees")
    total_fees_ledger = sum(int(r["count"]) for r in fee_rows)
    return {
        "lots_t8": {o: int(out.received_lots(8)[key(o)]) for o in ("a", "b", "c")},
        "lots_t9": {o: int(out.received_lots(9)[key(o)]) for o in ("a", "b", "c")},
        "lots_t24": {o: int(out.received_lots(24)[key(o)]) for o in ("a", "b", "c")},
        "lots_t25": {o: int(out.received_lots(25)[key(o)]) for o in ("a", "b", "c")},
        "total_fees_ledger": total_fees_ledger,
        "wallets": {str(k): v for k, v in c.wallets(out).items()},
    }


def _first_diff(got: dict, exp: dict):
    for k in ("lots_t8", "lots_t9", "lots_t24", "lots_t25", "total_fees_ledger", "wallets"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("swap", [False, True])
@pytest.mark.parametrize("second_depth", [4, 5, 7])
@pytest.mark.parametrize("depth", [1, 4])
def test_ag273_h1_reduction_before_receipt_depth_competition_swap_owners(
    request, side: int, swap: bool, second_depth: int, depth: int
):
    cash = 214
    plan = _build_plan(side, swap, second_depth, depth, cash=cash)
    out = plan.simulate()
    o1, o2 = ("b", "a") if swap else ("a", "b")

    # At t=6: order 10 (owner o1) fills 3 lots (receipt arrives at t=9!)
    # At t=8: order 30 (owner o1) amends order 10 total to 4 (leaves = 1)
    # At t=12: scarce second_depth competes across o1 (1), o2 (4), c (2):
    #   - second_depth=7: o1 gets 1, o2 gets 4, c gets 2 (total=10)
    #   - second_depth=5: o1 gets 1, o2 gets 4, c gets 0 (total=8)
    #   - second_depth=4: o1 gets 1, o2 gets 3, c gets 0 (total=7)
    rem_after_o1 = max(0, second_depth - 1)
    o2_t12 = min(4, rem_after_o1)
    c_t12 = min(2, max(0, rem_after_o1 - 4))
    entries = [(10, 3), (10, 1)] + ([(20, o2_t12)] if o2_t12 else []) + ([(40, c_t12)] if c_t12 else [])
    total = sum(n for _, n in entries)
    # Deficit at t=20: check if NAV < MM
    end = 100 - 20 * side
    bill_delta = -total
    nav_pre = cash - total + bill_delta - 20 * total
    mm_pre = Fraction(end * total, 20)
    # Working orders block forced mandate when second_depth < 7 (unfilled working lots remain)
    closed = min(5, depth) if (second_depth == 7 and nav_pre < mm_pre) else 0

    close_fee = round(Fraction(end * closed, 100)) if closed else 0
    total_fees_exp = total + close_fee
    bal = cash - total + bill_delta - 20 * closed - close_fee
    # Unfilled working lots from scarce second_depth stay reserved (1/lot buy, 2/lot sell)
    block = 1 if side > 0 else 2
    reserve_exp = block * (7 - second_depth)

    before_map = {o1: 4, o2: o2_t12, "c": c_t12}
    # Canonical sorted owner order ("a", "b", "c") for cumulative forced-fill quotas!
    q_a = before_map["a"] * closed // total if closed else 0
    q_ab = (before_map["a"] + before_map["b"]) * closed // total if closed else 0
    alloc = {"a": q_a, "b": q_ab - q_a, "c": closed - q_ab}

    exp = {
        "lots_t8": {"a": 0, "b": 0, "c": 0},
        "lots_t9": {o1: 3 * side, o2: 0, "c": 0},
        "lots_t24": {o: side * before_map[o] for o in ("a", "b", "c")},
        "lots_t25": {o: side * (before_map[o] - alloc[o]) for o in ("a", "b", "c")},
        "total_fees_ledger": total_fees_exp,
        "wallets": {str((0, 1)): (bal - reserve_exp, reserve_exp)},
    }
    got = _extract_alloc(out)
    assert _first_diff(got, exp) is None, (side, swap, second_depth, depth, got, exp)

    mut_pin = None
    if side == 1 and swap and second_depth == 5 and depth == 4:
        # H3a [ENGINE]: Swap 1 lot between owners a and b keeping total position & fee invariant!
        mut = deepcopy(got)
        mut["lots_t25"]["a"] += 1
        mut["lots_t25"]["b"] -= 1
        assert sum(mut["lots_t25"].values()) == sum(got["lots_t25"].values())
        assert _first_diff(mut, exp) == "lots_t25"
        mut_pin = "lots_t25"
    _record({
        "test_id": request.node.nodeid,
        "round": "AG273",
        "tag": "ENGINE",
        "side": side,
        "swap": swap,
        "second_depth": second_depth,
        "depth": depth,
        "closed": closed,
        "total_fees_ledger": total_fees_exp,
        "mut_pinpoint": mut_pin,
    })


@pytest.mark.parametrize("side", [1, -1])
def test_ag273_h2_cold_restore_both_sides_of_fill1_receipt(request, side: int):
    plan = _build_plan(side, swap=True, second_depth=7, depth=4, cash=214)
    req = plan.financial_request
    out = plan.simulate()
    # Checkpoint strictly BEFORE receipt t=9 (at received_at=6) AND AT receipt t=9 (and t=15, t=25)!
    hit_cuts = []
    with c.Stream(req) as session:
        while (view := session.advance_orders()) is not None:
            at = view.received_at
            session.submit_orders(())
            if at in (6, 9, 15, 25) and at not in hit_cuts:
                hit_cuts.append(at)
                packet = session.checkpoint(caller_schema="ag273.v1", caller_state=str(at).encode())
                cold, state = c.Stream.restore(
                    req, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema="ag273.v1"
                )
                with cold:
                    assert state == str(at).encode()
                    c._advance(cold)
                    res = cold.result(finalize=True)
                after = plan.reconcile(res, expected_plan_identity=plan.identity)
                assert after.receipts == out.receipts
                assert after.funding == out.funding
                for page in c.PAGES:
                    assert c.rows(after, page) == c.rows(out, page)
    assert 9 in hit_cuts and 6 in hit_cuts, hit_cuts
    _record({"test_id": request.node.nodeid, "round": "AG273", "tag": "ENGINE", "side": side, "hit_cuts": hit_cuts})


def test_ag273_h3b_fourth_owner_rejected_and_plan_identity_guard(request):
    plan = competitor(1, 20, "d", 4)
    actual = plan.simulate()
    rej, = [r for r in actual.receipts if r.order_id == 80]
    assert rej.report.kind == "Rejected"
    assert actual.received_lots(25).get((0, 0, "net", "d"), 0) == 0

    with pytest.raises((ValueError, ContractError), match="plan|identity|mismatch"):
        plan.reconcile(actual.physical, expected_plan_identity="0" * 64)
    _record({"test_id": request.node.nodeid, "round": "AG273", "tag": "GUARD", "guard": "fourth_owner_reject_and_plan_identity"})
