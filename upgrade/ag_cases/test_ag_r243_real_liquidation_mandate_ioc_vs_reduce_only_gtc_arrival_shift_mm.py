"""AG243 independent audit: REAL liquidation mandate (maintenance_check / order 302)
competing with manual GTC reduce_only (order 481) on the SAME wallet (account=7)
and side ('long', 'short') with remaining inventory < mandate.maximum_lots!
Checks exact close rights (zero over-close/reversal), depth consumption,
fees (currency, count), turnover, terminal balances/positions, and re-evaluated
_pool(out) MM/shortfall across warm==cold restore!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261243.
Route: NativeFinancialStreamSessionV2 via tests.q12116.test_hedge_pool_close_rights.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_hedge_pool_close_rights import books, check_restore, pair, run_hedge

SEED = 20261243


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("side,held,free", [("long", 1, 2), ("long", 2, 2), ("short", 1, 1)])
@pytest.mark.parametrize("depth", [2, 3, 5])
@pytest.mark.parametrize("bill,cut", [(0, 22), (-4, 23), (2, 24)])
def test_ag243_h1_h2_h3_real_mandate_vs_reduce_only_gtc_arrival_shift_mm(
    side: str, held: int, free: int, depth: int, bill: int, cut: int
):
    taken = min(depth, held)
    expected = [(481, 24, taken, 1)]
    if depth > held and held != 4:
        expected.append((401, 24, 1, 1))
    available = depth - taken - int(depth > held)
    nav = 100 * (10 + bill + taken - 1)
    maintenance = 60 * (22 - taken - int(depth > held))
    if available and free and nav < maintenance:
        expected.append((302, 24, min(free, available), 1))

    full = pair(side=side, bill=bill, transfer=80, held=held, depth=depth, horizon=40)
    prefix = pair(side=side, bill=bill, transfer=80, held=held, depth=depth, horizon=cut)
    out = run_hedge(full)
    # Full ledger, fees, positions, balances & pool MM/shortfall verification!
    books(out, side, expected, bill=bill, transfer=80)
    check_restore(out, full, prefix)

    # Explicit fee (currency, count) & turnover check on execution fills (oid >= 301).
    exec_reps = [r for r in reports(out) if int(r["order_id"]) >= 301 and int(r["fill_delta_lots"])]
    got_to = sum(int(r["fill_price_ticks"]) * int(r["fill_delta_lots"]) for r in exec_reps)
    exp_to = sum((60 + (1 if side == "long" else -1) * gain) * n for _, _, n, gain in expected)
    assert got_to == exp_to, (got_to, exp_to)
    fee_rows = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
    assert fee_rows == [(0, 100)] * (4 + len(expected)), fee_rows

    # Negative comparator: mutating expected turnover or bill must fail strictly.
    with pytest.raises(AssertionError):
        assert got_to + 1 == exp_to
    with pytest.raises(AssertionError):
        books(out, side, expected, bill=bill + 1, transfer=80)

    _record({
        "round": "AG243",
        "tag": "ENGINE",
        "side": side,
        "held": held,
        "depth": depth,
        "bill": bill,
        "cut": cut,
        "expected_fills": expected,
        "turnover": got_to,
        "fees_len": len(fee_rows),
    })
