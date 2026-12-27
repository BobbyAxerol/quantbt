"""AG487. Shared levels and separate funding liabilities by wallet."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_gtc_ladder import ladder, verify_book
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_partial_cancel import _order_state

SEED = 20261487


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _mid_funding_ladder(
    *,
    side: str,
    edit: str | None,
    bill: int,
    horizon: int = 40,
    lvl2_depth: int = 3,
    payment_at: int = 25,
):
    req = ladder(
        side=side,
        sizes=(2, 1),
        depth=4,
        improve=1,
        edit=edit,
        effect=23,
        prior=True,
        bill=bill,
        horizon=horizon,
    )
    body = req.financial
    book = body.order_bundle
    sign = -1 if side == "long" else 1
    quotes = [q for q in book.opportunities if q.liquidity_id != 93]
    if horizon >= 24:
        quotes.append(_quote(93, 24, sign, 1, 60 - sign * 2))
    if horizon >= 26:
        quotes.append(_quote(94, 26, sign, lvl2_depth, 60 - sign * 1))
    carry_events = []
    for ev in body.carry_bundle.events:
        if ev.event_id == 812:
            if horizon >= payment_at:
                carry_events.append(
                    replace(ev, economic_at=payment_at, available_at=payment_at, received_at=29)
                )
        else:
            carry_events.append(ev)
    return replace(
        req,
        financial=replace(
            body,
            order_bundle=replace(book, opportunities=tuple(quotes)),
            carry_bundle=CarryBundle(tuple(carry_events)),
        ),
    )


def _oracle_mid_funding(side: str, edit: str | None, bill: int):
    # Partial at t=22: 481 fills 1 lot at gain=1 (fee=100).
    # Level 1 at t=24 (gain=2, depth=1):
    #   reprice moves 481 to limit=gain 2 (behind 401), so 401 takes t=24 at gain=2.
    #   no edit keeps 481 ahead of 401, so 481 takes t=24 at gain=2.
    # Funding payment at t=25 (received_at=29): bill * 100 cents on owner 7.
    # Level 2 at t=26 (gain=1, depth=3):
    #   reprice: 481 has limit=gain 2 so CANNOT fill at gain=1; remains resting until cancel at 31.
    #   no edit: 401 fills 1 lot at gain=1.
    sign = -1 if side == "long" else 1
    leg = int(sign == 1)
    if edit == "reprice":
        trades = [(481, 22, 1, 1), (401, 24, 1, 2)]
    else:
        trades = [(481, 22, 1, 1), (481, 24, 1, 2), (401, 26, 1, 1)]
    bal = {0: 15800, 7: 9200 + 100 * bill}
    lots = {0: [10, -6], 7: [4, -2]}
    realized = {0: [0, 0], 7: [0, 0]}
    expected_fills = []
    for oid, at, n, gain in trades:
        owner = 7 if oid == 302 else 0
        price = 60 - sign * gain
        expected_fills.append((oid, at, at + 4, sign, n, price))
        entry = (100, 70 if owner else 110)[leg]
        pnl = (entry - price) * sign * n * 100
        realized[owner][leg] += pnl
        lots[owner][leg] += sign * n
        bal[owner] += pnl - 100
    fees = [100] * (4 + len(trades))
    nav = sum(bal.values()) + sum(
        100 * (-40 * lg - (10 if a else 50) * sh) for a, (lg, sh) in lots.items()
    )
    gross = 60 * sum(lg - sh for lg, sh in lots.values())
    return {
        "trades": trades,
        "fills": expected_fills,
        "balances": {a: [amt, 0] for a, amt in bal.items()},
        "positions": [
            (a, name, lots[a][i], realized[a][i])
            for a in (0, 7)
            for i, name in enumerate(("long", "short"))
        ],
        "fees": fees,
        "nav": nav / 100.0,
        "gross": float(gross),
        "mm": gross / 100.0,
        "shortfall": max(0, gross - nav) / 100.0,
        "funding_amount": bill * 100,
    }


def _extract_got(out):
    got_fills = [
        (
            int(r["order_id"]),
            int(r["economic_at"]),
            int(r["received_at"]),
            int(r["side"]),
            int(r["fill_delta_lots"]),
            int(r["fill_price_ticks"]),
        )
        for r in reports(out)
        if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    got_bal = {
        int(r["account"]): [int(r["available"]), int(r["reserved"])]
        for r in _rows(out, "account.terminal_balances")
    }
    got_pos = [
        (int(r["account"]), r["position_side"], int(r["lots"]), int(r["realized_native_count"]))
        for r in _rows(out, "account.terminal_positions")
    ]
    got_fees = [int(r["count"]) for r in _rows(out, "account.fees")]
    ent = [
        (int(r["entitlement_id"]), int(r["lots"]), int(r["requested_lots"]), bool(r["paid"]))
        for r in _rows(out, "carry.entitlements")
    ]
    pay = [
        (int(r["payment_id"]), int(r["entitlement"]), int(r["amount"]), int(r["revision"]))
        for r in _rows(out, "carry.funding_payments")
    ]
    pool = _pool(out)
    return {
        "fills": got_fills,
        "balances": got_bal,
        "positions": got_pos,
        "fees": got_fees,
        "entitlements": ent,
        "payments": pay,
        "nav": float(pool["nav"]),
        "gross": float(pool["gross_exposure"]),
        "mm": float(pool["maintenance_margin"]),
        "shortfall": float(pool["maintenance_shortfall"]),
    }


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("edit", ["reprice", None])
@pytest.mark.parametrize("bill", [-4, 2])
@pytest.mark.parametrize("cut", [24, 26])
def test_ag487_h1a_reprice_after_partial_and_funding_flip_between_levels(
    request, side: str, edit: str | None, bill: int, cut: int
):
    full = _mid_funding_ladder(side=side, edit=edit, bill=bill)
    prefix = _mid_funding_ladder(side=side, edit=edit, bill=bill, horizon=cut)
    out = run_hedge(full)
    got = _extract_got(out)
    exp = _oracle_mid_funding(side, edit, bill)
    assert got["fills"] == exp["fills"]
    assert got["balances"] == exp["balances"]
    assert got["positions"] == exp["positions"]
    assert got["fees"] == exp["fees"]
    assert [got["nav"], got["gross"], got["mm"], got["shortfall"]] == pytest.approx(
        [exp["nav"], exp["gross"], exp["mm"], exp["shortfall"]]
    )
    assert [(p[0], p[2]) for p in got["payments"]] == [(812, bill * 100)]
    exp_ent_lots = 4 if bill < 0 else -2
    assert [(e[0], e[1], e[2], e[3]) for e in got["entitlements"]] == [(811, exp_ent_lots, 97, True)]
    check_restore(out, full, prefix)
    _record(
        {
            "round": "AG487",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "edit": edit, "bill": bill, "cut": cut, "payment_at": 25},
            "clock": {"partial": 22, "edit_effect": 23, "lvl1": 24, "payment_at": 25, "lvl2": 26, "receipt_at": 29},
            "currency": "cents",
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("horizon", [22, 23, 25, 29])
def test_ag487_h1b_intermediate_reserves_future_invariance_and_mutation(
    request, horizon: int
):
    out_a = run_hedge(_mid_funding_ladder(side="long", edit="reprice", bill=-4, horizon=horizon, lvl2_depth=3))
    out_b = run_hedge(_mid_funding_ladder(side="long", edit="reprice", bill=-4, horizon=horizon, lvl2_depth=1))
    bal_a = {
        int(r["account"]): [int(r["available"]), int(r["reserved"])]
        for r in _rows(out_a, "account.terminal_balances")
    }
    bal_b = {
        int(r["account"]): [int(r["available"]), int(r["reserved"])]
        for r in _rows(out_b, "account.terminal_balances")
    }
    if horizon < 26:
        assert bal_a == bal_b
    # At t=22: 481 filled 1 lot (4000 realized loss - 100 fee = -4100), leaving 1 lot reserved (4000) + 401 reserved (4000)?
    # Actually verify exact long reserve per lot: 100-61=3900+100=4000 per lot.
    if horizon == 22:
        exp_bal = {0: [3800, 8000], 7: [9200, 0]}
    elif horizon == 23:
        # reprice 481 to limit=62 (100-62+1 fee = 3900), 401 still at 61 (4000).
        exp_bal = {0: [3900, 7900], 7: [9200, 0]}
    else:
        # t=24: 401 filled at 62 (-3800 - 100 = -3900), 481 stays reserved (3900);
        # t=25: owner 7 receives funding debit -400 (receipt stays 29).
        exp_bal = {0: [4000, 3900], 7: [8800, 0]}
    assert bal_a == exp_bal
    mutated = deepcopy(bal_a)
    mutated[0][1] += 1
    diff = _first_diff(mutated, exp_bal)
    assert diff and "0[1]" in diff
    _record(
        {
            "round": "AG487",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": "long", "edit": "reprice", "bill": -4, "horizon": horizon},
            "clock": {"horizon": horizon, "payment_at": 25, "receipt_at": 29},
            "currency": "cents",
            "got": {"balances": bal_a, "balances_lvl2_1": bal_b, "mutation_diff": diff},
            "exp": {"balances": exp_bal},
        }
    )


@pytest.mark.parametrize("side", ["long", "short"])
def test_ag487_h2_regression_partial_then_funding_before_receipt(request, side: str):
    full = ladder(side=side, sizes=(2, 1), edit="decrease", prior=True, bill=-4)
    prefix = ladder(side=side, sizes=(2, 1), edit="decrease", prior=True, bill=-4, horizon=24)
    out = run_hedge(full)
    verify_book(out, side, [(481, 22, 1, 1), (401, 24, 1, 1), (302, 24, 2, 1)], bill=-4)
    check_restore(out, full, prefix)
    got = _extract_got(out)
    exp = {
        "trades": [(481, 22, 1, 1), (401, 24, 1, 1), (302, 24, 2, 1)],
        "bill": -400,
    }
    _record(
        {
            "round": "AG487",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"side": side, "edit": "decrease", "bill": -4, "cut": 24},
            "clock": {"partial": 22, "payment_at": 23, "receipt_at": 29, "cut": 24},
            "currency": "cents",
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize(
    "side,sizes,reason",
    [
        ("long", (3, 1), "INSUFFICIENT_NATIVE_CURRENCY"),
        ("short", (4, 3), "pending reduce-only completion requires path-dependent sizing"),
    ],
)
def test_ag487_h3_guard_cannot_borrow_other_wallet_or_cross_zero(
    request, side: str, sizes, reason: str
):
    out = run_hedge(ladder(side=side, sizes=sizes, depth=8))
    matched = [r["reason"] for r in reports(out) if r["order_id"] == 401 and r["reason"] == reason]
    assert matched, reports(out)
    verify_book(out, side, [(481, 24, sizes[0], 1)])
    _record(
        {
            "round": "AG487",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"side": side, "sizes": list(sizes)},
            "clock": {"depth_at": 24},
            "currency": "cents",
            "got": {"order_401_state": list(_order_state(out, 401)[:3]), "matched_reasons": matched},
            "exp": {"reason": reason},
        }
    )
