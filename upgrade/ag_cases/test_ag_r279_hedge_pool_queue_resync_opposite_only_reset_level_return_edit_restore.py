"""AG279 independent audit: Hedge pool queue resync across two owners at the same
price after sequence loss on a partial order. Reset displays ONLY the opposite
side, then the same-side level returns with 1 lot ahead in queue while a shrink
or cancel arrives at the exact same clock. Check stale pre-reset trade (econ=26,
arrives=29), valid print (t=30), per-wallet close rights, fees, positions, pool
NAV/MM, lots_consumed, and QueueCountersV1[lots_granted, external_lots_removed]
against an INDEPENDENT tape oracle (no self-reference to `got`).

Hypotheses:
  - H1 [ENGINE] (first in (401, 481), reset_mode in ('opposite_only_then_return',
    'same_side_on_reset'), edit in (None, 'shrink', 'cancel'), cut in (25, 27, 29, 31)):
    * Pre-gap fills: (first, 22, 26, 1, 61, 1) taker + (first, 24, 28, 1, 61, 0) maker.
    * Gap at t=25.
    * 'opposite_only_then_return': reset at t=27 shows ONLY opposite side (1, 60, 1),
      then t=28 returns same-side (-1, 61, 1) (1 lot ahead in queue). Stale pre-reset
      trade (econ=26, arrives=29) MUST NOT grant fills at t=26 or t=29. Valid print at
      t=30 (lots=3) leaves 2 lots: [(other, 2)] if edit else [(first, 1), (other, 1)].
    * 'same_side_on_reset': control with (-1, 61, 2) present immediately at reset t=27
      (2 lots ahead in queue). Valid print at t=30 (lots=3) leaves 1 lot:
      [(other, 1)] if edit else [(first, 1)].
    * Full independent ledger verification: fills (owner, econ, recv, lots, px, role),
      balances, fees, terminal_positions, pool_nav, pool_mm, lots_consumed, and
      queue_grants_and_ext (`queue_counters[2:4]`).
  - H1b [ENGINE] (first in (401, 481), reset_mode in ('opposite_only_then_return',
    'same_side_on_reset'), edit in (None, 'shrink', 'cancel')):
    Omitting the stale trade (econ=26, arrives=29) yields IDENTICAL fills, balances,
    fees, positions, pool NAV/MM, lots_consumed, and queue_grants_and_ext.
  - H2 [ENGINE]: Three negative single-field mutations caught by `_first_diff`:
    (1) swap owner on a t=30 fill -> ('fill', idx, 'order_id');
    (2) drop a t=30 fill -> ('fills_len', ...);
    (3) mutate wallet balance by -1 -> 'balances'.
  - H3 [GUARD]: Non-monotonic trade event clock (economic_at > available_at) raises ValueError.

Seed: 20261279.
Route: Hedge pool L2 queue resync (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_queue_resync import LEVELS, OWNER, PEER, trade
from tests.q12116.test_hedge_pool_shared_print import shared
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261279


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _build_tape(first: int, horizon: int, reset_mode: str, edit, *, include_stale: bool = True):
    base = shared(first=first, horizon=horizon, prints=((24, 2),), edit=edit, effect=28)
    body = base.financial
    book = body.order_bundle
    source = book.liquidity_bundle
    if reset_mode == "opposite_only_then_return":
        updates = [
            book_event(8, 25, kind="gap", previous=7),
            book_event(9, 27, epoch=2, reset=True, levels=((1, 60, 1),)),
            book_event(10, 28, epoch=2, previous=9, levels=((-1, 61, 1), (1, 60, 1))),
        ]
        if include_stale:
            updates.append(trade(11, 29, 4, epoch=2, economic=26, previous=10))
            updates.append(trade(12, 30, 3, epoch=2, previous=11))
        else:
            updates.append(trade(11, 30, 3, epoch=2, previous=10))
    else:
        updates = [
            book_event(8, 25, kind="gap", previous=7),
            book_event(9, 27, epoch=2, reset=True, levels=LEVELS),
        ]
        if include_stale:
            updates.append(trade(10, 29, 4, epoch=2, economic=26, previous=9))
            updates.append(trade(11, 30, 3, epoch=2, previous=10))
        else:
            updates.append(trade(10, 30, 3, epoch=2, previous=9))
    events = source.events + tuple(e for e in updates if e.available_at <= horizon)
    return replace(
        base,
        financial=replace(
            body,
            order_bundle=replace(book, liquidity_bundle=replace(source, events=events)),
        ),
    )


def _expected(first: int, reset_mode: str, edit) -> dict:
    """Pure independent oracle derived solely from tape parameters."""
    other = PEER[first]
    fills = [
        (first, 22, 26, 1, 61, 1),
        (first, 24, 28, 1, 61, 0),
    ]
    if reset_mode == "same_side_on_reset":
        # 2 external lots ahead at t=27 reset; valid print of 3 grants 1 lot
        if edit:
            fills.append((other, 30, 34, 1, 61, 0))
        else:
            fills.append((first, 30, 34, 1, 61, 0))
        ext_removed_post = 2
    else:
        # Opposite-only reset at t=27; level returns at t=28 with 1 external lot ahead; print of 3 grants 2 lots
        if edit:
            fills.append((other, 30, 34, 2, 61, 0))
        else:
            fills.append((first, 30, 34, 1, 61, 0))
            fills.append((other, 30, 34, 1, 61, 0))
        ext_removed_post = 1

    cash = {0: 12300, 7: 12300}
    sold = {0: 0, 7: 0}
    fees = [100] * 4
    for oid, t, _recv, n, _px, _role in fills:
        a = OWNER[oid]
        sold[a] += n
        f = 100 if t == 22 else 25
        fees.append(f)
        cash[a] -= 3900 * n + f
    total_sold = sum(sold.values())
    return {
        "fills": fills,
        "balances": {a: (v, 0) for a, v in cash.items()},
        "fees": fees,
        "terminal_positions": [
            (0, 10 - sold[0], -3900 * sold[0]),
            (0, -6, 0),
            (7, 4 - sold[7], -3900 * sold[7]),
            (7, -2, 0),
        ],
        "pool_nav": 6 + total_sold - sum(fees[4:]) / 100,
        "pool_mm": 0.6 * (22 - total_sold),
        "lots_consumed": 23,
        "queue_grants_and_ext": [total_sold - 1, 1 + ext_removed_post],
    }


def _extract(out) -> dict:
    fills = [
        (
            int(r["order_id"]),
            int(r["economic_at"]),
            int(r["received_at"]),
            int(r["fill_delta_lots"]),
            int(r["fill_price_ticks"]),
            int(r["liquidity_role"]),
        )
        for r in reports(out)
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    liq = out.native.order_execution.liquidity
    pool = _pool(out)
    return {
        "fills": fills,
        "balances": {int(a): v for a, v in balances(out).items()},
        "fees": [int(r["count"]) for r in _rows(out, "account.fees")],
        "terminal_positions": [
            (int(r["account"]), int(r["lots"]), int(r["realized_native_count"]))
            for r in _rows(out, "account.terminal_positions")
        ],
        "pool_nav": float(pool["nav"]),
        "pool_mm": float(pool["maintenance_margin"]),
        "lots_consumed": int(dict(zip(liq.counter_names, liq.counters, strict=True))["lots_consumed"]),
        "queue_grants_and_ext": [int(x) for x in liq.queue_counters[2:4]],
        "queue_counters_diag": [int(x) for x in liq.queue_counters],
    }


def _first_diff(got: dict, exp: dict):
    if len(got["fills"]) != len(exp["fills"]):
        return ("fills_len", len(got["fills"]), len(exp["fills"]))
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for j, name in enumerate(("order_id", "economic_at", "received_at", "fill_delta_lots", "fill_price_ticks", "liquidity_role")):
            if gf[j] != ef[j]:
                return ("fill", i, name)
    for k in ("balances", "fees", "terminal_positions", "lots_consumed", "queue_grants_and_ext"):
        if got[k] != exp[k]:
            return k
    for k in ("pool_nav", "pool_mm"):
        if abs(got[k] - exp[k]) > 1e-9:
            return k
    return None


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("reset_mode", ["opposite_only_then_return", "same_side_on_reset"])
@pytest.mark.parametrize("edit", [None, "shrink", "cancel"])
@pytest.mark.parametrize("cut", [25, 27, 29, 31])
def test_ag279_h1_h2_queue_resync_opposite_only_reset_level_return_and_restore(
    request, first: int, reset_mode: str, edit, cut: int
):
    full = _build_tape(first, 40, reset_mode, edit, include_stale=True)
    out = run_hedge(full)
    got = _extract(out)
    exp = _expected(first, reset_mode, edit)

    # Stale pre-reset trade (economic_at=26, arrived at 29) MUST NOT grant fills at EITHER t=26 or t=29!
    assert not any(t in (26, 29) for _, t, _, _, _, _ in got["fills"]), got["fills"]
    diff = _first_diff(got, exp)
    assert diff is None, (first, reset_mode, edit, cut, diff, got, exp)
    check_restore(out, full, _build_tape(first, cut, reset_mode, edit, include_stale=True))

    mut_pins = None
    if first == 401 and reset_mode == "opposite_only_then_return" and edit is None and cut == 29:
        mut_owner = deepcopy(got)
        oid, t, recv, n, px, role = mut_owner["fills"][2]
        mut_owner["fills"][2] = (PEER[oid], t, recv, n, px, role)
        pin_owner = _first_diff(mut_owner, exp)
        assert pin_owner == ("fill", 2, "order_id")

        mut_drop = deepcopy(got)
        mut_drop["fills"].pop()
        pin_drop = _first_diff(mut_drop, exp)
        assert pin_drop == ("fills_len", len(exp["fills"]) - 1, len(exp["fills"]))

        mut_bal = deepcopy(got)
        mut_bal["balances"][0] = (mut_bal["balances"][0][0] - 1, 0)
        pin_bal = _first_diff(mut_bal, exp)
        assert pin_bal == "balances"

        mut_pins = {"swap_owner": list(pin_owner), "drop_fill": list(pin_drop), "balance_minus_1": pin_bal}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG279",
        "tag": "ENGINE",
        "kind": "new",
        "first": first,
        "reset_mode": reset_mode,
        "edit": edit,
        "cut": cut,
        "include_stale": True,
        "t30_fills": [[oid, n] for oid, t, _, n, _, _ in got["fills"] if t == 30],
        "queue_grants_and_ext": got["queue_grants_and_ext"],
        "queue_counters_diag": got["queue_counters_diag"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("reset_mode", ["opposite_only_then_return", "same_side_on_reset"])
@pytest.mark.parametrize("edit", [None, "shrink", "cancel"])
def test_ag279_h1b_omit_stale_trade_control(request, first: int, reset_mode: str, edit):
    with_stale = _extract(run_hedge(_build_tape(first, 40, reset_mode, edit, include_stale=True)))
    no_stale = _extract(run_hedge(_build_tape(first, 40, reset_mode, edit, include_stale=False)))
    exp = _expected(first, reset_mode, edit)

    assert not any(t in (26, 29) for _, t, _, _, _, _ in no_stale["fills"])
    assert _first_diff(no_stale, exp) is None, (first, reset_mode, edit, no_stale, exp)
    # Exact match between include_stale=True and include_stale=False across all economic outputs
    for k in ("fills", "balances", "fees", "terminal_positions", "lots_consumed", "queue_grants_and_ext"):
        assert no_stale[k] == with_stale[k], (k, no_stale[k], with_stale[k])
    assert no_stale["pool_nav"] == pytest.approx(with_stale["pool_nav"])
    assert no_stale["pool_mm"] == pytest.approx(with_stale["pool_mm"])

    _record({
        "test_id": request.node.nodeid,
        "round": "AG279",
        "tag": "ENGINE",
        "kind": "control",
        "first": first,
        "reset_mode": reset_mode,
        "edit": edit,
        "include_stale": False,
        "t30_fills": [[oid, n] for oid, t, _, n, _, _ in no_stale["fills"] if t == 30],
        "queue_grants_and_ext": no_stale["queue_grants_and_ext"],
        "queue_counters_diag": no_stale["queue_counters_diag"],
    })


def test_ag279_h3_invalid_trade_clock_guard(request):
    with pytest.raises(ValueError, match="economic_at <= available_at <= received_at"):
        trade(11, 28, 3, economic=29)
    _record({"test_id": request.node.nodeid, "round": "AG279", "tag": "GUARD", "guard": "invalid_trade_clock"})
