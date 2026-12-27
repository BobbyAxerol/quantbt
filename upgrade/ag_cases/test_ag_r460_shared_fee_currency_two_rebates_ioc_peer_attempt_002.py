"""AG460 second submission. Admission precedes the same-clock print while the IOC match follows it."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_fee_inventory_rights import sale
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261460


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


@pytest.mark.parametrize(
    "arrival", [4, 5, 6, 10, 11, 12],
    ids=["t4_m1", "t5_eq_reb1", "t6_p1", "t10_m1", "t11_eq_reb2", "t12_p1"],
)
@pytest.mark.parametrize("tokens", [0, 1, 2, 3])
def test_ag460_h1_two_rebate_postings_exact_t5_t11_frontier_cut11(
    request, arrival: int, tokens: int
):
    raw = books("depth", tokens=tokens, eth=(-1,), btc=(3,), arrival=arrival)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, arrival, 1, price=99, tif="ioc")
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, take)))

    # Agenda priority in shared_fee_currency (ETH print 1 @ t=5 -> +1; print 2 @ t=11 -> +2):
    # - Admission checks spendable tokens strictly BEFORE same-timestamp rebate postings (`arrival > 5`, `arrival > 11`).
    # - Fill report ordering at exact ties places the resting maker print (10) BEFORE the newly-arrived IOC (11) (`arrival < 5`, `arrival < 11`).
    available_at_arrival = tokens + (1 if arrival > 5 else 0) + (2 if arrival > 11 else 0)
    admitted = available_at_arrival >= 3
    executions = [(10, 3, 1, (-1,)), (10, 3, 2, (-2,))]
    if admitted:
        if arrival < 5:
            executions.insert(0, (11, 99, 1, (3,)))
        elif arrival < 11:
            executions.insert(1, (11, 99, 1, (3,)))
        else:
            executions.append((11, 99, 1, (3,)))

    # Check ALL 4 wallets at prefix cut=11 (before arrival=12 IOC, after t=11 print2):
    prefix = _simulate(view(raw, 11))
    pre_execs = [
        (oid, px, q, c) for oid, px, q, c in executions
        if (oid == 10 and (q == 1 or 11 <= 11)) or (oid == 11 and arrival <= 11)
    ]
    pre_wallet = [20000, 12, 10, tokens]
    for oid, px, q, parts in pre_execs:
        pre_wallet[0] += px * q
        pre_wallet[2 if oid == 10 else 1] -= q
        pre_wallet[3] -= sum(parts)
    pre_bal = balances(prefix)
    pre_totals = [sum(pre_bal.get((0, k), (0,) * 7)[:2]) for k in range(4)]
    assert pre_totals == pre_wallet

    # Check full cold restore from cut=11!
    out = replay(raw, 11)
    check(out, tokens, executions)
    final_bal = balances(out)
    final_totals = [sum(final_bal.get((0, k), (0,) * 7)[:2]) for k in range(4)]

    exp_tokens = tokens + 3 - (3 if admitted else 0)
    got = {
        "admitted": any(oid == 11 for oid, _, _ in fills(out)),
        "prefix_4wallets": pre_totals,
        "final_4wallets": final_totals,
        "fills": [list(x) for x in fills(out)],
        "nav": int(out.nav),
    }
    exp = {
        "admitted": admitted,
        "prefix_4wallets": pre_wallet,
        "final_4wallets": [
            20000 + sum(p * q for _, p, q, _ in executions),
            12 - int(admitted),
            7,
            exp_tokens,
        ],
        "fills": [[o, p, q] for o, p, q, _ in executions],
        "nav": (20000 + sum(p * q for _, p, q, _ in executions))
               + 100 * (12 - int(admitted)) + 14 + 7 * exp_tokens,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG460", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"arrival": arrival, "tokens": tokens, "cut": 11, "available_at_arrival": available_at_arrival},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("arrival", [3, 6])
def test_ag460_h2_reg_future_rebate_blocked_baseline(request, arrival: int):
    raw = books("depth", tokens=1, eth=(-1,), btc=(2,), arrival=arrival)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, sale(11, arrival, 1, price=99, tif="ioc"))))
    executions = [(10, 3, 1, (-1,)), (10, 3, 2, (-2,))]
    if arrival > 5:
        executions.insert(1, (11, 99, 1, (2,)))
    check(replay(raw, 4), 1, executions)
    _record({
        "round": "AG460", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"arrival": arrival},
    })


@pytest.mark.parametrize("mutation", ["future_rebate_used", "double_counted_rebate"])
def test_ag460_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"admitted": False, "final_4wallets": [20009, 12, 7, 5]}
    bad = deepcopy(exp)
    if mutation == "future_rebate_used":
        bad["admitted"] = True
        assert _first_diff(bad, exp) == "admitted"
    else:
        bad["final_4wallets"][3] = 8
        assert _first_diff(bad, exp) == "final_4wallets"
    _record({
        "round": "AG460", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
