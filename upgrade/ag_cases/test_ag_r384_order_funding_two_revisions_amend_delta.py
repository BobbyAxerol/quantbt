"""AG384. Signed fixing before and after a partial fill, plus revision guards.

The compound case amends at t18 before the two corrections at t24 and t26.
Reject a distinct event reusing revision 2 and restore the valid control.
See test_amend_between_funding_corrections for the intervening amendment."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import compound, restart, trial
from tests.q12116.test_owner_receipt_rights import dynamic
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261384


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


def _signed_trial(cut: int, partial: int, fix: int, rate: str):
    req = trial(cut, partial=partial, fix=fix)
    fin = req.financial
    events = tuple(
        replace(e, rate=rate) if e.kind == "funding_payment" else e
        for e in fin.carry_bundle.events
    )
    return replace(req, financial=replace(fin, carry_bundle=CarryBundle(events)))


def _two_rev_compound(side: int, total: int, cut: int, *, duplicate: bool = False):
    base = compound(side=side, fix=15, at=17, cut=cut, total=total, rate="0.01", correction=True)
    fin = base.financial
    events = list(fin.carry_bundle.events)
    if cut >= 26:
        rev2 = replace(
            _event(504, 26, "funding_correction", (502,), rate="0.02", received=32, causes=(502, 503)),
            revision=2,
        )
        events.append(rev2)
        if duplicate:
            events.append(replace(rev2, event_id=505, source_id=505))
    return replace(base, financial=replace(fin, carry_bundle=CarryBundle(tuple(events))))


@pytest.mark.parametrize("partial", [1, 3])
@pytest.mark.parametrize("fix", [8, 9])
@pytest.mark.parametrize("rate", ["0.01", "-0.01"])
def test_ag384_h1a_symmetric_partial_lot_delta_and_entitlement_read(
    request, partial: int, fix: int, rate: str
):
    rate_sign = 1 if rate == "0.01" else -1
    full = _signed_trial(100, partial, fix, rate)
    original = _simulate(full)
    after = restart(_signed_trial(10, partial, fix, rate), full)
    assert reports(original) == reports(after)
    for page in ("account.cash_postings", "account.position_postings", "carry.funding_payments", "carry.entitlements"):
        assert (
            original.financial_audit_page(page, 0)["rows"]
            == after.financial_audit_page(page, 0)["rows"]
        )
    exp_eligible = 5 if fix == 8 else (5 - partial)
    exp_funding = -rate_sign * exp_eligible
    exp_fills = [[4, 7, 5], [8, 11, partial], [12, 15, 5 - partial]]
    exp_nav = Decimal(20000 + 4 * partial + (5 - partial) + exp_funding)

    ent_rows = after.financial_audit_page("carry.entitlements", 0)["rows"]
    pay_rows = after.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert len(ent_rows) == 1 and len(pay_rows) == 1

    got = {
        "fills": [
            [int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"])]
            for r in reports(after) if r["fill_delta_lots"]
        ],
        "eligible_lots": int(ent_rows[0]["lots"]),
        "funding_amount": int(pay_rows[0]["amount"]),
        "nav_exact": format(Decimal(str(after.nav)).normalize(), "f"),
        "restore_matches": reports(original) == reports(after),
    }
    exp = {
        "fills": exp_fills,
        "eligible_lots": exp_eligible,
        "funding_amount": exp_funding,
        "nav_exact": format(exp_nav.normalize(), "f"),
        "restore_matches": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["eligible_lots"] += 1
    assert _first_diff(bad, exp) == "eligible_lots"

    _record(
        {
            "round": "AG384",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"partial": partial, "fix": fix, "rate": rate, "cut": 10},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("total", [3, 5])
def test_ag384_h1b_two_revisions_same_fixing_with_amend(request, side: int, total: int):
    full_req = _two_rev_compound(side, total, 60)
    value = replace(dynamic(side, 10, total, 2), financial_request=full_req)
    expected = value.simulate()
    restored = restart(_two_rev_compound(side, total, 18), full_req)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.funding == expected.funding
    (bill,) = split.funding
    # rev2 rate = +0.02 -> debit = -2 * side * sum(eligible)
    eligible = (5, 3)
    exp_alloc = tuple(zip(("a", "b"), (-2 * side * n for n in eligible), strict=True))
    exp_cash = 20000 - 11 + (-2 * side * sum(eligible))

    got = {
        "revision": int(bill.payment.revision),
        "received_at": int(bill.payment.received_at),
        "alloc": [list(x) for x in bill.payment.amount_counts],
        "wallet_cash": int(wallets(split)[(0, 1)][0]),
        "funding_matches_direct": split.funding == expected.funding,
    }
    exp = {
        "revision": 2,
        "received_at": 32,
        "alloc": [list(x) for x in exp_alloc],
        "wallet_cash": exp_cash,
        "funding_matches_direct": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["revision"] -= 1
    assert _first_diff(bad, exp) == "revision"

    _record(
        {
            "round": "AG384",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "total": total},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("partial", [1, 4])
@pytest.mark.parametrize("fix", [8, 9])
def test_ag384_h2_reg_trailing_partial_fixing_baseline(request, partial: int, fix: int):
    full = trial(partial=partial, fix=fix)
    original = _simulate(full)
    after = restart(trial(10, partial=partial, fix=fix), full)
    assert reports(original) == reports(after)
    eligible = 5 if fix == 8 else (5 - partial)
    assert after.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"] == -eligible
    assert Decimal(str(after.nav)) == Decimal(20000 + 4 * partial + (5 - partial) - eligible)
    _record(
        {
            "round": "AG384",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"partial": partial, "fix": fix},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag384_h3_duplicate_revision2_idempotent_single_bill(request, side: int):
    # Per income.rs:634, distinct event_id (505 vs 504) reusing revision=2 must raise
    # ValueError("funding correction revision"); valid single-504 control keeps revision=2.
    dup_req = _two_rev_compound(side, 4, 60, duplicate=True)
    with pytest.raises(ValueError, match="funding correction revision"):
        replace(dynamic(side, 10, 4, 2), financial_request=dup_req).simulate()
    ctrl_req = _two_rev_compound(side, 4, 60, duplicate=False)
    value = replace(dynamic(side, 10, 4, 2), financial_request=ctrl_req)
    direct = value.simulate()
    restored = restart(_two_rev_compound(side, 4, 18, duplicate=False), ctrl_req)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.funding == direct.funding
    assert len(split.funding) == 1
    (bill,) = split.funding
    assert (bill.payment.revision, bill.payment.received_at) == (2, 32)
    assert wallets(split) == wallets(direct) == {(0, 1): (20000 - 11 - 2 * side * 8, 0)}
    _record(
        {
            "round": "AG384",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "duplicate_revision2_rejected_valid_504_control_restores",
        }
    )
