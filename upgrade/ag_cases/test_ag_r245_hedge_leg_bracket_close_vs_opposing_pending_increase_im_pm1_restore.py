"""AG245 independent audit: BAR1M hedge with long=10, short=-6; short leg closes
(6@101) while opposing leg submits a pending risk-increasing order vs NO-increase
control across warm==cold restore (both FEEDBACK_POLICIES)! Checks exact
position_side, lots, fees (currency, count), turnover, terminal balances,
reserved==0, and custody invariants!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261245.
Route: BAR1M hedge via tests.q12116.test_hedge_bar1m (both FEEDBACK_POLICIES).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_hedge_bar1m as h
from tests.q12116.test_oma_bar1m_funding_episode_custody import assert_cash_custody, episodes

SEED = 20261245


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_pos, got_cash, got_res, got_fees, got_to, exp_pos, exp_cash, exp_res, exp_fees, exp_to):
    assert got_pos == exp_pos, (got_pos, exp_pos)
    assert got_cash == exp_cash, (got_cash, exp_cash)
    assert got_res == exp_res, (got_res, exp_res)
    assert got_fees == exp_fees, (got_fees, exp_fees)
    assert got_to == exp_to, (got_to, exp_to)


@pytest.mark.parametrize("feedback", h.FEEDBACK_POLICIES)
@pytest.mark.parametrize("with_increase", [False, True])
def test_ag245_h1_h2_h3_hedge_close_vs_opposing_increase_restore(feedback: str, with_increase: bool):
    data, m = h.cover_case(second_cover=with_increase)
    _, f = h.scenario(mark="100")
    m = replace(m, active_maintenance=f.active_maintenance)
    schedule = [(h.C3 + h.SECOND, replace(h.cover_command(h.COVER), price_ticks=101, demand_count=6))]
    if with_increase:
        schedule.append((h.C3 + 5 * h.SECOND, h.place(h.SECOND_COVER, 0, lots=3, side=-1, price=104).command))
    prefix, result = h.cover_one_shot_and_restore(data, m, feedback, tuple(schedule))

    rows = episodes(result)
    assert len(rows) == 2 and episodes(prefix) == rows
    assert_cash_custody(result, rows)

    got_pos = {r["position_side"]: int(r["lots"]) for r in h._rows(result, "account.terminal_positions")}
    exp_pos = {"long": 10, "short": -3 if with_increase else 0}
    (bal,) = h._rows(result, "account.terminal_balances")
    got_cash, got_res = int(bal["available"]), int(bal["reserved"])
    got_fees = [(int(r["currency"]), int(r["count"])) for r in h._rows(result, "account.fees")]
    exp_fees = [(1, 2)] * (4 if with_increase else 3)
    # Exact hedge cash oracle (opening=1000, long fee=-2, funding long=-8 / short=+6, cover realized=+54,
    # fees=-2 per fill across 3 or 4 order fills): 1044 (no increase) / 1042 (with increase).
    exp_cash = 1000 - 8 + 54 - (10 if with_increase else 8) + 6
    exec_fills = h.fills(result)
    got_to = sum(int(r["fill_price_ticks"]) * abs(int(r["fill_delta_lots"])) for r in exec_fills)
    exp_to = 10 * 100 + 6 * 110 + 6 * 101 + (3 * 104 if with_increase else 0)
    assert got_to == exp_to and all(int(r["fill_delta_lots"]) > 0 for r in exec_fills)
    _compare(got_pos, got_cash, got_res, got_fees, got_to, exp_pos, exp_cash, 0, exp_fees, exp_to)
    with pytest.raises(AssertionError):
        _compare(got_pos, got_cash + 1, got_res, got_fees, got_to, exp_pos, exp_cash, 0, exp_fees, exp_to)
    with pytest.raises(AssertionError):
        _compare(got_pos, got_cash, got_res, got_fees, got_to + 1, exp_pos, exp_cash, 0, exp_fees, exp_to)

    _record({"round": "AG245", "tag": "ENGINE", "fb": feedback, "with_increase": with_increase, "pos": got_pos, "cash": got_cash, "turnover": got_to})
