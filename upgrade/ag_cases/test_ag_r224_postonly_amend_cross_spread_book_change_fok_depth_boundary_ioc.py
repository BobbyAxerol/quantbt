"""AG224 independent audit: Resting GTC post-only bid (10@99) amended to cross
ask (101) just as book shifts -> rejected (kind=2), preserving old resting maker
order! Immediately followed by FOK sized at (total_depth_in_limit, total+1),
then final IOC consuming remaining depth! Strictly native clock (no candle mix).

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261224.
Route: QuantBTEndpoint.event_driven (input_mode='orders', backend='rust', native_currency_v1).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_seeded_owner_priority import amend

SEED = 20261224


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_fills: list, got_bal: tuple[int, int], exp_fills: list, exp_bal: tuple[int, int]):
    assert got_fills == exp_fills, (got_fills, exp_fills)
    assert got_bal == exp_bal, (got_bal, exp_bal)


@pytest.mark.parametrize("fok_lots,exp_fok,exp_ioc", [
    (4, [(20, 100, 2), (20, 101, 2)], []),           # exact depth=4 -> FOK fills all, IOC gets 0!
    (5, [], [(30, 100, 1)]),                          # short by 1 -> FOK fails atomically, IOC takes 1@100!
])
def test_ag224_h1_h2_h3_postonly_amend_cross_then_fok_boundary_then_ioc(fok_lots, exp_fok, exp_ioc):
    events = (
        book_event(1, 1, levels=((1, 98, 2), (-1, 100, 2), (-1, 101, 2))),
    )
    cmds = (
        place(10, 2, price=99, lots=1, tif="gtc", post_only=True),
        amend(11, 10, 3, 1, 101),                                 # crosses ask 100 -> rejected!
        place(20, 4, price=101, lots=fok_lots, tif="fok"),        # depth boundary 4 vs 5
        place(30, 5, price=100, lots=1, tif="ioc"),               # final IOC consumes remaining depth
    )
    raw = request(events, cmds, balances=5000)
    b = raw.order_bundle
    maker_fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    taker_fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=3)
    inst = replace(b.instruments[0], maker_fees=(maker_fee,), taker_fees=(taker_fee,))
    out = run(replace(raw, as_of=20, order_bundle=replace(b, instruments=(inst,))))

    # Order 10 crossing amend rejected, original resting 1@99 preserved with worst-case reserve 99+max(1,3)=102!
    assert _order_state(out, 10)[:2] == (0, 1)
    assert any(r["order_id"] == 10 and r["report_kind"] == 2 for r in reports(out))

    got_f = fills(out)
    got_b = balances(out)[(0, 0)][:2]
    exp_f = exp_fok + exp_ioc
    exp_spent = (2 * 100 + 2 * 101 + 2 * 3) if fok_lots == 4 else (100 + 3)
    _compare(got_f, got_b, exp_f, (5000 - exp_spent - 102, 102))

    with pytest.raises(AssertionError):
        _compare(got_f, (got_b[0] + 1, got_b[1]), exp_f, (5000 - exp_spent - 102, 102))

    _record({"round": "AG224", "tag": "ENGINE", "fok_lots": fok_lots, "fills": got_f, "bal": list(got_b)})
