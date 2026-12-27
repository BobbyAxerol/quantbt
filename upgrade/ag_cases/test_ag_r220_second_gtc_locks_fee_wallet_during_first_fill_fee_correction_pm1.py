"""AG220 independent audit: Second GTC locks the third-currency fee wallet (ccy=3)
while a carry/fee correction modifies the fee on fill 1! Sweep free fee-wallet
balance across (needed - 1, needed, needed + 1) quantum and verify exact per-wallet
accounting and atomic reserve release/commit!

Uses verified in-worktree helper `tests.q12116.test_shared_fee_currency`.
Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261220.
Route: QuantBTEndpoint.event_driven (input_mode='orders', native_currency_v1).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.q12116.test_shared_fee_currency import books, check, replay, view
from tests.q12116.test_native_maintenance_price_grid import _simulate

SEED = 20261220


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("edit,remaining", [("keep", 2), ("cancel", 0), ("shrink", 1)])
@pytest.mark.parametrize("funds", [-1, 0, 1])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_ag220_h1_h2_h3_second_gtc_fee_wallet_lock_pm1_quantum_across_cuts(edit: str, remaining: int, funds: int, cut: int):
    # First ETH sale fills 1 @ 3 (fee 2 in ccy=3), leaving `remaining` (0, 1, or 2) after cancel/shrink/keep.
    # Second GTC/sale needs 4 units of ccy=3 fee collateral at t=8 -> exact threshold = 2*(1+remaining) + 4!
    needed = 2 * (1 + remaining) + 4
    tokens = max(6, needed + funds)
    raw = books("depth", tokens=tokens, eth=(2,), arrival=8, edit=edit)
    allowed = tokens >= needed
    prefix = _simulate(view(raw, 8))
    held = 2 * remaining + 4 * int(allowed)
    got_prefix = balances(prefix)[0, 3][:2]
    assert got_prefix == (tokens - 2 - held, held), (got_prefix, tokens, held)

    executions = [(10, 3, 1, (2,))]
    if allowed:
        executions.append((11, 101, 4, (1,)))
    if remaining:
        executions.append((10, 3, remaining, (2,)))
    out = replay(raw, cut)
    check(out, tokens, executions)

    # Real-output negative mutation check on fee wallet
    with pytest.raises(AssertionError):
        check(out, tokens + 1, executions)

    _record({"round": "AG220", "tag": "ENGINE", "edit": edit, "funds": funds, "cut": cut, "tokens": tokens, "allowed": allowed})
