"""AG171 amendment (attempt-002): Closes Codex REVIEW AG171 (2026-12-19T17:00:32Z).
Preserves sealed r171/attempt-001 untouched!
Independent numeric oracle for IM, MM, NAV, PnL, and maintenance_shortfall with
multiplier=2 on the native hedge/risk route across exact 1-lot maintenance boundary!

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261171.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_hedge_funding_liquidation import _ledger, _maintenance_case, _risk
from tests.q12116.test_hedge_order_lifecycle import run_hedge

SEED = 20261171


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_risk_tuple(actual, expected) -> None:
    assert actual == pytest.approx(expected, abs=1e-9), f"risk mismatch: {actual} != {expected}"


@pytest.mark.parametrize("mark,exp_lots,exp_cash,exp_risk", (
    # Opening long=10@100, short=-6@110, cash=9800 (fee=200), IM=5%, MM=1%:
    # mark=60 -> NAV = (9800 + 10*(60-100)*10 - 6*(60-110)*10)/100 = (9800 - 4000 + 3000)/100?
    # Note: hedge_case uses quantum=0.01 (100 minor=1.0), qty=10 & 6, mark=60:
    #   gross = (8 + 6) * 60 = 840, IM = 840*0.05 = 42.0, MM = 840*0.01 = 8.4
    #   After selling 2 long @ 65 (realized loss + cash 2700): NAV = 7.0, shortfall = 8.4 - 7.0 = 1.4!
    (60,  8, 2700, (7.0,   840.0, 42.0,  8.4, 1.4)),
    # mark=105 -> healthy, NO maintenance reduction!
    #   gross = (10 + 6) * 105 = 1680, IM = 84.0, MM = 16.8, NAV = 178.0, shortfall = 0.0!
    (105, 10, 9800, (178.0, 1680.0, 84.0, 16.8, 0.0)),
), ids=("breach-reduce-2lots", "healthy-no-reduction"))
def test_ag171b_independent_im_mm_nav_shortfall_oracle(mark: int, exp_lots: int, exp_cash: int, exp_risk: tuple):
    """Independent hand-computed oracle for (NAV, gross_exposure, IM, MM, shortfall) & cash."""
    res = run_hedge(_maintenance_case("long", -1, 65, mark))
    cash, pos = _ledger(res)
    assert cash == (exp_cash, 0, 0, 0)
    assert pos["long"][0] == exp_lots
    assert pos["short"][0] == -6
    got_risk = _risk(res)
    _assert_risk_tuple(got_risk, exp_risk)

    with pytest.raises(AssertionError, match="risk mismatch"):
        _assert_risk_tuple((got_risk[0], got_risk[1], got_risk[2], got_risk[3] + 1.0, got_risk[4]), exp_risk)

    _record({"round": "AG171", "attempt": "002", "mark": mark, "risk": list(got_risk), "cash": cash[0], "seed": SEED})
