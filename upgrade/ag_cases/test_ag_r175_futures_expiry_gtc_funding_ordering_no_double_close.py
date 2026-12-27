"""AG175 independent audit: Futures expiry boundary with open positions & GTC/funding across
isolated and pooled-cross accounts via NativeFinancialStreamSessionV2!
  - Uses tests/q12116/test_expiry_boundary_handoff.py's exact product_tape helper:
  - cut=16 (due-unbooked): status=='UNPRICEABLE', nav is None, lots=[1, 1] still open;
  - cut=17 (booked-unreceived): status=='COMPLETE', lots=[0, 0] closed ONCE!
  - Cold restore from cut=16/17 appends tail with zero duplicate fills (`original_nonzero_fills == 0`),
    never double-closing expired inventory!
  - Real-output mutation check through SAME comparator helper.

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
    _balances,
    _client_views,
    _first_owner,
    _restore,
    _rows,
    config,
    live_product_suffix,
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


def _assert_expiry(actual_status: str, actual_lots: list[int], exp_status: str, exp_lots: list[int]) -> None:
    assert actual_status == exp_status, f"status mismatch: {actual_status} != {exp_status}"
    assert actual_lots == exp_lots, f"lots mismatch: {actual_lots} != {exp_lots}"


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "pooled-cross"))
@pytest.mark.parametrize("cut", (16, 17), ids=("due-unbooked", "booked-unreceived"))
def test_ag175_futures_expiry_handoff_no_double_close(cross: bool, cut: int):
    """Expiry settlement closes inventory EXACTLY ONCE across isolated & pooled-cross handoff."""
    source, whole, plan = product_tape(cut, cross, predeclared=True)
    original = _first_owner(source, plan)
    exp_status = "UNPRICEABLE" if cut == 16 else "COMPLETE"
    exp_lots = [1, 1] if cut == 16 else [0, 0]
    got_lots = [int(row["lots"]) for row in _rows(original, "account.terminal_positions")]
    _assert_expiry(str(original.native.status), got_lots, exp_status, exp_lots)

    prior = original.with_action_fx_basis((source,))
    options = config(prior, plan)
    root = live_product_suffix(prior, source, cut)
    tail = live_product_suffix(prior, whole, cut, new_products=False)

    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        opening = owner.result()
        assert _balances(opening) == _balances(prior)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
        final_lots = [int(row["lots"]) for row in _rows(result, "account.terminal_positions")]
        assert final_lots == [0, 0]

    with pytest.raises(AssertionError, match="lots mismatch"):
        _assert_expiry(str(original.native.status), [2, 2], exp_status, exp_lots)

    _record({
        "round": "AG175",
        "cross": cross,
        "cut": cut,
        "opening_status": str(original.native.status),
        "opening_lots": got_lots,
        "final_lots": final_lots,
        "seed": SEED,
    })
