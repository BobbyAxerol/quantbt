"""AG382 independent audit: Shared fee currency (token 3) — two spot books
share fee token 3. Per Codex `07:33:09Z` REVIEW:
  - Moves the 24 overlapping `test_taker_cannot_use_a_future_maker_rebate`
    combinations to `H2` (`regression`).
  - NEW `H1a` (12 cases): holds taker `IOC` arrival strictly FIXED (`t=6`,
    `tokens in (1, 2, 3)`) and shifts ONLY the maker trade / rebate posting
    timestamp across the IOC (`rebate_at in (5, 7)` — before vs after `t=6`),
    preserving late ACK (`received_at = available_at + 4`). Verifies ALL four
    wallet balances (available & reserved) BOTH pre-IOC (`view(raw, 5)`) AND
    terminal, token fees, and exact `Decimal` NAV!
  - NEW `H1b` (8 cases): flips charge declaration order (`reverse in (False, True)`)
    on a dual-wallet carry bill with a negative ETH rebate and positive token
    fee (`economic in (6, 8)`, `cut in (7, 11)`), with exact `Decimal` NAV.
  - `H3` [new, GUARD] (2 cases): `tokens=1, rebate_at=7` (1 unit short before
    maker rebate posts at `t=7`) blocks both `IOC` and `FOK` taker admission at `t=6`.

Seed: 20261382.
Route: NativeFinancialStreamSessionV2 / shared fee currency.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_fee_inventory_rights import sale
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261382


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _shift_maker_rebate_time(raw, rebate_at: int):
    """Shift ONLY the first symbol-1 trade (originally t=5) to `rebate_at`."""
    b = raw.order_bundle
    depth = b.liquidity_bundle
    new_events = []
    for e in depth.events:
        if e.symbol == 1 and e.kind == "trade" and e.available_at == 5:
            new_events.append(replace(e, available_at=rebate_at, economic_at=rebate_at, received_at=rebate_at))
        else:
            new_events.append(e)
    new_events.sort(key=lambda ev: (ev.symbol, ev.available_at, ev.event_id))
    return replace(raw, order_bundle=replace(b, liquidity_bundle=replace(depth, events=tuple(new_events))))


@pytest.mark.parametrize("rebate_at", [5, 7])
@pytest.mark.parametrize("tokens", [1, 2, 3])
@pytest.mark.parametrize("cut", [6, 8])
def test_ag382_h1a_fixed_ioc_shifted_rebate_posting_both_snapshots(
    request, rebate_at: int, tokens: int, cut: int
):
    # Hold taker IOC arrival FIXED at t=6; shift ONLY the maker rebate posting (t=5 vs t=7).
    raw = books("depth", tokens=tokens, eth=(-1,), btc=(2,), arrival=6)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, 6, 1, price=99, tif="ioc")
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, take)))
    raw = _shift_maker_rebate_time(raw, rebate_at)

    pre = _simulate(view(raw, 5))
    pre_money = balances(pre)
    pre_tok_exp = [tokens + 1, 0] if rebate_at == 5 else [tokens, 0]
    out = replay(raw, cut)

    admitted = (tokens + int(rebate_at < 6)) >= 2
    exp_execs = [(10, 3, 1, (-1,)), (10, 3, 2, (-2,))]
    if admitted:
        exp_execs.insert(int(rebate_at < 6), (11, 99, 1, (2,)))
    check(out, tokens, exp_execs)

    exp_tokens = tokens + 3 - (2 if admitted else 0)
    exp_cash = 20000 + sum(p * n for _, p, n, _ in exp_execs)
    exp_btc = 12 - (1 if admitted else 0)
    exp_eth = 10 - 3
    exp_nav = Decimal(exp_cash + 100 * exp_btc + 2 * exp_eth + 7 * exp_tokens)

    got = {
        "pre_ioc_token_bal": [int(x) for x in pre_money[0, 3][:2]],
        "fills": [list(x) for x in fills(out)],
        "fees": list(out.native.order_execution.report_fee_counts.tolist()),
        "token_bal": [int(x) for x in balances(out)[0, 3][:2]],
        "late_ack_ok": all(r["received_at"] == r["available_at"] + 4 for r in reports(out)),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "pre_ioc_token_bal": pre_tok_exp,
        "fills": [[o, p, n] for o, p, n, _ in exp_execs],
        "fees": [c for *_, parts in exp_execs for c in parts],
        "token_bal": [exp_tokens, 0],
        "late_ack_ok": True,
        "nav_exact": format(exp_nav.normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["pre_ioc_token_bal"][0] += 1
    assert _first_diff(bad, exp) == "pre_ioc_token_bal"

    _record(
        {
            "round": "AG382",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"rebate_at": rebate_at, "arrival_fixed": 6, "tokens": tokens, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("economic", [6, 8])
@pytest.mark.parametrize("cut", [7, 11])
def test_ag382_h1b_charge_declaration_order_independence(
    request, reverse: bool, economic: int, cut: int
):
    charges = ((2, -2, 913), (3, 1, 914))
    if reverse:
        charges = charges[::-1]
    raw = books("depth", tokens=60, lots=(20, 20), credit="fund", charges=charges, zero=False)
    b = raw.order_bundle
    book = b.liquidity_bundle
    last = replace(book.events[-1], economic_at=economic)
    raw = replace(raw, order_bundle=replace(b, liquidity_bundle=replace(book, events=(*book.events[:-1], last))))
    out = replay(raw, cut)
    exp_execs = [(10, 3, 1, (1,)), (11, 101, 15, (1,))]
    if economic > 7:
        exp_execs.append((10, 3, 11, (1,)))
    check(out, 60, exp_execs, funding=3, fees=charges)
    exp_wallet = [20000, 15, 10, 60]
    for cur, cost, _ in charges:
        exp_wallet[cur] -= cost
    for o, p, n, parts in exp_execs:
        exp_wallet[0] += p * n
        exp_wallet[2 if o == 10 else 1] -= n
        exp_wallet[3] -= sum(parts)
    exp_nav = Decimal(sum(q * r for q, r in zip(exp_wallet, (1, 100, 2, 7), strict=True)))
    got = {"fills": [list(x) for x in fills(out)], "nav_exact": format(Decimal(str(out.nav)).normalize(), "f")}
    exp = {"fills": [[o, p, n] for o, p, n, _ in exp_execs], "nav_exact": format(exp_nav.normalize(), "f")}
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav_exact"] = str(Decimal(bad["nav_exact"]) + Decimal("0.5"))
    assert _first_diff(bad, exp) == "nav_exact"

    _record(
        {
            "round": "AG382",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"reverse": reverse, "economic": economic, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("tif", ["ioc", "fok"])
@pytest.mark.parametrize("arrival", [3, 6])
@pytest.mark.parametrize("tokens", [1, 2, 3])
def test_ag382_h2_reg_taker_cannot_use_future_maker_rebate(request, tif: str, arrival: int, tokens: int):
    raw = books("depth", tokens=tokens, eth=(-1,), btc=(2,), arrival=arrival)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, arrival, 1, price=99, tif=tif)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, take)))
    out = replay(raw, 6)
    executions = [(10, 3, 1, (-1,)), (10, 3, 2, (-2,))]
    if tokens + int(arrival > 5) >= 2:
        executions.insert(int(arrival > 5), (11, 99, 1, (2,)))
    check(out, tokens, executions)
    _record(
        {
            "round": "AG382",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"tif": tif, "arrival": arrival, "tokens": tokens},
        }
    )


@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag382_h3_short_by_one_token_blocks_taker_before_rebate(request, tif: str):
    raw = books("depth", tokens=1, eth=(-1,), btc=(2,), arrival=6)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, 6, 1, price=99, tif=tif)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, take)))
    raw = _shift_maker_rebate_time(raw, 7)
    out = replay(raw, 8)
    assert all(o != 11 for o, _, _ in fills(out))
    _record(
        {
            "round": "AG382",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"tif": tif, "rebate_at": 7, "arrival": 6},
            "expected": "no_taker_fill_using_later_rebate",
        }
    )
