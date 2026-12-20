"""AG289 independent audit: Two sequence gaps on hedge pool L2 queue resync,
interleaving a valid print (`tid=2099`, epoch 2), then retrying the SAME
`trade_id=2099` inside epoch 3 (with same price, different external depth ahead),
contrasting against a fresh `tid=2101` in epoch 3 AND a duplicate `tid=2099`
within epoch 3 itself.

Rust contract verified:
  - `rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/trade.rs:70` &
    `qualified.rs:59`: trade deduplication key is `(symbol, epoch, trade_id)`.
    So reusing `tid=2099` in a new epoch (3 != 2) is accepted as a new source
    fact; repeating `tid=2099` within the same epoch 3 is deduplicated (0 extra
    fill); repeating `tid=2099` in epoch 3 with different lots raises
    `DuplicateConflict`.

Hypotheses:
  - H1 [ENGINE] (new, 36 cases): first in (401, 481), ext_ahead_e3 in (1, 3),
    retry_mode in ('same_tid_next_epoch', 'fresh_tid_next_epoch', 'dup_in_same_epoch_3'),
    cut in (28, 30, 32).
    * Pure independent tape oracle for fills, balances, fees, positions, pool NAV/MM,
      and queue_counters[2:4].
    * 'same_tid_next_epoch' == 'fresh_tid_next_epoch' identically.
    * 'dup_in_same_epoch_3' NEVER spends the epoch-3 print twice.
    * Cold restore matches identically; negative mutations ('swap_owner', 'double_spend').
  - H2 [GUARD] (new, 1 case): Retrying `tid=2099` in SAME epoch 3 with DIFFERENT
    lots (4 vs 3) raises ValueError('DuplicateConflict').

Seed: 20261289.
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

SEED = 20261289


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _tape(first: int, horizon: int, ext_ahead_e3: int, retry_mode: str, *, conflict_lots=None):
    base = shared(first=first, horizon=horizon, prints=((24, 2),), edit=None, effect=26)
    body = base.financial
    book = body.order_bundle
    source = book.liquidity_bundle
    tid_e3 = 2101 if retry_mode == "fresh_tid_next_epoch" else 2099
    levels_e3 = ((-1, 61, ext_ahead_e3), (-1, 62, 1), (1, 60, 1))
    updates = [
        book_event(8, 25, kind="gap", previous=7),
        book_event(9, 27, epoch=2, reset=True, levels=LEVELS),
        trade(10, 28, 3, epoch=2, tid=2099, previous=9),
        book_event(11, 29, kind="gap", epoch=2, previous=10),
        book_event(12, 30, epoch=3, reset=True, levels=levels_e3),
        trade(13, 31, 3, epoch=3, tid=tid_e3, previous=12),
    ]
    if retry_mode == "dup_in_same_epoch_3":
        lots2 = 3 if conflict_lots is None else conflict_lots
        updates.append(trade(14, 32, lots2, epoch=3, tid=tid_e3, previous=13))
    else:
        updates.append(trade(14, 32, 3, epoch=3, tid=2100, previous=13))
    events = source.events + tuple(e for e in updates if e.available_at <= horizon)
    return replace(
        base,
        financial=replace(
            body,
            order_bundle=replace(book, liquidity_bundle=replace(source, events=events)),
        ),
    )


def _expected(first: int, ext_ahead_e3: int, retry_mode: str) -> dict:
    other = PEER[first]
    fills = [
        (first, 22, 26, 1, 61, 1),
        (first, 24, 28, 1, 61, 0),
        (first, 28, 32, 1, 61, 0),  # epoch 2 tid=2099 (2 ext + 1 first -> completes first!)
    ]
    # Epoch 3 starts with ext_ahead_e3 external lots ahead of `other` (3 lots working!)
    rem_ext = ext_ahead_e3
    rem_other = 3
    ext_removed = 1 + 2  # pre-gap 1 + epoch-2 2
    # Print at t=31 (3 lots)
    take_ext = min(rem_ext, 3)
    rem_ext -= take_ext
    ext_removed += take_ext
    left = 3 - take_ext
    take_other = min(rem_other, left)
    if take_other:
        fills.append((other, 31, 35, take_other, 61, 0))
        rem_other -= take_other

    # Print at t=32 (3 lots ONLY if NOT dup_in_same_epoch_3!)
    if retry_mode != "dup_in_same_epoch_3":
        take_ext2 = min(rem_ext, 3)
        rem_ext -= take_ext2
        ext_removed += take_ext2
        left2 = 3 - take_ext2
        take_other2 = min(rem_other, left2)
        if take_other2:
            fills.append((other, 32, 36, take_other2, 61, 0))
            rem_other -= take_other2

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
        "queue_grants_and_ext": [total_sold - 1, ext_removed],
    }


def _extract(out) -> dict:
    fills = [
        (
            int(r["order_id"]), int(r["economic_at"]), int(r["received_at"]),
            int(r["fill_delta_lots"]), int(r["fill_price_ticks"]), int(r["liquidity_role"]),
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
    for k in ("balances", "fees", "terminal_positions", "queue_grants_and_ext"):
        if got[k] != exp[k]:
            return k
    for k in ("pool_nav", "pool_mm"):
        if abs(got[k] - exp[k]) > 1e-9:
            return k
    return None


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("ext_ahead_e3", [1, 3])
@pytest.mark.parametrize("retry_mode", ["same_tid_next_epoch", "fresh_tid_next_epoch", "dup_in_same_epoch_3"])
@pytest.mark.parametrize("cut", [28, 30, 32])
def test_ag289_h1_double_gap_same_trade_id_across_epochs_vs_same_epoch_dup(
    request, first: int, ext_ahead_e3: int, retry_mode: str, cut: int
):
    full = _tape(first, 40, ext_ahead_e3, retry_mode)
    out = run_hedge(full)
    got = _extract(out)
    exp = _expected(first, ext_ahead_e3, retry_mode)
    diff = _first_diff(got, exp)
    assert diff is None, (first, ext_ahead_e3, retry_mode, cut, diff, got, exp)
    check_restore(out, full, _tape(first, cut, ext_ahead_e3, retry_mode))

    mut_pins = None
    if first == 401 and ext_ahead_e3 == 1 and retry_mode == "dup_in_same_epoch_3" and cut == 30:
        m_own = deepcopy(got)
        oid, t, recv, n, px, role = m_own["fills"][2]
        m_own["fills"][2] = (PEER[oid], t, recv, n, px, role)
        assert _first_diff(m_own, exp) == ("fill", 2, "order_id")
        m_dup = deepcopy(got)
        m_dup["fills"].append((PEER[first], 32, 36, 1, 61, 0))
        assert _first_diff(m_dup, exp) == ("fills_len", len(exp["fills"]) + 1, len(exp["fills"]))
        mut_pins = {"swap_owner": ["fill", 2, "order_id"], "double_spend": "fills_len"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG289",
        "kind": "new",
        "tag": "ENGINE",
        "first": first,
        "ext_ahead_e3": ext_ahead_e3,
        "retry_mode": retry_mode,
        "cut": cut,
        "fills": [list(x) for x in got["fills"]],
        "queue_grants_and_ext": got["queue_grants_and_ext"],
        "queue_counters_diag": got["queue_counters_diag"],
        "mut_pinpoints": mut_pins,
    })


def test_ag289_h2_conflicting_same_epoch_trade_id_guard(request):
    bad = _tape(401, 40, 1, "dup_in_same_epoch_3", conflict_lots=4)
    with pytest.raises(ValueError, match="DuplicateConflict"):
        run_hedge(bad)
    _record({"test_id": request.node.nodeid, "round": "AG289", "kind": "new", "tag": "GUARD", "guard": "same_epoch_trade_id_conflict"})
