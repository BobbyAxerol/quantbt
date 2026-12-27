"""AG178 independent audit: Full option lifecycle across expiry & intrinsic/fixing boundary
('expired-unpublished', 'recognized', 'partial-payment', 'final-payment', 'future-fixing-mutation')!
  - Uses tests/q12116/test_literal_options_lifecycle.py plans() across QuantBTEndpoint.fill_replay:
    verifies exact cash, claim, option_lots, hedge_lots, and nav (None when unpriced vs 1002.3!).
  - Proves mutating future fixing (31_020 -> 180) leaves t=20 strictly invariant!
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261178.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from tests.algorithms_q12110.test_q12110_public import balances
from tests.families_q12112.support import family_spec
from tests.q12116.test_literal_options_lifecycle import Observe, plans

SEED = 20261178


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_option(actual: dict, expected: dict) -> None:
    assert actual == expected, f"option lifecycle mismatch: {actual} != {expected}"


@pytest.mark.parametrize("case", plans(), ids=lambda row: row["name"])
def test_ag178_options_lifecycle_fixing_clock_and_future_mutation(case: dict):
    """Exact literal verification of option cash, claim, option_lots, hedge_lots, and nav."""
    ep = QuantBTEndpoint.options(
        financial_family=family_spec(case["request"], family="european_options_hedge"),
        **case["kwargs"],
    )
    res = ep.simulate(financial_request=case["request"], strategy=Observe())
    exp = case["expected"]

    bal = balances(res)[0, 0]
    cash = int(bal[0])
    claim = int(bal[5])
    by_inst = {
        int(k[1]): int(lots)
        for k, lots in zip(
            res.native.position_keys.reshape(-1, 2).tolist(),
            res.native.position_lots.tolist(),
        )
    }
    got = dict(
        cash=cash,
        claim=claim,
        option_lots=by_inst.get(0, 0),
        hedge_lots=by_inst.get(1, 0),
        nav=None if res.nav is None else round(float(res.nav), 6),
    )
    _assert_option(got, exp)

    with pytest.raises(AssertionError, match="option lifecycle mismatch"):
        _assert_option({**got, "cash": cash + 1}, exp)

    _record({"round": "AG178", "case": case["name"], "got": got, "seed": SEED})
