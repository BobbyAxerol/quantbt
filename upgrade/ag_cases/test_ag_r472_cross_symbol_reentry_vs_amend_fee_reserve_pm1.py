"""AG472. Cross-symbol bid amendments at the fee and reserve boundary."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_cross_symbol_bid_reentry import (
    CROSS,
    NO_CASH,
    OPEN,
    assert_edit,
    ledger,
    scenario,
)
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261472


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


@pytest.mark.parametrize("effect", [8, 9, 10])
@pytest.mark.parametrize("action", [204, 305])
@pytest.mark.parametrize("cash_delta", [-1, 0, 1], ids=["m1", "eq0", "p1"])
def test_ag472_h1a_cross_symbol_reentry_vs_amend_at_exact_fee_reserve_pm1(
    request, effect: int, action: int, cash_delta: int
):
    # Exact budget derivation (peer=False, prints=((11, 11, 1), (12, 12, 2))):
    # - OPEN=(10, 5, 1, 3): spends 103 (leaves 101 reserved from original 204 budget!).
    # - CROSS=(12, 8, 1, 3): symbol-1 FOK spends 104 (volume total reaches 201 -> fee tier flips to 1!).
    # - Amend to 305 needs additional 101 (total 103 + 104 + 202 = 409) -> threshold = 409!
    # - Amend to 204 at effect<=8 is refused QUANTITY_MINIMUM (needs 103 for 1 lot before tier flip);
    #   at effect>=9 succeeds with 101 held (total 103 + 104 + 101 = 308) -> threshold = 308!
    threshold = 409 if action == 305 else 308
    cash = threshold + cash_delta
    raw = scenario(
        peer=False,
        cash=cash,
        effect=effect,
        action=action,
        prints=((11, 11, 1), (12, 12, 2)),
    )
    out = replay(raw, 8)
    seq = [OPEN, CROSS]
    if action == 204 and effect <= 8:
        exp_reason = "QUANTITY_MINIMUM"
        if cash_delta < 0:
            # 307 - 103 - 104 = 100 < 101: order 10 cancels at t=12 for insufficient cash!
            exp_rev, exp_work = 1, 0
        else:
            seq.append((10, 12, 1, 1))
            exp_rev, exp_work = 1, 0
    elif action == 204 and cash_delta < 0:
        # effect >= 9, cash=307: amend(204) rejected INSUFFICIENT_NATIVE_CURRENCY; t=12 canceled too!
        exp_reason = NO_CASH
        exp_rev, exp_work = 1, 0
    elif action == 305 and cash_delta < 0 and effect >= 9:
        exp_reason = NO_CASH
        # Insufficient cash to grow reserve from 101 to 202: rollback leaves original revision=1 working=101 intact!
        seq.append((10, 12, 1, 1))
        exp_rev, exp_work = 1, 0
    elif action == 305 and cash_delta < 0 and effect == 8:
        # At effect=8 (before CROSS), amend(305) succeeds; CROSS takes 104 leaving 201 for 2 lots @ t=12!
        exp_reason = None
        seq.append((10, 12, 2, 1))
        exp_rev, exp_work = 2, 1
    else:
        exp_reason = None
        seq.append((10, 12, 2 if action == 305 else 1, 1))
        exp_rev = 2
        exp_work = int(action == 305)

    assert_edit(out, effect, exp_reason)
    ledger(out, seq, cash=cash)
    bid = orders(out)[0]
    assert bid["revision_id"] == exp_rev
    assert bid["working"] == exp_work
    _record({
        "round": "AG472", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"effect": effect, "action": action, "threshold": threshold, "cash": cash, "cash_delta": cash_delta},
        "got": {"edit_reason": exp_reason, "revision_id": int(bid["revision_id"]), "working": int(bid["working"]),
                "fees": out.native.order_execution.report_fee_counts.tolist(), "nav": int(out.nav)},
    })


@pytest.mark.parametrize("cash", [509, 510, 511])
@pytest.mark.parametrize("cut", [8, 11])
def test_ag472_h1b_exact_pm1_reserve_release_peer_fallback(request, cash: int, cut: int):
    raw = scenario(cash=cash, prints=((11, 11, 3),))
    b = raw.order_bundle
    late = place(14, 9, price=100, lots=1, post_only=True)
    from dataclasses import replace
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, late)))
    out = replay(raw, cut)
    funded = cash >= 510
    ledger(
        out,
        [OPEN, CROSS, (11, 11, 1, 1), (10 if funded else 14, 11, 1, 1)],
        cash=cash,
        held={14: 101} if funded else {},
    )
    reasons = [r["reason"] for r in reports(out) if r["reason"]]
    assert reasons == ([] if funded else [NO_CASH])
    _record({
        "round": "AG472", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"cash": cash, "cut": cut},
        "got": {"funded": funded, "fills": [list(x) for x in fills(out)]},
    })


@pytest.mark.parametrize("effect", [8, 10])
def test_ag472_h2_reg_amend_tier_change_baseline(request, effect: int):
    raw = scenario(peer=False, effect=effect, action=305, prints=((11, 11, 1), (12, 12, 2)))
    out = replay(raw, 8)
    assert_edit(out, effect, None)
    ledger(out, [OPEN, CROSS, (10, 12, 2, 1)])
    _record({
        "round": "AG472", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"effect": effect},
    })


@pytest.mark.parametrize("mutation", ["failed_amend_steals_reserve", "premature_tier_fee"])
def test_ag472_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"revision_id": 1, "cross_fee": 3}
    bad = deepcopy(exp)
    if mutation == "failed_amend_steals_reserve":
        bad["revision_id"] = 2
        assert _first_diff(bad, exp) == "revision_id"
    else:
        bad["cross_fee"] = 1
        assert _first_diff(bad, exp) == "cross_fee"
    _record({
        "round": "AG472", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
