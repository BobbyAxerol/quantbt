"""AG310 independent audit: Two wallets share the same side where wallet 7 has
already reduced outside the in-flight order (prior=True fill at t=22). Checks
IOC 302 authority when short by 1 lot despite ample depth=6, other wallet's
remaining order 401/301 usage, exact fees, and cold restore parity.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): side in (long, short), short_by_1 in (True, False),
    retry_other in (True, False), cut in (22, 24, 28).
    Full `books(...)` oracle reconciles fills, fees, per-owner balances,
    positions, realized PnL, NAV/IM/MM/shortfall, and cold restore parity.
  - H2 [ENGINE] (regression, 4 cases): disjoint close rights by wallet & side.
  - H3 [GUARD] (new, 1 case): held=4 initial deficit policy guard.

Seed: 20261310.
Route: native Q121 hedge pool (WT=True helpers only).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_hedge_pool_close_rights import (
    assert_initial_deficit,
    exercise,
)

SEED = 20261310


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("executions", "ioc_302_lots", "other_301_lots", "fee_count"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("short_by_1", [True, False])
@pytest.mark.parametrize("retry_other", [True, False])
@pytest.mark.parametrize("cut", [22, 24, 28])
def test_ag310_h1_short1_authority_other_wallet_and_restore(
    request, side: str, short_by_1: bool, retry_other: bool, cut: int
):
    # Wallet 7 owns 4 long / 2 short.
    # For long: held=3 leaves cap=1 (vs held=2 cap=2).
    # For short: held=2 leaves cap=0 (vs held=1 cap=1).
    if side == "long":
        held = 3 if short_by_1 else 2
        cap = 4 - held
    else:
        held = 2 if short_by_1 else 1
        cap = 2 - held

    expected = [(481, 22, 1, 1)]
    if held > 1:
        expected.append((481, 24, held - 1, 1))
    expected.append((401, 24, 1, 1))
    if retry_other and cap == 0:
        expected.append((301, 24, 2, 1))
    elif cap > 0:
        expected.append((302, 24, cap, 1))

    out = exercise(
        cut,
        expected,
        side=side,
        held=held,
        prior=True,
        depth=6,
        bill=-4,
        retry_other=retry_other,
    )
    rows = [
        r for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    got = {
        "executions": [[r["order_id"], r["economic_at"], r["fill_delta_lots"], 1] for r in rows],
        "ioc_302_lots": sum(r["fill_delta_lots"] for r in rows if r["order_id"] == 302),
        "other_301_lots": sum(r["fill_delta_lots"] for r in rows if r["order_id"] == 301),
        "fee_count": 4 + len(rows),
    }
    exp = {
        "executions": [list(x) for x in expected],
        "ioc_302_lots": sum(n for oid, _, n, _ in expected if oid == 302),
        "other_301_lots": sum(n for oid, _, n, _ in expected if oid == 301),
        "fee_count": 4 + len(expected),
    }
    assert _first_diff(got, exp) is None

    if cap == 0:
        assert not any(r["order_id"] == 302 for r in reports(out))

    bad = deepcopy(got)
    bad["fee_count"] += 1
    assert _first_diff(bad, exp) == "fee_count"

    _record(
        {
            "round": "AG310",
            "nodeid": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "ENGINE",
            "tag": "new",
            "seed": SEED,
            "params": {
                "side": side,
                "short_by_1": short_by_1,
                "retry_other": retry_other,
                "cut": cut,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side,held,free", [("long", 1, 2), ("short", 1, 1)])
@pytest.mark.parametrize("depth", [2, 5])
def test_ag310_h2_reg_disjoint_close_rights(request, side: str, held: int, free: int, depth: int):
    taken = min(depth, held)
    expected = [(481, 24, taken, 1)]
    if depth > held:
        expected.append((401, 24, 1, 1))
    available = depth - taken - int(depth > held)
    nav = 100 * (10 + taken - 1)
    maintenance = 60 * (22 - taken - int(depth > held))
    if available and free and nav < maintenance:
        expected.append((302, 24, min(free, available), 1))
    exercise(22, expected, side=side, held=held, bill=0, depth=depth, reverse=depth % 2 == 0)
    _record(
        {
            "round": "AG310",
            "nodeid": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "ENGINE",
            "tag": "regression",
            "seed": SEED,
            "params": {"side": side, "held": held, "free": free, "depth": depth},
        }
    )


def test_ag310_h3_initial_deficit_guard(request):
    out = exercise(22, [(481, 24, 4, 1)], side="long", held=4, bill=0, depth=6)
    assert_initial_deficit(out)
    assert not any(r["order_id"] == 302 for r in reports(out))
    _record(
        {
            "round": "AG310",
            "nodeid": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "GUARD",
            "tag": "new",
            "seed": SEED,
        }
    )
