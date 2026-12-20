"""AG344 independent audit: Shared joint split — swaps owner names (`("c", "e")`
vs `("z", "a")`) and declaration order (`reverse in (False, True)`) when one
owner is left with 1 lot after reduction (`n in (1, 2, 3)`), verifying physical
cash/positions/pool_summary/funding conservation, per-owner `received_lots(40)`,
forced close owner & integer fees (`no rounding drift`), and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): n in (1, 2, 3), owner_pair in (("c", "e"), ("z", "a")),
    reverse in (False, True), liquidation in (False, True).
  - H2 [regression, ENGINE] (4 cases): `test_same_side_two_owners_combine` subset
    (n in (1, 3), liquidation in (False, True), reverse=True).
  - H3 [new, GUARD] (2 cases): exact integer fee & funding conservation across
    two owners for n in (1, 2).

Seed: 20261344.
Route: native Q121 shared joint hedge split (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_shared_joint_split import OTHER, divided
from tests.q12116.test_shared_reduction_authority import (
    CLOSE,
    LONG,
    OWNERS,
    TRADER,
    cash,
    envelope,
    fills,
    plan,
    pool_summary,
    positions,
    split_plan,
)

SEED = 20261344


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("short_d", "long_o1", "long_o2", "forced_owner", "forced_fee", "long_sum"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("n", [1, 2, 3])
@pytest.mark.parametrize("owner_pair", [("c", "e"), ("z", "a")])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("liquidation", [False, True])
def test_ag344_h1_owner_swap_and_order_with_1lot_conservation(
    request, n: int, owner_pair: tuple[str, str], reverse: bool, liquidation: bool
):
    o1, o2 = owner_pair
    plain = plan(
        envelope(funding=not liquidation, liquidation=liquidation),
        OWNERS + (((CLOSE, "c"),) if liquidation else ()),
    ).simulate()
    base_owners = tuple((oid, o1 if oid == LONG else nm) for oid, nm in OWNERS)
    bindings = base_owners + ((OTHER, o2),)
    req = divided(n, liquidation)
    out = split_plan(
        req,
        bindings[::-1] if reverse else bindings,
        (),
        (CLOSE,) if liquidation else (),
    ).simulate()

    assert cash(out.physical) == cash(plain.physical)
    assert positions(out.physical) == positions(plain.physical)
    assert pool_summary(out) == pool_summary(plain)
    assert out.funding == plain.funding

    held = out.received_lots(40)
    forced_owner = None
    forced_fee = None
    if liquidation:
        (forced,) = [f for f in fills(out) if f.forced]
        (owned,) = forced.portions
        forced_owner = owned.owner
        forced_fee = [list(x) for x in owned.fees]
        assert (owned.signed_lots, owned.physical_realized_count) == (-1, -1000)
        assert forced.report.fill_price_ticks == 40
    long_sum = sum(
        f.signed_lots for f in fills(out) if f.position_side == "long" and f.report.account == TRADER
    )
    got = {
        "short_d": int(held[TRADER, 1, "short", "d"]),
        "long_o1": int(held[TRADER, 1, "long", o1]),
        "long_o2": int(held[TRADER, 1, "long", o2]),
        "forced_owner": forced_owner,
        "forced_fee": forced_fee,
        "long_sum": int(long_sum),
    }
    # Per docs/alpha_portfolio.md L373, forced reduction allocates by sorted owner
    # with cumulative truncation toward zero, so max(o1, o2) takes the 1-lot forced close.
    forced_target = max(o1, o2) if liquidation else None
    exp = {
        "short_d": -2,
        "long_o1": (4 - n) - int(forced_target == o1),
        "long_o2": n - int(forced_target == o2),
        "forced_owner": forced_target,
        "forced_fee": [[1, 100]] if liquidation else None,
        "long_sum": 3 if liquidation else 4,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["long_o2"] += 1
    assert _first_diff(bad, exp) == "long_o2"

    _record(
        {
            "round": "AG344",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "n": n,
                "owner_pair": list(owner_pair),
                "reverse": reverse,
                "liquidation": liquidation,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("n", [1, 3])
@pytest.mark.parametrize("liquidation", [False, True])
def test_ag344_h2_reg_same_side_two_owners_combine(request, n: int, liquidation: bool):
    plain = plan(
        envelope(funding=not liquidation, liquidation=liquidation),
        OWNERS + (((CLOSE, "c"),) if liquidation else ()),
    ).simulate()
    out = split_plan(
        divided(n, liquidation),
        (OWNERS + ((OTHER, "e"),))[::-1],
        (),
        (CLOSE,) if liquidation else (),
    ).simulate()
    assert cash(out.physical) == cash(plain.physical)
    assert positions(out.physical) == positions(plain.physical)
    _record(
        {
            "round": "AG344",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"n": n, "liquidation": liquidation},
        }
    )


@pytest.mark.parametrize("n", [1, 2])
def test_ag344_h3_integer_fee_and_funding_conservation(request, n: int):
    plain = plan(envelope(funding=True, liquidation=False), OWNERS).simulate()
    out = split_plan(divided(n, False), OWNERS + ((OTHER, "e"),), (), ()).simulate()
    assert pool_summary(out) == pool_summary(plain)
    assert out.funding == plain.funding
    assert all(type(v) is int for v in cash(out.physical).values())
    _record(
        {
            "round": "AG344",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"n": n},
        }
    )
