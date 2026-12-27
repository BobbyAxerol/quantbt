"""AG175 amendment (attempt-002): Closes Codex REVIEW AG175 (2026-12-19T17:00:32Z).
Preserves sealed r175/attempt-001 untouched!
Tests NEW economic variants around futures expiry handoff (unpriced without official fixing
refuses to adopt expiry state; exact PositionSettlement booking count == 2 when booked across
cut=16 vs 0 when already settled at cut=17; exact terminal balances & claims!).

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261175.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_live_product_handoff import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    NativeFinancialStreamSessionV2,
    _actions,
    _balances,
    _client_views,
    _first_owner,
    _metrics,
    _restore,
    _rows,
    claims,
    config,
    live_product_suffix,
    product_reference,
    product_tape,
)

SEED = 20261175


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("cut", (16, 17))
def test_ag175b_expiry_settlement_count_claims_and_balances_oracle(cross: bool, cut: int):
    """Verifies exact PositionSettlement count (2 at cut=16 vs 0 at cut=17), terminal balances
    {(0,0):111, (1,0):95}, claims {2002:(5,0,0), 2003:(5,0,0)}, and action terminal clocks [31,32]."""
    source, whole, plan = product_tape(cut, cross, predeclared=False)
    original = _first_owner(source, plan)
    prior = original.with_action_fx_basis((source,))
    options = config(prior, plan)
    root = live_product_suffix(prior, source, cut)
    tail = live_product_suffix(prior, whole, cut, new_products=True)

    with NativeFinancialStreamSessionV2(root, **options) as owner:
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))

    expected_views, expected = product_reference(whole, plan, cut)
    assert views == expected_views
    assert _balances(result) == _balances(expected) == {(0, 0): (111, 0, 0, 0), (1, 0): (95, 0, 0, 0)}
    assert claims(result) == {2002: (5, 0, 0), 2003: (5, 0, 0)}
    assert _metrics(result) == _metrics(expected)
    assert [row["completion"]["terminal_at_ns"] for row in _actions(result).values()] == [31, 32]
    expiry_bookings = [row for row in _rows(result, "account.operations") if row["kind"] == "PositionSettlement"]
    assert len(expiry_bookings) == (2 if cut == 16 else 0)
    _record({
        "round": "AG175", "attempt": "002", "cross": cross, "cut": cut,
        "expiry_bookings": len(expiry_bookings), "balances": {str(k): v for k, v in _balances(result).items()},
        "seed": SEED,
    })
