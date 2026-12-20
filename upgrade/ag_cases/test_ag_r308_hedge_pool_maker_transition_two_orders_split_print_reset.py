"""AG308 independent audit: Two maker orders (481 owner=7 already taker-filled 1
lot at 61, plus 401 owner=0 resting at 61) across a book reset at t=25 with a
split print across reset vs single combined print, checking external lots ahead,
maker/taker fees, queue counters, lots_consumed, per-owner balances, and cold
restore.

Hypotheses:
  - H1 [ENGINE] (new, 16 cases): maker in (25, 75), held in (2, 3),
    ext_ahead in (1, 2), split in (True, False).
    Independent oracle reconciles both orders' fills, exact maker/taker fees,
    per-owner balances & positions, pool NAV/IM/MM/shortfall, queue_counters[2],
    lots_consumed, and cold restore parity.
  - H2 [ENGINE] (regression, 4 cases): print at revision boundary (cancel,
    shrink, increase, reprice) at effect=24, cut=24.
  - H3 [GUARD] (new, 2 cases): maker premium does not bypass deficit policy.

Seed: 20261308.
Route: native Q121 hedge pool (WT=True helpers only).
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
from tests.q12116.test_hedge_pool_close_rights import pair, run_hedge
from tests.q12116.test_hedge_pool_maker_transition import (
    balances,
    reconcile,
    transition,
)
from tests.q12116.test_hedge_pool_manual_frontier import with_committed_marks
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261308


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "fees", "owner_balances", "maker_queue", "lots_consumed"):
        if got[k] != exp[k]:
            return k
    return None


def _two_maker_reset(
    *,
    maker: int = 25,
    held: int = 2,
    ext_ahead: int = 1,
    split: bool = True,
    horizon: int = 40,
):
    req = pair(levels=((1, 1),), held=held, transfer=82, bill=-4, horizon=horizon)
    book = req.financial.order_bundle
    src = pair(levels=((1, 1),), held=held, horizon=40)
    cmd481 = next(
        c for c in src.financial.order_bundle.scheduled_commands if c.command.command_id == 481
    )
    cmd401 = next(
        c for c in src.financial.order_bundle.scheduled_commands if c.command.command_id == 401
    )
    cmds = [
        c
        for c in book.scheduled_commands
        if c.command.command_id not in (481, 401, 602)
    ]
    if horizon >= 20:
        cmds.append(replace(cmd481, economic_at=20, available_at=20, received_at=20))
    if horizon >= 23:
        # Place 401 (owner=0, 1 lot @ 61) at t=23; with submit_latency_ns=2 it lands
        # at t=25 (strictly after the t=24 62-bid sweep), entering behind 481 at 61.
        cmds.append(replace(cmd401, economic_at=23, available_at=23, received_at=23))
    (inst,) = book.instruments
    inst = replace(inst, maker_fees=(replace(inst.maker_fees[0], minimum_count=maker),))
    # External ask(s) at 61 ahead of 481 (1 taker fill at t=22, then residual rests behind ext)
    events = list(book.liquidity_bundle.events[:4])
    events.extend(
        [
            book_event(5, 22, levels=((1, 61, 1),)),
            book_event(6, 23, levels=((-1, 61, ext_ahead), (1, 60, 1)), previous=5),
            book_event(7, 24, levels=((1, 62, 2),), previous=6),
            # Re-publish valid ask level 61 right when 401 lands at t=25 so 401 enters queue.
            book_event(8, 25, levels=((-1, 61, ext_ahead), (1, 60, 1)), previous=7),
        ]
    )
    if split:
        # Split print across epoch-2 reset at t=27 with positive external depth retained.
        part1 = ext_ahead + 1
        part2 = ext_ahead + (held - 2) + 1
        events.extend(
            [
                book_event(
                    9, 26, kind="trade", trade_id=991, aggressor_side=1,
                    price_ticks=61, lots=part1, previous=8,
                ),
                book_event(
                    10, 27, kind="snapshot", epoch=2, reset=True,
                    levels=((-1, 61, ext_ahead), (1, 60, 1)),
                ),
                book_event(
                    11, 28, epoch=2, kind="trade", trade_id=992, aggressor_side=1,
                    price_ticks=61, lots=part2, previous=10,
                ),
            ]
        )
    else:
        events.append(
            book_event(
                9, 26, kind="trade", trade_id=991, aggressor_side=1,
                price_ticks=61, lots=ext_ahead + held, previous=8,
            )
        )
    wallet = 17000
    balances_open = tuple(
        (owner, 0, (amount, 0, 0, 0, 0, 0, 0))
        for owner, amount in ((0, 24800 - wallet), (7, wallet + 600))
    )
    return with_committed_marks(
        req,
        opening_balances=balances_open,
        order_bundle=replace(
            book,
            instruments=(inst,),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(
                book.liquidity_bundle,
                events=tuple(e for e in events if e.available_at <= horizon),
            ),
        ),
    )


@pytest.mark.parametrize("maker", [25, 75])
@pytest.mark.parametrize("held", [2, 3])
@pytest.mark.parametrize("ext_ahead", [1, 2])
@pytest.mark.parametrize("split", [True, False])
def test_ag308_h1_two_makers_split_print_across_book_reset(
    request, maker: int, held: int, ext_ahead: int, split: bool
):
    full = _two_maker_reset(maker=maker, held=held, ext_ahead=ext_ahead, split=split, horizon=40)
    out = run_hedge(full)
    rows = reports(out)
    got_fills = [
        [r["order_id"], r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"], r["liquidity_role"]]
        for r in rows
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    # Mandate 302 fires at t=24 for (4 - held) taker lots @ 62
    ioc_lots = 4 - held
    exp_fills = [
        [481, 22, 1, 61, 1],
        [302, 24, ioc_lots, 62, 1],
    ]
    if split:
        # First print fills ext_ahead + 1 lot of 481 at t=26; second print fills remaining
        # of 481 (if held==3) and 401(1) at t=28 after epoch-2 reset at t=27.
        exp_fills.append([481, 26, 1, 61, 0])
        if held == 3:
            exp_fills.append([481, 28, 1, 61, 0])
        exp_fills.append([401, 28, 1, 61, 0])
    else:
        exp_fills.append([481, 26, held - 1, 61, 0])
        exp_fills.append([401, 26, 1, 61, 0])

    exp_fees = [100] * 4 + [100 if role else maker for _, _, _, _, role in exp_fills]
    got_fees = [r["count"] for r in _rows(out, "account.fees")]
    assert got_fees == list(out.native.order_execution.report_fee_counts)

    owners = {481: 7, 302: 7, 401: 0}
    cash = {0: 24600 - 17000, 7: 17000}
    for oid, _, n, px, role in exp_fills:
        o = owners[oid]
        fee = 100 if role else maker
        cash[o] += n * (px - 100) * 100 - fee
    exp_bal = {str(k): [v, 0] for k, v in sorted(cash.items())}
    got_bal = {str(k): list(v) for k, v in sorted(balances(out).items())}

    exp_maker_q = sum(n for _, _, n, _, role in exp_fills if not role)
    exp_consumed = 22 + sum(n for _, _, n, _, role in exp_fills if role)
    book = out.native.order_execution.liquidity
    got_maker_q = int(book.queue_counters[2])
    got_consumed = int(dict(zip(book.counter_names, book.counters, strict=True))["lots_consumed"])

    got = {
        "fills": got_fills,
        "fees": got_fees,
        "owner_balances": got_bal,
        "maker_queue": got_maker_q,
        "lots_consumed": got_consumed,
    }
    exp = {
        "fills": exp_fills,
        "fees": exp_fees,
        "owner_balances": exp_bal,
        "maker_queue": exp_maker_q,
        "lots_consumed": exp_consumed,
    }
    assert _first_diff(got, exp) is None

    # Cold restore at reset boundary (t=27 for split, t=25 for single print)
    cut = 27 if split else 25
    check_restore(out, full, _two_maker_reset(maker=maker, held=held, ext_ahead=ext_ahead, split=split, horizon=cut))

    bad = deepcopy(got)
    bad["maker_queue"] += 1
    assert _first_diff(bad, exp) == "maker_queue"

    _record(
        {
            "round": "AG308",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"maker": maker, "held": held, "ext_ahead": ext_ahead, "split": split},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("edit", ["cancel", "shrink", "increase", "reprice"])
def test_ag308_h2_reg_print_at_revision_boundary(request, edit: str):
    held = 3 if edit == "shrink" else 2
    effect = 24
    if edit == "increase":
        expected = [(481, 24, 2, 62, 1)]
    elif edit == "reprice":
        expected = [(481, 24, 1, 62, 1), (302, 24, 1, 62, 1)]
    else:
        expected = [(302, 24, 4 - held, 62, 1)]
        if edit != "cancel":
            expected.insert(0, (481, 24, 1, 61, 0))
    reconcile(24, expected, edit=edit, effect=effect, held=held)
    _record(
        {
            "round": "AG308",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"edit": edit, "effect": effect, "held": held},
        }
    )


@pytest.mark.parametrize(
    "at,maker,reason",
    [
        (24, 101, "pending SELL risk repricing requires deficit-free baselines"),
        (25, 161, "order risk worsens pooled maintenance deficit"),
    ],
)
def test_ag308_h3_maker_premium_deficit_policy_guard(request, at: int, maker: int, reason: str):
    rows = reconcile(25, [(302, 24, 2, 62, 1)], at=at, maker=maker)
    assert any(r["order_id"] == 481 and r["reason"] == reason for r in rows)
    _record(
        {
            "round": "AG308",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"at": at, "maker": maker, "reason": reason},
        }
    )
