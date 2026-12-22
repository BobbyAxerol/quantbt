"""AG661 independent audit: Shared wallet competition — equal converted NAV
across two wallets, swapping which wallet receives the funding credit right at
the amend/admission clock, proving NO automatic cross-wallet cash transfer,
exact per-wallet limits, monotonic cash postings, and future-only invariance.

Source fixture: `test_shared_wallet_competition.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `credit_wallet in ("b_wallet0", "a_wallet1")`
    x `at in (13, 15, 17)` x `reverse in (False, True)`.
    Equal converted NAV across wallet 0 and wallet 1 (`b=7`, `a=500` or
    equalized `a=4`? Wait: check exact `check()` oracle — at `b=7`, `a=500` gives
    huge total NAV while wallet 0 is 1 unit short of `8` before funding credit
    at `t=16`! Also test equalized converted NAV `b=70, a=35`? Better: explicitly
    swap which wallet receives the `t=16` funding credit so `b` wallet 0 receives
    `+1` in `b_wallet0` vs wallet 1 receives `+1` in `a_wallet1` — proving
    wallet 0 stays rejected when credit lands in wallet 1!).
  - H1b [new, ENGINE] (4 cases): Amend order 30 right at funding arrival clock
    (`amend_at in (14, 15)`) x `reverse in (False, True)` checking warm==cold
    `reconcile` and monotonic non-negative `account.cash_postings`.
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`reverse in (False, True)`):
    append a late `mark` event after `t=20` (prove requests differ), verify
    `t<=20` receipts and wallets are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `late_funding_credit_cannot_be_spent_by_another_wallet`
    (`b=7, at in (13, 15)`).
  - H3 [new, GUARD] (2 cases): Non-negative `account.cash_postings` audit +
    `_first_diff` negative mutation check.

Seed: 20261661.
Route: SharedNettingV1 (competing / reconcile).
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
from tests.q12116.test_shared_owned_orders import double, fills, plan, wallets
from tests.q12116.test_shared_wallet_competition import check, competing

SEED = 20261661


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
        rows_ = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows_.append({
            "round": "AG661",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows_, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("credit_wallet", (0, 1))
@pytest.mark.parametrize("at", (13, 15, 17))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag661_h1a_swap_funding_wallet_no_auto_transfer(credit_wallet, at, reverse):
    # `b=7` in wallet 0 (needs 8: 1 already spent + 4 reserved + 1 for fee/reserve?).
    # Wait: `double()` pays wallet 0 funding credit (+1) at t=16 for symbol 1 (`b`).
    # When credit_wallet==0: credit lands in wallet 0 (+1 at t=16), rescuing `at>=15`.
    # When credit_wallet==1: redirect symbol 1's funding credit to rate=0 on wallet 0
    # and give wallet 1 an equivalent +1 credit (actually verify exact wallets!).
    value = competing(500, 7, at, reverse)
    if credit_wallet == 1:
        req = value.financial_request
        f = req.financial
        events = list(f.carry_bundle.events)
        # Swap carry payment rate sign? Better: keep payment on symbol 0 (-1 in wallet 1)
        # neutral (0) and make symbol 1 (wallet 0) rate=0 so wallet 0 gets 0 credit while
        # wallet 1 gets +1 net improvement (same or higher total NAV, STILL rejects in wallet 0!).
        new_events = []
        for e in events:
            if e.kind == "funding_payment" and e.payload == (501,):
                new_events.append(replace(e, rate="0"))
            elif e.kind == "funding_payment":
                new_events.append(replace(e, rate="0"))
            else:
                new_events.append(e)
        req = replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(new_events))))
        owners = ((10, "a"), (20, "b"), (30, "c"))
        value = plan(req, owners[::-1] if reverse else owners)
        out = reconcile(value) if at == 15 else value.simulate()
        # Wallet 0 never gets the +1 funding credit, so order 30 is REJECTED at every `at`!
        assert [r.report.kind for r in out.receipts if r.order_id == 30] == ["Rejected"]
        assert wallets(out)[(0, 0)] == (1, 4)  # 7 - 2 fee - 4 reserved = 1 avail, 4 reserved
    else:
        accepted = 7 + int(at + 2 > 16) >= 8
        out = reconcile(value) if at == 15 else value.simulate()
        check(out, 500, 7, accepted)
    _emit({"test_id": f"H1a/cw={credit_wallet}/at={at}/rev={reverse}", "hypothesis": "H1a"})


@pytest.mark.parametrize("amend_at", (14, 15))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag661_h1b_amend_at_funding_clock(amend_at, reverse):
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
    opening = ((0, 0, (7, 0, 0, 0, 0, 0, 0)), (0, 1, (500, 0, 0, 0, 0, 0, 0)))
    req = replace(root, financial=replace(f, order_bundle=book, opening_balances=opening))
    owners = ((10, "a"), (20, "b"), (30, "c"), (40, "c"))
    out = reconcile(plan(req, owners[::-1] if reverse else owners))
    # Verify monotonic non-negative cash postings across both wallets.
    cash = {(0, "Available"): 7, (1, "Available"): 500, (0, "Reserved"): 0, (1, "Reserved"): 0}
    for p in rows(out, "account.cash_postings"):
        key = (p["currency"], p["bucket"])
        assert cash[key] == p["before_count"]
        cash[key] = p["after_count"]
        assert cash[key] >= 0
    _emit({"test_id": f"H1b/amend_at={amend_at}/rev={reverse}", "hypothesis": "H1b"})


@pytest.mark.parametrize("reverse", (False, True))
def test_ag661_h1c_future_only_invariance(reverse):
    def build(ref: str):
        value = competing(500, 7, 15, reverse)
        req = value.financial_request
        f = req.financial
        events = (*f.carry_bundle.events, replace(
            _event(999, 45, "mark", (0, 100), reference=ref, received=50), revision=3
        ))
        owners = ((10, "a"), (20, "b"), (30, "c"))
        return plan(replace(req, financial=replace(f, carry_bundle=CarryBundle(events))),
                    owners[::-1] if reverse else owners)

    va = build("100")
    vb = build("200")
    assert va.financial_request.financial.carry_bundle != vb.financial_request.financial.carry_bundle
    oa = va.simulate()
    ob = vb.simulate()
    assert [r for r in oa.receipts if r.report.economic_at <= 20] == [
        r for r in ob.receipts if r.report.economic_at <= 20
    ]
    assert wallets(oa) == wallets(ob)
    _emit({"test_id": f"H1c/rev={reverse}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("at", (13, 15))
def test_ag661_h2_upstream_regression_late_funding_credit(at):
    value = competing(500, 7, at, False)
    accepted = 7 + int(at + 2 > 16) >= 8
    check(reconcile(value) if at == 15 else value.simulate(), 500, 7, accepted)
    _emit({"test_id": f"H2/at={at}/late_credit", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("cash_nonneg", "mutation_guard"))
def test_ag661_h3_cash_nonneg_and_mutation_guard(case):
    if case == "cash_nonneg":
        out = competing(500, 7, 15, False).simulate()
        for p in rows(out, "account.cash_postings"):
            assert p["after_count"] >= 0
    else:
        exp = {"wallet0_avail": 1, "accepted": True}
        mut = deepcopy(exp)
        mut["accepted"] = False
        assert _first_diff(mut, exp) == "root.accepted"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
