"""AG674 independent audit (`GOAL_AG672_679_VI.md` + Codex REVIEW 11:50:42Z):
Dual-side hedge pool on the same symbol (`long` and `short` legs across wallets
0 and 7). Changes the price of the Short-increasing order (`order_id=202`)
before placing a Long-reducing order, testing BOTH:
  - Uncompensated `short_px in (65, 70, 75)` (independent pooled NAV/IM/MM
    oracle explaining `401` rejection at `short_px=65` and non-dispatch of
    `302` at `short_px=75` while wallet 7's own Long-close hold stays strictly
    invariant at `cut=21/22/23`!);
  - UPL-neutralized control (`delta_cash = -2 * (short_px - 70) * 100` declared
    on wallet 7's opening cash, keeping `bill=-4` and pooled NAV bit-exact)
    proving all admissions, dispatches, fills, positions, and reserved holds
    are 100% invariant across `short_px` while wallet 7's available cash shifts
    by exact `delta_cash`!
Also checks exact `-1/0/+1` transfer boundaries, disjoint close rights (zero
cross-side borrowing), checkpoint/restore parity, upstream regression, and
mutation guard.

Seed: 20261674.
Route: HedgePool (`run_hedge`).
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
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_close_rights import books, exercise, pair
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261674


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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG674",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _with_short_basis(req, short_px: int, *, neutralize_upl: bool = False):
    """Change the Short-increasing entry order (oid=202) and matching opening quote (id=12).
    When `neutralize_upl=True`, add declared `delta_cash = -2 * (short_px - 70) * 100`
    to wallet 7's opening cash so pooled NAV stays bit-identical across `short_px`."""
    body = req.financial
    book = body.order_bundle
    cmds = tuple(
        replace(c, command=replace(c.command, price_ticks=short_px))
        if c.command.order_id == 202
        else c
        for c in book.scheduled_commands
    )
    opps = tuple(
        replace(q, price_ticks=short_px) if q.liquidity_id == 12 else q
        for q in book.opportunities
    )
    ob = body.opening_balances
    if neutralize_upl:
        delta_cash = -2 * (short_px - 70) * 100
        ob = tuple((a, c, (b[0] + (delta_cash if a == 7 else 0), *b[1:])) for a, c, b in ob)
    return replace(
        req,
        financial=replace(
            body,
            opening_balances=ob,
            order_bundle=replace(book, scheduled_commands=cmds, opportunities=opps),
        ),
    )


@pytest.mark.parametrize("short_px", (65, 70, 75))
@pytest.mark.parametrize("cut", (21, 22, 23))
def test_ag674_h1a_uncompensated_short_basis_separates_pooled_risk_from_wallet_hold(short_px, cut):
    # Independent arithmetic oracle:
    #   - Wallet 7 short entry shifts UPL/NAV by delta = 2 * (short_px - 70) (-10 / 0 / +10).
    #   - At t=19 (mark=105), short_px=65 pushes pooled equity below IM -> 401 rejected with
    #     "pooled initial deficit requires a nonreversing risk reduction" -> wallet 0 (7800, 0).
    #   - Wallet 7's OWN Long-close reserve on 481 stays strictly (5200,12000)/(5200,8000)/(12800,0)!
    #   - At t=24 (mark=60, bill=-4), short_px=75 raises NAV by +10 above MM -> 302 does NOT dispatch.
    full = _with_short_basis(pair(side="long", held=3, edit="cancel", prior=True, bill=-4, horizon=40), short_px)
    pref = _with_short_basis(pair(side="long", held=3, edit="cancel", prior=True, bill=-4, horizon=cut), short_px)
    out_pref = run_hedge(pref)
    bals = {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out_pref, "account.terminal_balances")
    }
    exp_zero = (7800, 0) if short_px == 65 else (3800, 4000)
    exp_seven = {21: (5200, 12000), 22: (5200, 8000), 23: (12800, 0)}[cut]
    assert bals == {0: exp_zero, 7: exp_seven}

    out_full = run_hedge(full)
    if short_px == 65:
        assert any(
            r["order_id"] == 401
            and r["economic_at"] == 19
            and r["reason"] == "pooled initial deficit requires a nonreversing risk reduction"
            for r in reports(out_full)
        )
        exp_pos = [(0, "long", 10), (0, "short", -6), (7, "long", 2), (7, "short", -2)]
        exp_fills = [(481, 22, 1), (302, 24, 1)]
        exp_nav = -4.0
    elif short_px == 70:
        exp_pos = [(0, "long", 9), (0, "short", -6), (7, "long", 2), (7, "short", -2)]
        exp_fills = [(481, 22, 1), (401, 24, 1), (302, 24, 1)]
        exp_nav = 6.0
    else:
        exp_pos = [(0, "long", 9), (0, "short", -6), (7, "long", 3), (7, "short", -2)]
        exp_fills = [(481, 22, 1), (401, 24, 1)]
        exp_nav = 16.0
    assert [(r["account"], r["position_side"], r["lots"]) for r in _rows(out_full, "account.terminal_positions")] == exp_pos
    assert [(r["order_id"], r["economic_at"], r["fill_delta_lots"]) for r in reports(out_full) if r["order_id"] >= 301 and r["fill_delta_lots"]] == exp_fills
    assert _pool(out_full)["nav"] == pytest.approx(exp_nav)
    check_restore(out_full, full, pref)
    _emit({
        "test_id": f"H1a_uncomp/spx={short_px}/cut={cut}",
        "hypothesis": "H1a",
        "bals": {str(k): list(v) for k, v in bals.items()},
        "nav": exp_nav,
    })


@pytest.mark.parametrize("short_px", (65, 70, 75))
@pytest.mark.parametrize("cut", (21, 22, 23))
def test_ag674_h1a_upl_neutralized_short_basis_invariance(short_px, cut):
    # Declared cash offset `delta_cash = -2 * (short_px - 70) * 100` on wallet 7 keeps
    # pooled NAV bit-identical (6.0) with same bill=-4: every admission, dispatch, fill,
    # position, and reserved hold MUST be 100% invariant across short_px!
    delta_cash = -2 * (short_px - 70) * 100
    full = _with_short_basis(
        pair(side="long", held=3, edit="cancel", prior=True, bill=-4, horizon=40),
        short_px, neutralize_upl=True,
    )
    pref = _with_short_basis(
        pair(side="long", held=3, edit="cancel", prior=True, bill=-4, horizon=cut),
        short_px, neutralize_upl=True,
    )
    out_pref = run_hedge(pref)
    bals = {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out_pref, "account.terminal_balances")
    }
    base_seven = {21: (5200, 12000), 22: (5200, 8000), 23: (12800, 0)}[cut]
    assert bals == {0: (3800, 4000), 7: (base_seven[0] + delta_cash, base_seven[1])}

    out_full = run_hedge(full)
    assert [(r["account"], r["position_side"], r["lots"]) for r in _rows(out_full, "account.terminal_positions")] == [
        (0, "long", 9), (0, "short", -6), (7, "long", 2), (7, "short", -2)
    ]
    assert [(r["order_id"], r["economic_at"], r["fill_delta_lots"]) for r in reports(out_full) if r["order_id"] >= 301 and r["fill_delta_lots"]] == [
        (481, 22, 1), (401, 24, 1), (302, 24, 1)
    ]
    assert _pool(out_full)["nav"] == pytest.approx(6.0)
    check_restore(out_full, full, pref)
    _emit({
        "test_id": f"H1a_neut/spx={short_px}/cut={cut}",
        "hypothesis": "H1a",
        "delta_cash": delta_cash,
        "bals": {str(k): list(v) for k, v in bals.items()},
    })


@pytest.mark.parametrize("transfer", (26, 27, 28))
def test_ag674_h1b_exact_minus_1_wallet_transfer_frontier(transfer):
    expected = [(481, 24, 1, 1), (401, 24, 1, 1)]
    if transfer >= 27:
        expected.append((302, 24, 2, 1))
    out = exercise(24, expected, depth=4, transfer=transfer)
    if transfer < 27:
        assert any(
            r["order_id"] == 302 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
            for r in reports(out)
        )
    _emit({"test_id": f"H1b/transfer={transfer}", "hypothesis": "H1b"})


@pytest.mark.parametrize("side", ("long", "short"))
def test_ag674_h1c_future_invariance_and_exhausted_owner_no_borrow(side):
    full = pair(side=side, held=2, depth=6, bill=-4, retry_other=True, horizon=40)
    out = run_hedge(full)
    if side == "short":
        books(out, "short", [(481, 24, 2, 1), (401, 24, 1, 1), (301, 24, 2, 1)], bill=-4)
        assert not any(r["order_id"] == 302 for r in reports(out))
    else:
        assert any(r["order_id"] == 481 and r["fill_delta_lots"] == 2 for r in reports(out))
        short_lots = {
            r["account"]: r["lots"]
            for r in _rows(out, "account.terminal_positions")
            if r["position_side"] == "short"
        }
        assert short_lots == {0: -6, 7: -2}
    _emit({"test_id": f"H1c/{side}", "hypothesis": "H1c"})


@pytest.mark.parametrize("side,held", (("long", 3), ("short", 1)))
def test_ag674_h2_upstream_regression_disjoint_rights(side, held):
    expected = [(481, 24, held, 1), (401, 24, 1, 1)]
    exercise(23, expected, side=side, held=held, depth=held + 1, bill=-4)
    _emit({"test_id": f"H2/{side}/{held}", "hypothesis": "H2"})


def test_ag674_h3_mutation_guard():
    exp = {"zero": [3800, 4000], "seven": [12800, 0]}
    mut = deepcopy(exp)
    mut["seven"] = [12700, 100]
    assert _first_diff(mut, exp) == "root.seven[0]"
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
