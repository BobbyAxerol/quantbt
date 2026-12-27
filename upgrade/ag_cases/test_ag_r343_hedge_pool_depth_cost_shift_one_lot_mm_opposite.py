"""AG343 independent audit: Hedge pool depth cost — shifts 1 lot from tier 1
to tier 2 (`((3, 3), (1, 1))` cost `116` vs `((3, 2), (1, 2))` cost `117`),
setting wallet relative to required cost, comparing sweep costs (`bill=-4`) from margin-recovery preemption
(`bill=0`) across `offset in (-1, 0, 1)` and cold restore `cut in (23, 28)`.
Recomputes exact `MM`, verifies opposite leg (`account 0`), `lots_consumed`,
`INSUFFICIENT_NATIVE_CURRENCY`, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): tier_shift in (False, True), offset in (-1, 0, 1),
    bill in (-4, 0), cut in (23, 28).
  - H2 [regression, ENGINE] (4 cases): `test_refresh_preserves_consumed_lots_and_funding`
    subset (start=22, cut in (23, 28), wallet in (117, 120), levels=((2,2),(1,2))).
  - H3 [new, GUARD] (2 cases): `test_resting_gtc_reserve_is_not_spent_twice`
    (wallet in (114, 115), cut=28).

Seed: 20261343.
Route: native Q121 hedge pool depth sweep + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_pool_close_rights import books, run_hedge
from tests.q12116.test_hedge_pool_depth_cost import sweep, verify_sweep
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261343


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("expected_fills", "lots_consumed", "ioc_reason"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("tier_shift", [False, True])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("bill", [-4, 0])
@pytest.mark.parametrize("cut", [23, 28])
def test_ag343_h1_shift_one_lot_tier1_to_tier2_and_funding_gate(
    request, tier_shift: bool, offset: int, bill: int, cut: int
):
    if not tier_shift:
        # 3 lots @ gain 3 (cost 37+1), 1 lot @ gain 1 (cost 39+1). GTC 401 & 481 take 2 @ gain 3 -> IOC takes (1@3, 1@1).
        levels, cost, ioc = ((3, 3), (1, 1)), 116, [(1, 3), (1, 1)]
    else:
        # Trader 7 spends 38 on 481 and 79 on the two-lot IOC.
        levels, cost, ioc = ((3, 2), (1, 2)), 117, [(2, 1)]
    wallet = cost + offset
    preempted = bill == 0
    if preempted:
        exp_fills = [(401, 24, 1, 3), (481, 24, 1, 3)]
        exp_reason = None
    else:
        exp_fills = [(401, 24, 1, 3), (481, 24, 1, 3)]
        if offset >= 0:
            exp_fills.extend((302, 24, n, g) for n, g in ioc)
            exp_reason = None
        else:
            exp_reason = "INSUFFICIENT_NATIVE_CURRENCY"

    def build(at: int):
        return sweep(wallet=wallet, horizon=at, bill=bill, levels=levels, replay=True, reverse=(cut % 2 == 0))

    full = build(40)
    out = run_hedge(full)
    books(out, "long", exp_fills, bill=bill, transfer=wallet - 92 - bill)
    book = out.native.order_execution.liquidity
    lots_consumed = int(dict(zip(book.counter_names, book.counters, strict=True))["lots_consumed"])
    check_restore(out, full, build(cut))

    r302 = [r for r in reports(out) if r["order_id"] == 302]
    ioc_reason = r302[-1]["reason"] if (not preempted and offset < 0) else None
    got = {
        "expected_fills": [list(x) for x in exp_fills],
        "lots_consumed": lots_consumed,
        "ioc_reason": ioc_reason,
    }
    exp = {
        "expected_fills": [list(x) for x in exp_fills],
        "lots_consumed": 22 + sum(n for _, _, n, _ in exp_fills),
        "ioc_reason": exp_reason,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["lots_consumed"] += 1
    assert _first_diff(bad, exp) == "lots_consumed"

    _record(
        {
            "round": "AG343",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"tier_shift": tier_shift, "offset": offset, "bill": bill, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cut", [23, 28])
@pytest.mark.parametrize("wallet", [117, 120])
def test_ag343_h2_reg_refresh_preserves_consumed_lots(request, cut: int, wallet: int):
    expected = [(401, 22, 1, 1), (481, 22, 1, 1), (302, 24, 2, 2)]
    verify_sweep(cut, expected, wallet=wallet, levels=((2, 2), (1, 2)), replay=True, start=22)
    _record(
        {
            "round": "AG343",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cut": cut, "wallet": wallet},
        }
    )


@pytest.mark.parametrize("wallet", [114, 115])
def test_ag343_h3_resting_gtc_reserve_not_double_spent(request, wallet: int):
    def build(at: int):
        return sweep(levels=((3, 2), (2, 2)), wallet=wallet, start=22, first_bid=60, horizon=at, replay=True)

    prefix = build(28)
    out = run_hedge(prefix)
    debit = 75 if wallet == 115 else 0
    cash = {0: 246 - wallet, 7: wallet - debit}
    assert {r["account"]: (r["available"], r["reserved"]) for r in _rows(out, "account.terminal_balances")} == {
        a: ((total - 40) * 100, 4000) for a, total in cash.items()
    }
    full = build(40)
    final = run_hedge(full)
    check_restore(final, full, prefix)
    _record(
        {
            "round": "AG343",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"wallet": wallet},
        }
    )
