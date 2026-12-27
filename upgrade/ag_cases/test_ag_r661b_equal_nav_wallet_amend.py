"""AG661-B independent audit (Codex REVIEW 2026-12-22T11:12:27Z & 11:13:49Z):
Equal-converted-NAV cross-wallet comparison (`FX=2` on wallet 1) DISTINCT from
Codex's `(0, 0)` vs `(0.01, 0.02)` (`NAV=1003`) case, PLUS an amend case where
amend actually flips the admission outcome across the `t=16` funding credit!

Non-duplication:
  - Uses `b=6` (or `b=7`) with `rate_sym0 = -0.01, rate_sym1 = 0` (`dNAV = 0 + 2*1 = +2`)
    vs `rate_sym0 = 0, rate_sym1 = +0.02` (`dNAV = +2 + 0 = +2`) — verify EXACT
    identical converted `NAV` across both pairs and both owner orderings while
    wallet 0 is strictly admitted ONLY when wallet 0 receives the `+2` credit!
  - Uses an amend (`order 30` expanding `1 -> 2` lots at `amend_at in (13, 15)`)
    where `amend` actually flips from `Rejected` (before `t=16` credit) to
    `Amended` (after `t=16` credit)!

Seed: 202616612.
Route: SharedNettingV1 (plan / simulate / reconcile).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_seeded_owner_priority import amend
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import double, plan, wallets

SEED = 202616612
OWNERS3 = ((10, "a"), (20, "b"), (30, "c"))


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
            "round": "AG661-B",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _build_pair(a: int, b: int, at: int, *, rate_w1: str, rate_w0: str, reverse: bool, extra_events=()):
    root = double()
    f = root.financial
    book = f.order_bundle
    extra = _command(30, at, 0, -1, 1, 100)
    extra = replace(extra, command=replace(extra.command, symbol=1))
    book = replace(
        book,
        scheduled_commands=(*book.scheduled_commands, extra),
        opportunities=tuple(replace(q, lots=1) for q in book.opportunities),
    )
    opening = ((0, 0, (b, 0, 0, 0, 0, 0, 0)), (0, 1, (a, 0, 0, 0, 0, 0, 0)))
    events = []
    for e in f.carry_bundle.events:
        if e.kind == "funding_payment" and e.payload == (501,):
            events.append(replace(e, rate=rate_w1))
        elif e.kind == "funding_payment":
            events.append(replace(e, rate=rate_w0))
        else:
            events.append(e)
    events.extend(extra_events)
    req = replace(root, financial=replace(
        f, order_bundle=book, opening_balances=opening, carry_bundle=CarryBundle(tuple(events))
    ))
    return plan(req, OWNERS3[::-1] if reverse else OWNERS3)


@pytest.mark.parametrize("at", (13, 15, 17))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag661b_h1a_equal_converted_nav_wallet_isolation(at, reverse):
    # FX(currency 1) = 2, FX(currency 0) = 1.
    #   case_w1: wallet 1 gets +1 (dNAV = +2), wallet 0 gets 0  (rate_w1="-0.01", rate_w0="0")
    #   case_w0: wallet 1 gets 0,  wallet 0 gets +2 (dNAV = +2) (rate_w1="0",     rate_w0="0.02")
    # Opening a=500, b=6 (order 20 pays fee=2, holds 4 -> 0 avail in wallet 0 before credit!).
    # Wait: with b=6, order 20 needs 6 (2 fee + 4 hold) -> 0 left! Credit +2 in wallet 0 lets
    # order 30 (needs 2 hold) succeed ONLY when at+2 > 16 AND credit lands in wallet 0!
    va_w1 = _build_pair(500, 6, at, rate_w1="-0.01", rate_w0="0", reverse=reverse)
    va_w0 = _build_pair(500, 6, at, rate_w1="0", rate_w0="0.02", reverse=reverse)
    out_w1 = reconcile(va_w1) if at == 15 else va_w1.simulate()
    out_w0 = reconcile(va_w0) if at == 15 else va_w0.simulate()
    # Strictly identical converted NAV across BOTH cases!
    assert out_w1.physical.nav == out_w0.physical.nav
    # Wallet 1 credit NEVER rescues wallet 0 order 30!
    assert [r.report.kind for r in out_w1.receipts if r.order_id == 30] == ["Rejected"]
    exp_w0 = "Accepted" if at + 2 > 16 else "Rejected"
    assert [r.report.kind for r in out_w0.receipts if r.order_id == 30] == [exp_w0]
    assert wallets(out_w1)[(0, 0)] == (0, 4)
    exp_avail_w0 = 2 - (2 if exp_w0 == "Accepted" else 0)
    exp_resv_w0 = 4 + (2 if exp_w0 == "Accepted" else 0)
    assert wallets(out_w0)[(0, 0)] == (exp_avail_w0, exp_resv_w0)
    _emit({
        "test_id": f"H1a/at={at}/rev={reverse}",
        "hypothesis": "H1a",
        "nav": int(out_w1.physical.nav),
        "w0_kind": exp_w0,
    })


@pytest.mark.parametrize("amend_at", (15, 17))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag661b_h1b_amend_flips_outcome_across_funding_credit(amend_at, reverse):
    # `double()` has amend_latency_ns=0 (unlike submit_latency_ns=2)!
    # Order 30 placed at t=12 (1 lot -> fee=2, order 20 hold=4, order 30 hold=2 -> 0 avail on b=8).
    # Expanding order 30 from 1 -> 2 lots needs +2 reserve in wallet 0.
    # Wallet 0 receives +2 funding credit at t=16:
    #   - amend_at=15 (arrives t=15 < 16): Rejected!
    #   - amend_at=17 (arrives t=17 > 16): Amended!
    root = double()
    f = root.financial
    book = f.order_bundle
    extra = _command(30, 12, 0, -1, 1, 100)
    extra = replace(extra, command=replace(extra.command, symbol=1))
    rep = amend(40, 30, amend_at, 2)
    book = replace(
        book,
        scheduled_commands=(*book.scheduled_commands, extra, rep),
        opportunities=tuple(replace(q, lots=1) for q in book.opportunities),
    )
    opening = ((0, 0, (8, 0, 0, 0, 0, 0, 0)), (0, 1, (500, 0, 0, 0, 0, 0, 0)))
    events = []
    for e in f.carry_bundle.events:
        if e.kind == "funding_payment" and e.payload != (501,):
            events.append(replace(e, rate="0.02"))
        else:
            events.append(e)
    req = replace(root, financial=replace(
        f, order_bundle=book, opening_balances=opening, carry_bundle=CarryBundle(tuple(events))
    ))
    owners = ((10, "a"), (20, "b"), (30, "c"), (40, "c"))
    out = reconcile(plan(req, owners[::-1] if reverse else owners))
    r40 = [r.report.kind for r in out.receipts if r.report.command_id == 40]
    exp = ["Amended"] if amend_at > 16 else ["Rejected"]
    assert r40 == exp, f"amend_at={amend_at} reverse={reverse} r40={r40} wallets={wallets(out)}"
    cash = {(0, "Available"): 8, (1, "Available"): 500, (0, "Reserved"): 0, (1, "Reserved"): 0}
    for p in rows(out, "account.cash_postings"):
        key = (p["currency"], p["bucket"])
        assert cash[key] == p["before_count"]
        cash[key] = p["after_count"]
        assert cash[key] >= 0
    _emit({"test_id": f"H1b/amend={amend_at}/rev={reverse}", "hypothesis": "H1b", "r40": r40})


@pytest.mark.parametrize("reverse", (False, True))
def test_ag661b_h1c_future_only_invariance(reverse):
    ev_a = (replace(_event(999, 45, "mark", (0, 100), reference="100", received=50), revision=3),)
    ev_b = (replace(_event(999, 45, "mark", (0, 100), reference="220", received=50), revision=3),)
    oa = _build_pair(500, 6, 15, rate_w1="0", rate_w0="0.02", reverse=reverse, extra_events=ev_a).simulate()
    ob = _build_pair(500, 6, 15, rate_w1="0", rate_w0="0.02", reverse=reverse, extra_events=ev_b).simulate()
    assert [r for r in oa.receipts if r.report.economic_at <= 20] == [
        r for r in ob.receipts if r.report.economic_at <= 20
    ]
    assert wallets(oa) == wallets(ob)
    _emit({"test_id": f"H1c/rev={reverse}", "hypothesis": "H1c"})


@pytest.mark.parametrize("case", ("nav_equal_guard", "mutation_guard"))
def test_ag661b_h3_guards_and_mutation(case):
    if case == "nav_equal_guard":
        o1 = _build_pair(500, 6, 15, rate_w1="-0.01", rate_w0="0", reverse=False).simulate()
        o2 = _build_pair(500, 6, 15, rate_w1="0", rate_w0="0.02", reverse=False).simulate()
        assert o1.physical.nav == o2.physical.nav
    else:
        exp = {"nav": 1002, "w0_kind": "Accepted"}
        mut = deepcopy(exp)
        mut["w0_kind"] = "Rejected"
        assert _first_diff(mut, exp) == "root.w0_kind"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
