"""AG287 independent audit: Late print whose economic_at precedes reserve release
(t=8) arriving at t=8 vs splitting into TWO prints straddling release (print #1
economic_at=7/avail=8, print #2 economic_at=9/avail=9), with and without cancel,
and maker fee in (0, 1). Independent per-order, per-fill, per-wallet oracle.

Hypotheses:
  - H1 [ENGINE] (new, 32 cases): style in ('miss','fok','ioc','full'),
    print_mode in ('single_late','split_across_release'), edit in (None,'cancel'),
    fee in (0, 1).
    * Measures exact consumed lots per order (#12, #14, #15), per-fill maker fee,
      economic_at & received_at (== economic_at + 4), per-wallet balances, NAV,
      and cold restore at cut=8.
    * Negative single-field mutations on real `got` against independent `exp`:
      swap owner (#12 <-> #14), tamper fees, tamper wallet.
  - H2 [ENGINE] (regression, 4 cases): base-fee split-fill debit parity.
  - H3 [GUARD] (new, 1 case): trade with economic_at > available_at raises ValueError.

Seed: 20261287.
Route: native Q121 spot depth reserve frontier (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_fee_inventory_rights import trade
from tests.q12116.test_late_print_reserve_frontier import check, frontier, oracle
from tests.q12116.test_reserve_release_priority import wallet
from tests.q12116.test_same_tick_reserve_competition import replay

SEED = 20261287


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _build(style: str, print_mode: str, edit, fee: int):
    raw = frontier(style, 7, at=8, clock=7, fee=fee, edit=edit)
    if print_mode == "single_late":
        return raw
    b = raw.order_bundle
    first, other, _p1, p12, p13 = b.liquidity_bundle.events
    # Split total 7 lots into print#1 (4 lots, econ=7, avail=8 BEFORE release) + print#2 (3 lots, econ=9, avail=9 AFTER release)
    # Use fresh trade(i, ...) so event_id, source_sequence, previous_sequence, and trade_id chain cleanly 1->2->3->4->5.
    p1a = replace(trade(2, 8, 1, 4), economic_at=7)
    p1b = replace(trade(3, 9, 1, 3), economic_at=9)
    p12b = trade(4, 12, 1, 1)
    p13b = trade(5, 13, 1, 15)
    cmds = list(b.scheduled_commands)
    return replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=(first, other, p1a, p1b, p12b, p13b)),
        ),
    )


def _exp_split(style: str, edit):
    took = {"miss": 0, "fok": 0, "ioc": 1, "full": 2}[style]
    stock = 8 - took
    # Print #1 (t=8, lots=4 -> 1 external + 3 to #12)
    rows = [(8, 12, 3)]
    if took:
        rows.append((8, 15, took))
    left = stock - 3
    # Print #2 (t=9, lots=3 -> 0 external, up to 3 to #12; remainder to #14)
    g12_9 = min(3, left)
    g14_9 = min(3 - g12_9, 2)
    if g12_9:
        rows.append((9, 12, g12_9))
    if g14_9:
        rows.append((9, 14, g14_9))
    left -= g12_9
    rival = 2 - g14_9
    # If cancel at t=10 arrives on #12, #12 cannot fill at t=12/t=13
    if edit == "cancel":
        if rival:
            rows.append((12, 14, min(1, rival)))
            rival -= min(1, rival)
        if rival:
            rows.append((13, 14, rival))
    else:
        g12_12 = min(1, left)
        if g12_12:
            rows.append((12, 12, g12_12))
            left -= g12_12
        elif rival:
            rows.append((12, 14, 1))
            rival -= 1
        if left:
            rows.append((13, 12, left))
        if rival:
            rows.append((13, 14, rival))
    return rows


def _extract(out) -> dict:
    return {
        "fills": fills(out),
        "times": [int(r["economic_at"]) for r in reports(out) if r["report_kind"] == 3],
        "fees": out.native.order_execution.report_fee_counts.tolist(),
        "w0_cash": wallet(out, 0, 0),
        "w1_cash": wallet(out, 1, 0),
    }


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "times", "fees", "w0_cash", "w1_cash"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("style", ["miss", "fok", "ioc", "full"])
@pytest.mark.parametrize("print_mode", ["single_late", "split_across_release"])
@pytest.mark.parametrize("edit", [None, "cancel"])
@pytest.mark.parametrize("fee", [0, 1])
def test_ag287_h1_late_print_single_vs_split_across_release_maker_fee_cancel(
    request, style: str, print_mode: str, edit, fee: int
):
    raw = _build(style, print_mode, edit, fee)
    out = replay(raw, 8)
    if print_mode == "single_late":
        if edit == "cancel":
            # Same exact outcome as test_confirmed_remainder_accepts_edit_before_client_fill
            exp_rows = [(8, 12, 6)]
            if style == "ioc":
                exp_rows.append((8, 15, 1))
            elif style == "full":
                exp_rows.append((8, 15, 2))
            exp_rows.extend([(12, 14, 1), (13, 14, 1)])
        else:
            exp_rows, _ = oracle(style, 7, 8)
    else:
        exp_rows = _exp_split(style, edit)

    check(out, exp_rows, fee)

    got = _extract(out)
    cash = [20000, 0]
    for _, oid, n in exp_rows:
        owner = int(oid == 14)
        cash[owner] += n * (99 if oid == 15 else 101) - fee
    exp = {
        "fills": [(oid, 99 if oid == 15 else 101, n) for _, oid, n in exp_rows],
        "times": [t for t, _, _ in exp_rows],
        "fees": [fee] * len(exp_rows),
        "w0_cash": (cash[0], 0),
        "w1_cash": (cash[1], 0),
    }
    assert _first_diff(got, exp) is None

    mut_pins = None
    if style == "ioc" and print_mode == "split_across_release" and edit is None and fee == 1:
        m_own = deepcopy(got)
        oid, px, n = m_own["fills"][0]
        m_own["fills"][0] = (14, px, n)
        assert _first_diff(m_own, exp) == "fills"
        m_fee = deepcopy(got)
        m_fee["fees"][0] += 1
        assert _first_diff(m_fee, exp) == "fees"
        m_w = deepcopy(got)
        m_w["w0_cash"] = (m_w["w0_cash"][0] - 1, 0)
        assert _first_diff(m_w, exp) == "w0_cash"
        mut_pins = {"swap_owner": "fills", "fee_plus_1": "fees", "wallet_minus_1": "w0_cash"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG287",
        "kind": "new",
        "tag": "ENGINE",
        "style": style,
        "print_mode": print_mode,
        "edit": edit,
        "fee": fee,
        "fill_count": len(exp_rows),
        "fees": got["fees"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("style", ["miss", "fok", "ioc", "full"])
def test_ag287_h2_base_fee_split_fill_regression(request, style: str):
    out = replay(frontier(style, 8, base=True), 8)
    expected = [(8, 12, 7)]
    took = {"miss": 0, "fok": 0, "ioc": 1, "full": 2}[style]
    if took:
        expected.append((8, 15, took))
    expected.append((12, 12, 1) if took < 2 else (12, 14, 1))
    if not took:
        expected.append((13, 12, 1))
    expected.append((13, 14, 1 if took == 2 else 2))
    check(out, expected, 1, opening=12, peer=4, base=True)
    _record({"test_id": request.node.nodeid, "round": "AG287", "kind": "regression", "tag": "ENGINE", "style": style})


def test_ag287_h3_retrograde_trade_clock_guard(request):
    with pytest.raises(ValueError, match="economic_at <= available_at <= received_at"):
        replace(trade(2, 8, 1, 4), economic_at=9)
    _record({"test_id": request.node.nodeid, "round": "AG287", "kind": "new", "tag": "GUARD", "guard": "retrograde_trade_clock"})
