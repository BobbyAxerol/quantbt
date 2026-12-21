"""AG460. Split ETH rebates at t5 and t11. BTC IOC arrival 3, 6 or 12 with restore at 4 or 6."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_fee_inventory_rights import sale
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay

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


@pytest.mark.parametrize("arrival", [3, 6, 12], ids=["pre_rebate1", "between_rebates", "post_rebate2"])
@pytest.mark.parametrize("tokens", [0, 1, 2, 3])
@pytest.mark.parametrize("cut", [4, 6])
def test_ag460_h1_two_rebate_postings_ioc_peer_frontier(
    request, arrival: int, tokens: int, cut: int
):
    raw = books("depth", tokens=tokens, eth=(-1,), btc=(3,), arrival=arrival)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, arrival, 1, price=99, tif="ioc")
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, take)))
    out = replay(raw, cut)

    # Maker ETH fills 1 lot at t=5 (rebate +1) and 2 lots at t=11 (rebate +2).
    # Peer BTC IOC needs 3 fee tokens at `arrival`.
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
    check(out, tokens, executions)

    exp_tokens = tokens + 3 - (3 if admitted else 0)
    got = {
        "admitted": any(oid == 11 for oid, _, _ in fills(out)),
        "token_wallet": list(balances(out)[0, 3][:2]),
        "fills": [list(x) for x in fills(out)],
        "nav": int(out.nav),
    }
    exp = {
        "admitted": admitted,
        "token_wallet": [exp_tokens, 0],
        "fills": [[o, p, q] for o, p, q, _ in executions],
        "nav": (20000 + sum(p * q for _, p, q, _ in executions))
               + 100 * (12 - int(admitted))
               + 2 * 7
               + 7 * exp_tokens,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG460", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"arrival": arrival, "tokens": tokens, "cut": cut, "available_at_arrival": available_at_arrival},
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
    exp = {"admitted": False, "token_wallet": [5, 0]}
    bad = deepcopy(exp)
    if mutation == "future_rebate_used":
        bad["admitted"] = True
        assert _first_diff(bad, exp) == "admitted"
    else:
        bad["token_wallet"][0] = 8
        assert _first_diff(bad, exp) == "token_wallet"
    _record({
        "round": "AG460", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
