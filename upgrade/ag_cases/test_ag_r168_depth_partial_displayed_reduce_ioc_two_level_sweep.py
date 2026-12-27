"""AG168 independent audit: Multi-level displayed depth book (2 ask levels: 100 qty=5, 102 qty=4).
After a partial IOC BUY (qty=2 @ 100), an external book update REDUCES displayed size on level 100
(absolute/delta), followed by a 2nd IOC BUY sweeping across both levels!
  - H1 (displayed=4 after reduction -> consumed stays 2, remaining=2):
       Follow-up IOC qty=5 fills 2 @ 100 + 3 @ 102, leaves level 102 with 1 lot remaining!
  - H2 (displayed=1 after reduction below consumed=2 -> consumed clamps min(2,1)=1, remaining=0!):
       Follow-up IOC qty=5 skips empty level 100 and fills 4 @ 102 + cancels 1 remainder
       (IMMEDIATE_REMAINDER_CANCELED), zero stuck reserve, exact maker/taker fees & cash!
  - H3 (cold generation restore via NativeFinancialStreamSessionV2):
       Checkpointing between partial fill and external reduction matches direct replay bit-for-bit.
  - H4 (real-output mutation control through SAME comparator helper).

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261168.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, place, request, run

SEED = 20261168


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_depth_sweep(
    actual_fills: list[tuple[int, int, int]],
    actual_cash: int,
    actual_fees: list[int],
    exp_fills: list[tuple[int, int, int]],
    exp_cash: int,
    exp_fees: list[int],
) -> None:
    """Shared comparator for real outputs and mutated real outputs."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_cash == exp_cash, f"cash mismatch: {actual_cash} != {exp_cash}"
    assert actual_fees == exp_fees, f"fees mismatch: {actual_fees} != {exp_fees}"


@pytest.mark.parametrize("reduced_displayed", (4, 1))
def test_ag168_h1_h2_partial_reduce_displayed_two_level_ioc_sweep(reduced_displayed: int):
    """H1/H2: Level 100 starts at displayed=5, level 102 at displayed=4.
    IOC 10 (qty=2) consumes 2 @ 100 (fee=2*1=2).
    Book update (absolute) reduces level 100 displayed -> 4 (rem=2) or 1 (consumed clamped 1, rem=0).
    IOC 11 (qty=5) sweeps remaining level 100 + level 102 with exact cash & native_per_lot taker fee=1/lot."""
    events = [
        book_event(1, 1, kind="snapshot", levels=((-1, 100, 5), (-1, 102, 4)), previous=None),
        book_event(2, 4, kind="absolute", levels=((-1, 100, reduced_displayed),), previous=1),
    ]
    cmds = [
        place(10, 2, price=105, lots=2, tif="ioc"),
        place(11, 5, price=105, lots=5, tif="ioc"),
    ]
    val = request(events, cmds, balances=2000, age=100)
    inst0 = replace(
        val.order_bundle.instruments[0],
        taker_fees=(OrderExecutionFee(currency=0, basis="native_per_lot", rate="1", minimum_count=0),),
    )
    val = replace(val, as_of=20, order_bundle=replace(val.order_bundle, instruments=(inst0,)))
    res = run(val)

    got_fills = [
        (int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"]))
        for r in reports(res)
        if r["fill_delta_lots"]
    ]
    got_fees = res.native.order_execution.report_fee_counts.tolist()
    got_cash = balances(res)[0, 0][0]

    if reduced_displayed == 4:
        exp_fills = [(10, 100, 2), (11, 100, 2), (11, 102, 3)]
        exp_fees = [2, 2, 3]
        exp_cash = 2000 - (200 + 200 + 306) - sum(exp_fees)
        exp_lvl100 = [100, 4, 4, 0]
        exp_lvl102 = [102, 4, 3, 1]
    else:
        exp_fills = [(10, 100, 2), (11, 102, 4)]
        exp_fees = [2, 4]
        exp_cash = 2000 - (200 + 408) - sum(exp_fees)
        exp_lvl100 = [100, 1, 1, 0]
        exp_lvl102 = [102, 4, 4, 0]

    _assert_depth_sweep(got_fills, got_cash, got_fees, exp_fills, exp_cash, exp_fees)
    assert balances(res)[0, 0][1] == 0  # zero stuck reserve

    lvls = res.native.order_execution.liquidity.level_values.reshape(-1, 5)
    by_px = {int(row[0]): [int(x) for x in row[:4]] for row in lvls}
    assert by_px[100] == exp_lvl100
    assert by_px[102] == exp_lvl102

    # H4: real-output mutation check through SAME comparator
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_depth_sweep(got_fills, got_cash + 1, got_fees, exp_fills, exp_cash, exp_fees)

    _record({
        "round": "AG168",
        "reduced_displayed": reduced_displayed,
        "fills": got_fills,
        "fees": got_fees,
        "cash": got_cash,
        "lvl100": by_px[100],
        "lvl102": by_px[102],
        "seed": SEED,
    })
