"""AG178 amendment (attempt-002): Closes Codex REVIEW AG178 (2026-12-19T17:14:06Z).
Preserves sealed r178/attempt-001 untouched!
Sweeps option fixing across the intrinsic=0 strike boundary (OTM=90, ATM=100, ITM=125) on
QuantBTEndpoint.options('european_options_hedge'), verifying exact cash, claim, and NAV!
Explicitly documents that european_options_hedge uses fixing/expiry events without a separate
implied-volatility stream (profile limit).

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261178.
"""
from __future__ import annotations

from dataclasses import replace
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


@pytest.mark.parametrize("fix_val,exp_claim,exp_nav", (
    ("90",  0,       977.3),   # OTM: intrinsic payoff 0!
    ("100", 0,       977.3),   # ATM boundary: intrinsic payoff 0!
    ("125", 250_000, 1002.3),  # ITM: intrinsic payoff +25.00 (+250_000 minor)!
), ids=("otm-90", "atm-100", "itm-125"))
def test_ag178b_options_crossing_strike_intrinsic_zero_boundary(fix_val: str, exp_claim: int, exp_nav: float):
    """Exact intrinsic payoff across strike=100 boundary (no separate implied-vol clock feed in profile)."""
    row = next(r for r in plans() if r["name"] == "recognized")
    req = replace(
        row["request"],
        product_bundle=replace(
            row["request"].product_bundle,
            events=tuple(
                replace(ev, value=fix_val) if ev.event_id == 31_020 else ev
                for ev in row["request"].product_bundle.events
            ),
        ),
    )
    ep = QuantBTEndpoint.options(
        financial_family=family_spec(req, family="european_options_hedge"),
        **row["kwargs"],
    )
    res = ep.simulate(financial_request=req, strategy=Observe())
    bal = balances(res)[0, 0]
    assert int(bal[0]) == 9_898_000
    assert int(bal[5]) == exp_claim
    assert float(res.nav) == pytest.approx(exp_nav, abs=1e-9)
    _record({
        "round": "AG178", "attempt": "002", "fix_val": fix_val,
        "cash": int(bal[0]), "claim": int(bal[5]), "nav": float(res.nav),
        "note": "Profile uses fixing/expiry events (no separate implied-vol clock stream)",
        "seed": SEED,
    })
