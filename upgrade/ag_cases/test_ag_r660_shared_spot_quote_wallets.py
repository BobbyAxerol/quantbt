"""AG660 independent audit: Shared spot quote wallets — holding total gross
assets fixed while swapping one held unit for a due payable, competing amend
UP then amend DOWN against a peer order, exact refunds/fees, warm==cold replay,
and future-only invariance.

Source fixture: `test_shared_spot_quote_wallets.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `route in ("quote", "depth")` x
    `pair in ((6, 0), (5, 1), (6, 1))` (`senior, debt`) x `cut in (5, 9)`.
    Swapping 1 held unit `(6, 0)` -> 1 due payable `(5, 1)` keeps gross cash
    fixed (`8 + 2 = 10`) while lowering spendable NAV by `100`!
  - H1b [new, ENGINE] (8 cases): `route in ("quote", "depth")` x
    `edit_mode in ("up_then_down", "up_only")` x `cut in (6, 9)` where order 12
    amends UP (`4 -> 5`) at `t=6` (resetting queue priority behind peer 13 at
    `t=4`, which holds its original `4`-lot reserve cap), then optionally amends
    DOWN (`5 -> 3`) at `t=7`. With `debt=1` (`5` free after `t=5` fill of `2`),
    peer 13 fills `4` at `t=9` and order 12 fills the remaining `1` at `t=11`.
    Checks exact hold/refund deltas, fees, and queue-priority reset!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`route in ("quote", "depth")`):
    alter `t=11` event strictly after `t=7` (prove requests differ), verify
    `view(raw, 7)` balances and fills are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `effective_edit_meets_liability_at_one_clock`
    (`route in ("depth", "quote"), edit="shrink", kind="accrue_payable"`).
  - H3 [new, GUARD] (2 cases): Reserve bound `0 <= reserved <= cash[1] - loan - debt`
    + `_first_diff` negative mutation check.

Seed: 20261660.
Route: _simulate + replay (shared spot quote wallets).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_spot_quote_wallets import assert_book, wallet
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261660


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG660",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("route", ("quote", "depth"))
@pytest.mark.parametrize("senior,debt", ((6, 0), (5, 1), (6, 1)))
@pytest.mark.parametrize("cut", (5, 9))
def test_ag660_h1a_swap_hold_unit_for_due_payable(route, senior, debt, cut):
    raw = wallet(route, senior=senior, debt=debt, loan=2, charge=1)
    out = replay(raw, cut)
    # 8 owned units, order 12 takes 2 at t=5 leaving (senior-2) resting.
    # Order 13 (junior=8) gets admitted for min(8, 8 - senior - debt).
    peer_lots = 8 - senior - debt
    expected = [(12, 101, 2), (13, 103, peer_lots), (12, 101, senior - 2)]
    assert_book(out, expected, 2, debt, 1)
    expected_nav = 20000 + 1000 + sum((101 if o == 12 else 103) * q - (1 if o == 12 else 2) for o, _, q in expected)
    expected_nav += 100 * (8 - sum(q for _, _, q in expected) - debt)
    assert int(out.nav) == expected_nav
    _emit({"test_id": f"H1a/{route}/s={senior}/d={debt}/cut={cut}", "hypothesis": "H1a", "nav": int(out.nav)})


@pytest.mark.parametrize("route", ("quote", "depth"))
@pytest.mark.parametrize("edit_mode", ("up_then_down", "up_only"))
@pytest.mark.parametrize("cut", (6, 9))
def test_ag660_h1b_amend_up_then_down_competes_with_peer(route, edit_mode, cut):
    raw = wallet(route, edit="keep", senior=4, junior=8, debt=1, loan=2, charge=1)
    b = raw.order_bundle
    cmds = list(b.scheduled_commands)
    # Order 12 fills 2 at t=5 (leaves 2 working). Amend UP at t=6 to 5 total (3 working).
    # Then (if up_then_down) amend DOWN at t=7 to 3 total (1 working)!
    amend_up = place(14, 6, action="amend", order_id=12, revision_id=2,
                     demand_unit="lots", demand_count=5, price_ticks=101)
    cmds.append(amend_up)
    if edit_mode == "up_then_down":
        amend_dn = place(15, 7, action="amend", order_id=12, revision_id=3,
                         demand_unit="lots", demand_count=3, price_ticks=101)
        cmds.append(amend_dn)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=tuple(cmds)))
    out = replay(raw, cut)
    # Total owned 8, debt 1 -> 7 sellable total; 2 already sold at t=5 (5 left).
    # Amending UP at t=6 (4 -> 5) resets order 12's queue priority behind peer 13
    # (arrived t=4, capped at its original 4-lot claim), so 13 fills 4 at t=9 and
    # 12 fills the remaining 1 at t=11 under both up_only and up_then_down.
    peer = 4
    left = 1
    expected = [(12, 101, 2), (13, 103, peer), (12, 101, left)]
    assert_book(out, expected, 2, 1, 1)
    _emit({"test_id": f"H1b/{route}/{edit_mode}/cut={cut}", "hypothesis": "H1b", "left": left, "peer": peer})


@pytest.mark.parametrize("route", ("quote", "depth"))
def test_ag660_h1c_future_only_invariance(route):
    ra = wallet(route, edit="shrink", debt=1, loan=2, charge=1)
    rb = wallet(route, edit="shrink", debt=1, loan=2, charge=1)
    b = rb.order_bundle
    if route == "quote":
        opps = tuple(replace(q, price_ticks=200) if q.available_at > 7 else q for q in b.opportunities)
        rb = replace(rb, order_bundle=replace(b, opportunities=opps))
    else:
        evts = tuple(replace(e, price_ticks=200) if e.available_at > 7 else e for e in b.liquidity_bundle.events)
        rb = replace(rb, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=evts)))
    assert ra.order_bundle != rb.order_bundle
    oa = _simulate(view(ra, 7))
    ob = _simulate(view(rb, 7))
    assert balances(oa) == balances(ob)
    assert fills(oa) == fills(ob)
    _emit({"test_id": f"H1c/{route}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("route", ("depth", "quote"))
def test_ag660_h2_upstream_regression_shrink_payable(route):
    out = replay(wallet(route, "shrink", kind="accrue_payable", charge=1), 7)
    assert_book(out, [(12, 101, 2), (13, 103, 4), (12, 101, 1)], 2, 1, 1, kind="accrue_payable")
    _emit({"test_id": f"H2/{route}/shrink_payable", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("reserve_bound", "mutation_guard"))
def test_ag660_h3_reserve_bound_and_mutation_guard(case):
    if case == "reserve_bound":
        out = _simulate(view(wallet("depth", debt=1, loan=2, charge=1), 7))
        avail, resv, locked, prin, intr, recv, pay = balances(out)[0, 1]
        assert 0 <= resv <= (avail + resv) - prin - pay - intr
    else:
        exp = {"peer_lots": 4, "left": 1}
        mut = deepcopy(exp)
        mut["peer_lots"] = 5
        assert _first_diff(mut, exp) == "root.peer_lots"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
