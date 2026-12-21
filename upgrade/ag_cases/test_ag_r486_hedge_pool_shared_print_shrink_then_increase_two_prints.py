"""AG486. Queue priority across amend, partial prints and pending rejects."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_pool_close_rights import run_hedge
from tests.q12116.test_hedge_pool_gtc_ladder import edit_order
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_shared_print import shared
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261486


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
        keys = sorted(set(a) | set(b))
        for k in keys:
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


def _amend_rev(cmd_id: int, at: int, target: int, rev: int, total: int):
    cmd = OrderExecutionCommand(
        command_id=cmd_id,
        action="amend",
        order_id=target,
        revision_id=rev,
        demand_unit="lots",
        demand_count=total,
        price_ticks=None,
    )
    return OrderExecutionScheduledCommand(
        command=cmd,
        event_id=10000 + cmd_id,
        source_id=20000 + cmd_id,
        source_sequence=0,
        economic_at=at,
        available_at=at,
        received_at=at,
    )


def _chained_req(
    *,
    first: int,
    inc_effect: int,
    prints,
    ahead: int,
    horizon: int = 40,
    inc_total: int = 3,
    sizes=None,
    maker: int = 25,
    shrink_effect: int = 24,
):
    if sizes is None:
        sizes = (3, 2) if first == 401 else (2, 3)
    req = shared(
        first=first,
        sizes=sizes,
        maker=maker,
        edit=None,
        prints=prints,
        horizon=horizon,
        ahead=ahead,
    )
    book = req.financial.order_bundle
    cmds = list(book.scheduled_commands)
    if horizon >= shrink_effect - 2:
        cmds.append(edit_order(551, shrink_effect - 2, first, 2, None))
    if horizon >= inc_effect - 2:
        cmds.append(_amend_rev(552, inc_effect - 2, first, 3, inc_total))
    new_book = replace(book, scheduled_commands=tuple(cmds))
    return replace(req, financial=replace(req.financial, order_bundle=new_book))


def _oracle_ledger(first: int, maker_fills, maker: int = 25):
    fills = [(first, 22, 26, 1, 61, 1)] + [
        (oid, at, at + 4, n, 61, 0) for oid, at, n in maker_fills
    ]
    fees = [100] * 5 + [maker] * len(maker_fills)
    cash = {0: 12300, 7: 12300}
    sold = {0: 0, 7: 0}
    for oid, _, _, n, _, role in fills:
        owner = 0 if oid == 401 else 7
        sold[owner] += n
        cash[owner] -= 3900 * n + (100 if role == 1 else maker)
    positions = [
        (0, 10 - sold[0], -3900 * sold[0]),
        (0, -6, 0),
        (7, 4 - sold[7], -3900 * sold[7]),
        (7, -2, 0),
    ]
    total_sold = sum(sold.values())
    gross = 60 * (22 - total_sold)
    nav_cents = 600 + 100 * total_sold - 100 - maker * len(maker_fills)
    mm_cents = gross
    shortfall_cents = max(0, mm_cents - nav_cents)
    return {
        "fills": fills,
        "fees": fees,
        "balances": {owner: [amt, 0] for owner, amt in cash.items()},
        "positions": positions,
        "nav": nav_cents / 100.0,
        "gross": float(gross),
        "mm": mm_cents / 100.0,
        "shortfall": shortfall_cents / 100.0,
        "queue_granted": total_sold - 1,
    }


def _extract_got(out):
    rows = reports(out)
    got_fills = [
        (
            int(r["order_id"]),
            int(r["economic_at"]),
            int(r["received_at"]),
            int(r["fill_delta_lots"]),
            int(r["fill_price_ticks"]),
            int(r["liquidity_role"]),
        )
        for r in rows
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    got_fees = [int(r["count"]) for r in _rows(out, "account.fees")]
    got_bal = {int(k): list(v) for k, v in balances(out).items()}
    got_pos = [
        (int(r["account"]), int(r["lots"]), int(r["realized_native_count"]))
        for r in _rows(out, "account.terminal_positions")
    ]
    pool = _pool(out)
    book = out.native.order_execution.liquidity
    got_reasons = [
        (int(r["order_id"]), int(r["economic_at"]), int(r["report_kind"]), r["reason"])
        for r in rows
        if r["order_id"] in (401, 481) and r["reason"]
    ]
    return {
        "fills": got_fills,
        "fees": got_fees,
        "balances": got_bal,
        "positions": got_pos,
        "nav": float(pool["nav"]),
        "gross": float(pool["gross_exposure"]),
        "mm": float(pool["maintenance_margin"]),
        "shortfall": float(pool["maintenance_shortfall"]),
        "queue_granted": int(book.queue_counters[2]),
        "reasons": got_reasons,
        "report_ids_order": [
            (int(r["report_id"]), int(r["order_id"]), int(r["report_kind"]), int(r["economic_at"]))
            for r in rows
            if r["order_id"] in (401, 481)
        ],
    }


def _check_ledger(got, exp):
    assert got["fills"] == exp["fills"]
    assert got["fees"] == exp["fees"]
    assert got["balances"] == exp["balances"]
    assert got["positions"] == exp["positions"]
    assert got["queue_granted"] == exp["queue_granted"]
    assert [got["nav"], got["gross"], got["mm"], got["shortfall"]] == pytest.approx(
        [exp["nav"], exp["gross"], exp["mm"], exp["shortfall"]]
    )


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("inc_effect", [25, 26, 27])
@pytest.mark.parametrize("cut", [24, 28])
def test_ag486_h1a_shrink_then_increase_across_two_prints(
    request, first: int, inc_effect: int, cut: int
):
    other = 882 - first
    prints = ((26, 4), (29, 2))
    if inc_effect == 25:
        # inc_submit = 23 < shrink_effect (24) -> rejected ORDER_ACTION_ALREADY_PENDING;
        # first keeps shrunk working=1 ahead of other on print 1.
        maker_fills = [(first, 26, 1), (other, 26, 2)]
    elif inc_effect == 26:
        # inc_submit = 24 == shrink_effect -> accepted; loses print 1, fills working=2 on print 2.
        maker_fills = [(other, 26, 2), (first, 29, 2)]
    else:
        # inc_submit = 25 > shrink_effect, but first already filled shrunk working=1 on print 1
        # -> Terminal at t=26 -> rejected ORDER_NOT_WORKING at t=27.
        maker_fills = [(first, 26, 1), (other, 26, 2)]

    full = _chained_req(first=first, inc_effect=inc_effect, prints=prints, ahead=1)
    prefix = _chained_req(first=first, inc_effect=inc_effect, prints=prints, ahead=1, horizon=cut)
    out = run_hedge(full)
    got = _extract_got(out)
    exp = _oracle_ledger(first, maker_fills)
    _check_ledger(got, exp)
    check_restore(out, full, prefix)
    if inc_effect == 25:
        assert any(r[0] == first and r[1] == 25 and r[3] == "ORDER_ACTION_ALREADY_PENDING" for r in got["reasons"]), got["reasons"]
    elif inc_effect == 27:
        assert any(r[0] == first and r[1] == 27 and r[3] == "ORDER_ALREADY_TERMINAL" for r in got["reasons"]), got["reasons"]
    _record(
        {
            "round": "AG486",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"first": first, "inc_effect": inc_effect, "cut": cut, "ahead": 1, "prints": list(prints)},
            "clock": {"shrink_effect": 24, "inc_effect": inc_effect, "prints": [26, 29], "cut": cut},
            "currency": "cents",
            "got": {k: got[k] for k in ("fills", "fees", "balances", "positions", "nav", "mm", "shortfall", "queue_granted", "reasons")},
            "exp": exp,
        }
    )


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("inc_effect", [25, 27, 29, 30])
def test_ag486_h1b_print1_drains_ahead_only_then_increase_vs_print2(
    request, first: int, inc_effect: int
):
    other = 882 - first
    prints = ((26, 2), (29, 4))
    if inc_effect == 25:
        # inc_submit = 23 < shrink_effect (24) -> ORDER_ACTION_ALREADY_PENDING; keeps working=1 ahead.
        maker_fills = [(first, 29, 1), (other, 29, 2)]
        exp_ext_removed = 2
    elif inc_effect == 27:
        # inc_submit = 25 > shrink_effect. Print 1 (26, 2) drained ahead=2 -> 0,
        # and with no new L2 snapshot after t=23, book.displayed_lots is still 2.
        # Per queue.rs:148-156, re-resting `first` after print 1 conservatively
        # appends 2 external lots behind `other` and ahead of `first`, so print 2
        # (29, 4) fills `other(2)` + `external(2)` and grants 0 to `first`.
        maker_fills = [(other, 29, 2)]
        exp_ext_removed = 4
    elif inc_effect == 29:
        maker_fills = [(other, 29, 2)]
        exp_ext_removed = 2
    else:
        maker_fills = [(first, 29, 1), (other, 29, 2)]
        exp_ext_removed = 2

    full = _chained_req(first=first, inc_effect=inc_effect, prints=prints, ahead=2)
    prefix = _chained_req(first=first, inc_effect=inc_effect, prints=prints, ahead=2, horizon=27)
    out = run_hedge(full)
    got = _extract_got(out)
    exp = _oracle_ledger(first, maker_fills)
    _check_ledger(got, exp)
    got_ext_removed = int(out.native.order_execution.liquidity.queue_counters[3])
    assert got_ext_removed == exp_ext_removed
    check_restore(out, full, prefix)
    if inc_effect == 25:
        assert any(r[0] == first and r[1] == 25 and r[3] == "ORDER_ACTION_ALREADY_PENDING" for r in got["reasons"]), got["reasons"]
    elif inc_effect == 30:
        assert any(r[0] == first and r[1] == 30 and r[3] == "ORDER_ALREADY_TERMINAL" for r in got["reasons"]), got["reasons"]
    _record(
        {
            "round": "AG486",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"first": first, "inc_effect": inc_effect, "cut": 27, "ahead": 2, "prints": list(prints)},
            "clock": {"shrink_effect": 24, "inc_effect": inc_effect, "prints": [26, 29], "cut": 27},
            "currency": "cents",
            "got": {k: got[k] for k in ("fills", "fees", "balances", "positions", "nav", "mm", "shortfall", "queue_granted", "reasons")},
            "exp": exp,
        }
    )


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("horizon", [24, 27])
def test_ag486_h1c_intermediate_holds_future_invariance_and_mutation(
    request, first: int, horizon: int
):
    owner = 0 if first == 401 else 7
    prints_a = ((26, 2), (29, 4))
    prints_b = ((26, 2), (29, 9))
    out_a = run_hedge(_chained_req(first=first, inc_effect=27, prints=prints_a, ahead=2, horizon=horizon))
    out_b = run_hedge(_chained_req(first=first, inc_effect=27, prints=prints_b, ahead=2, horizon=horizon))
    bal_a = {int(k): list(v) for k, v in balances(out_a).items()}
    bal_b = {int(k): list(v) for k, v in balances(out_b).items()}
    assert bal_a == bal_b
    # At t=24: first filled 1 taker (4000) and shrunk working=1 (held=3925) -> free=4375;
    # other (2 lots resting taker-capable) holds 2 * 4000 = 8000 -> free=4300.
    # At t=27: first increased back to working=2 (held=2 * 4000 = 8000) -> free=300;
    # other holds 8000 -> free=4300.
    exp_first_held = 3925 if horizon == 24 else 8000
    exp_bal = {
        owner: [12300 - 4000 - exp_first_held, exp_first_held],
        7 - owner: [12300 - 8000, 8000],
    }
    assert bal_a == exp_bal
    mutated = deepcopy(bal_a)
    mutated[owner][1] += 1
    diff = _first_diff(mutated, exp_bal)
    assert diff and f"{owner}[1]" in diff
    _record(
        {
            "round": "AG486",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"first": first, "horizon": horizon, "inc_effect": 27, "future_print2": [4, 9]},
            "clock": {"horizon": horizon},
            "currency": "cents",
            "got": {"balances": bal_a, "balances_future_mutated": bal_b, "mutation_diff": diff},
            "exp": {"balances": exp_bal},
        }
    )


@pytest.mark.parametrize("first", [401, 481])
def test_ag486_h2_regression_baseline_two_prints(request, first: int):
    other = 882 - first
    prints = ((25, 2), (26, 3))
    full = shared(first=first, prints=prints, horizon=40)
    prefix = shared(first=first, prints=prints, horizon=25)
    out = run_hedge(full)
    got = _extract_got(out)
    exp = _oracle_ledger(first, [(first, 25, 1), (first, 26, 1), (other, 26, 2)])
    _check_ledger(got, exp)
    check_restore(out, full, prefix)
    _record(
        {
            "round": "AG486",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"first": first, "prints": list(prints), "cut": 25},
            "clock": {"prints": [25, 26], "cut": 25},
            "currency": "cents",
            "got": {k: got[k] for k in ("fills", "fees", "balances", "positions", "nav", "mm", "shortfall", "queue_granted")},
            "exp": exp,
        }
    )


@pytest.mark.parametrize("first", [401, 481])
def test_ag486_h3_guard_oversized_increase_preserves_shrunk_order(request, first: int):
    other = 882 - first
    prints = ((26, 4), (29, 2))
    out = run_hedge(
        _chained_req(first=first, inc_effect=26, inc_total=4, prints=prints, ahead=1)
    )
    got = _extract_got(out)
    exp = _oracle_ledger(first, [(first, 26, 1), (other, 26, 2)])
    _check_ledger(got, exp)
    matched = [r for r in got["reasons"] if r[0] == first and r[1] == 26 and r[3] == "INSUFFICIENT_NATIVE_CURRENCY"]
    assert matched, got["reasons"]
    _record(
        {
            "round": "AG486",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"first": first, "inc_total": 4, "inc_effect": 26},
            "clock": {"inc_effect": 26},
            "currency": "cents",
            "got": {"fills": got["fills"], "balances": got["balances"], "reasons": matched},
            "exp": {"fills": exp["fills"], "balances": exp["balances"], "reason": "INSUFFICIENT_NATIVE_CURRENCY"},
        }
    )
