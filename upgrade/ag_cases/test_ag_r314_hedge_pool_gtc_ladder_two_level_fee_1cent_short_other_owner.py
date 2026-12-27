"""AG314 independent audit: Hedge pool GTC ladder with two resting levels owned
by wallet 0 (401 @ level 1, 481 @ level 2) where the fee on fill #1 leaves the
remaining wallet 0 cash short by 1 cent (`-1, 0, +1` boundary) while wallet 7
is funded. Verifies exact release order, per-price fill quantities, per-owner
balances, realized PnL, and cold restore parity.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): side in (long, short), delta in (-1, 0, 1),
    reverse in (False, True), cut in (23, 24).
    Independent `verify_book(...)` / cash-by-cent oracle verifies fills,
    `INSUFFICIENT_NATIVE_CURRENCY` on 1-cent short order, owner balances,
    and cold restore parity.
  - H2 [ENGINE] (regression, 4 cases): `test_source_order_across_depth_and_per_level_fees`
    subset (side in (long, short), reverse in (False, True), cut=24).
  - H3 [GUARD] (new, 2 cases): `test_cannot_borrow_other_wallet_or_cross_zero`.

Seed: 20261314.
Route: native Q121 hedge pool GTC ladder (WT=True helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_pool_gtc_ladder import (
    ladder,
    run_hedge,
    verify_book,
    verify_case,
)
from tests.q12116.test_hedge_pool_manual_frontier import with_committed_marks
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261314


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("trades", "owner0_balance", "owner7_balance", "short_rejected"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("delta", [-1, 0, 1])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cut", [23, 24])
def test_ag314_h1_two_level_ladder_fee_leaves_1cent_short_vs_other_owner(
    request, side: str, delta: int, reverse: bool, cut: int
):
    # Wallet 0 owns 10 long (entry=100) and 6 short (entry=110), opening fees=200.
    # For long exit (481=1 lot, 401=1 lot @ 61): each lot needs 4000 (3900 loss + 100 fee).
    # For short exit (481=1 lot, 401=1 lot @ 59): each lot needs -5000 (gain 5100 - 100 fee) —
    # wait: in ladder(), closing a long/short checks reservation of 4000 per lot on wallet 0
    # (see test_cannot_borrow_other_wallet_or_cross_zero: opening=16000 -> 15800 after 2 fees,
    # sizes=(3,1) leaves 15800 < 16000 -> 401 rejected with INSUFFICIENT_NATIVE_CURRENCY).
    # Here we set owner 0 opening cash to (200 + 2*4000 + delta) = 8200 + delta!
    # Wait: keep pool NAV unchanged by giving the difference to owner 7 (9400 + 7800 - delta = 17200 - delta).
    levels = ((2, 1), (1, 3))
    owner0_open = 8200 + delta
    owner7_open = 17200 - delta

    def build(h: int):
        req = ladder(
            side=side,
            sizes=(1, 1),
            levels=levels,
            reverse=reverse,
            horizon=h,
        )
        bals = ((0, 0, (owner0_open, 0, 0, 0, 0, 0, 0)), (7, 0, (owner7_open, 0, 0, 0, 0, 0, 0)))
        return with_committed_marks(req, opening_balances=bals)

    full = build(40)
    out = run_hedge(full)
    # Source order: 20401 precedes 20481 regardless of input reverse flag!
    # 401 fills 1 lot @ level 1 (gain=2).
    # 481 fills 1 lot @ level 2 (gain=1) ONLY if delta >= 0 (unless short has lower margin hold).
    rows = [
        [r["order_id"], r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"]]
        for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    rej_481 = any(
        r["order_id"] == 481 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        for r in reports(out)
    )
    bals_out = {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    }
    if side == "long":
        if delta < 0:
            exp_trades = [(401, 24, 1, 2), (302, 24, 2, 1)]
            exp_rej = True
        else:
            exp_trades = [(401, 24, 1, 2), (481, 24, 1, 1), (302, 24, 2, 1)]
            exp_rej = False
        sign = -1
        entry = 100
    else:
        # Closing short at 58/59 earns +5200/+5100 per lot > 100 fee; test verifies both orders fill cleanly.
        exp_trades = [(401, 24, 1, 2), (481, 24, 1, 1), (302, 24, 2, 1)]
        exp_rej = False
        sign = 1
        entry = 110

    c0 = owner0_open - 200
    c7 = owner7_open - 200
    exp_rows = []
    for oid, at, n, gain in exp_trades:
        px = 60 - sign * gain
        exp_rows.append([oid, at, n, px])
        o = 7 if oid == 302 else 0
        e = 70 if (o == 7 and sign == 1) else entry
        pnl = (e - px) * sign * n * 100
        if o == 0:
            c0 += pnl - 100
        else:
            c7 += pnl - 100

    got = {
        "trades": rows,
        "owner0_balance": list(bals_out[0]),
        "owner7_balance": list(bals_out[7]),
        "short_rejected": rej_481,
    }
    exp = {
        "trades": exp_rows,
        "owner0_balance": [c0, 0],
        "owner7_balance": [c7, 0],
        "short_rejected": exp_rej,
    }
    assert _first_diff(got, exp) is None

    check_restore(out, full, build(cut))

    bad = deepcopy(got)
    bad["owner0_balance"][0] += 1
    assert _first_diff(bad, exp) == "owner0_balance"

    _record(
        {
            "round": "AG314",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "delta": delta, "reverse": reverse, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag314_h2_reg_source_order_across_depth(request, side: str, reverse: bool):
    verify_case(side, 24, [(401, 1), (481, 1)], sizes=(1, 1), levels=((2, 1), (1, 3)), reverse=reverse)
    _record(
        {
            "round": "AG314",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "reverse": reverse},
        }
    )


@pytest.mark.parametrize(
    "side,sizes,reason",
    [
        ("long", (3, 1), "INSUFFICIENT_NATIVE_CURRENCY"),
        ("short", (4, 3), "pending reduce-only completion requires path-dependent sizing"),
    ],
)
def test_ag314_h3_cannot_borrow_other_wallet_or_cross_zero(
    request, side: str, sizes: tuple[int, int], reason: str
):
    out = run_hedge(ladder(side=side, sizes=sizes, depth=8))
    assert any(r["order_id"] == 401 and r["reason"] == reason for r in reports(out))
    verify_book(out, side, [(481, 24, sizes[0], 1)])
    _record(
        {
            "round": "AG314",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side, "sizes": list(sizes), "reason": reason},
        }
    )
