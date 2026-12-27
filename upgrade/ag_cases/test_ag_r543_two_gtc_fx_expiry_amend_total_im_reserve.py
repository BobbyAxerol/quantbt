"""AG543. Check signed GTC additions after FX expiry. Legacy exits selects IDs 30/40 only."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)

from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_shared_mark_fx_admission import scenario
from tests.q12116.test_shared_owned_orders import fills, plan, wallets

SEED = 20261543


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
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
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows_out = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows_out.append({
            "round": "AG543",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows_out, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _two_gtc_scenario(
    amend_at: int,
    fx_refreshed: bool,
    credit: int,
    reverse: bool,
    *,
    future_fx: str | None = None,
):
    # FX observation at t=19 (available=24) expires at 19 + 9 = 28 (after admission t=25/26, before fill t=35!)
    base = scenario(110, 3, 24, 24, age=100, credit=credit, send_quote=False)
    req = base.financial_request
    f = req.financial
    book = f.order_bundle

    # Second GTC order 40 at t=24 on symbol 1 (owner "d")
    extra40 = _command(40, 24, 0, -1, 2, 100)
    extra40 = replace(extra40, command=replace(extra40.command, symbol=1))
    # Amend reducing total demand on order 30 from 2 -> 1 at amend_at
    amend30 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=31, action="amend", order_id=30, revision_id=2,
            demand_unit="lots", demand_count=1, price_ticks=100,
        ),
        event_id=10031, source_id=20031, source_sequence=0,
        economic_at=amend_at, available_at=amend_at, received_at=amend_at,
    )
    quote35 = replace(_quote(3, 35, -1, 4, 100), symbol=1)
    book = replace(
        book,
        scheduled_commands=(*book.scheduled_commands, extra40, amend30),
        opportunities=(*book.opportunities, quote35),
    )

    events = list(f.carry_bundle.events)
    # Set FX max age = 9 (t=19 -> expires at t=28)
    events[-1] = replace(events[-1], payload=(1, 9))
    if fx_refreshed:
        events.append(
            replace(
                _event(520, 31, "fx", (1, 100), reference="3", received=50),
                available_at=31,
                revision=3,
            )
        )
    else:
        # Post-fill FX at t=45 keeps t=35 fill expired while enabling terminal attribution pages.
        events.append(
            replace(
                _event(520, 45, "fx", (1, 100), reference="3", received=50),
                available_at=45,
                revision=3,
            )
        )
    if future_fx is not None:
        events.append(
            replace(
                _event(530, 45, "fx", (1, 100), reference=future_fx, received=55),
                available_at=45,
                revision=4,
            )
        )
    req = replace(
        req,
        financial=replace(
            f,
            order_bundle=book,
            carry_bundle=CarryBundle(tuple(sorted(events, key=lambda e: e.available_at))),
        ),
    )
    owners = ((10, "a"), (20, "b"), (30, "c"), (31, "c"), (40, "d"))
    return plan(req, owners[::-1] if reverse else owners)


def _measure(out):
    r30 = [str(r.report.kind) for r in out.receipts if r.order_id == 30]
    r40 = [str(r.report.kind) for r in out.receipts if r.order_id == 40]
    fls = [
        {"owner": str(r.owner), "order_id": int(r.order_id), "signed_lots": int(r.signed_lots)}
        for r in fills(out)
    ]
    sym1_fills = [r for r in fls if r["order_id"] in (30, 40)]
    w = wallets(out)
    return {
        "raw_row_count": len(fls),
        "raw_total_abs_lots": sum(abs(r["signed_lots"]) for r in fls),
        "r30_kinds": r30,
        "r40_kinds": r40,
        "sym1_filled_lots": sum(abs(r["signed_lots"]) for r in sym1_fills),
        "wallet_0_0_avail": int(w[(0, 0)][0]),
        "wallet_0_0_res": int(w[(0, 0)][1]),
        "wallet_0_1_avail": int(w[(0, 1)][0]),
        "fills": fls,
        "exits": [dict(r) for r in sym1_fills],
    }


def _oracle(amend_at: int, fx_refreshed: bool, credit: int):
    # Independent arithmetic oracle:
    # mark=110 (t=24), fx=3 (t=24, max_age=9 -> expires t=28), refresh t=31.
    # Prior fills: a:+2 @ sym0, b:-3 @ sym0 -> w(0,0)=credit+1, w(0,1)=67.
    # At t=25 (ord 30, 2 lots, res=4): IM=(2*110*3 + 500)/5 = 232, nav=262+credit >= 236 -> Accepted!
    # At t=26 (ord 40, 2 lots, res=4): IM=(2*110*3 + 700)/5 = 272, nav=262+credit >= 280 -> Accepted!
    # At t=amend_at: amend ord 30 to total=1 lot (reduces risk, accepted -> res 4 -> 2, wait check exact stale handling).
    # At t=35 (quote 4 lots @ 100):
    #   if fx_refreshed: both 30 (1 lot) & 40 (2 lots) fill, flat fee 2 each -> w(0,0)=credit+1-4=credit-3.
    #   else: stale FX cancels both 30 & 40 -> 0 sym1 fills, w(0,0)=credit+1.
    base_fls = [
        {"owner": "a", "order_id": 10, "signed_lots": 2},
        {"owner": "b", "order_id": 20, "signed_lots": -3},
    ]
    if fx_refreshed:
        shrunk = amend_at >= 31
        c_lots = 1 if shrunk else 2
        sym1_fls = [
            {"owner": "c", "order_id": 30, "signed_lots": -c_lots},
            {"owner": "d", "order_id": 40, "signed_lots": -2},
        ]
        all_fls = [*base_fls, *sym1_fls]
        sym1_total = c_lots + 2
        cash_0_0 = credit + 1 - 4
        r30_k = ["Accepted", "Amended" if shrunk else "Rejected", "Filled"]
        r40_k = ["Accepted", "Filled"]
    else:
        sym1_fls = []
        all_fls = base_fls
        sym1_total = 0
        cash_0_0 = credit + 1
        r30_k = ["Accepted", "Rejected", "Canceled"]
        r40_k = ["Accepted", "Canceled"]
    return {
        "raw_row_count": len(all_fls),
        "raw_total_abs_lots": sum(abs(r["signed_lots"]) for r in all_fls),
        "r30_kinds": r30_k,
        "r40_kinds": r40_k,
        "sym1_filled_lots": sym1_total,
        "wallet_0_0_avail": int(cash_0_0),
        "wallet_0_0_res": 0,
        "wallet_0_1_avail": 67,
        "fills": all_fls,
        "exits": [dict(r) for r in sym1_fls],
    }


@pytest.mark.parametrize("amend_at", [29, 32])
@pytest.mark.parametrize("fx_refreshed", [True, False])
@pytest.mark.parametrize("credit", [48, 56])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag543_h1a_two_gtc_fx_expiry_and_total_amend(
    request, amend_at: int, fx_refreshed: bool, credit: int, reverse: bool
):
    bound = _two_gtc_scenario(amend_at, fx_refreshed, credit, reverse)
    out = reconcile(bound) if reverse else bound.simulate()
    got = _measure(out)
    exp = _oracle(amend_at, fx_refreshed, credit)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["wallet_0_0_avail"] += 1
    assert _first_diff(mut, exp) == "root.wallet_0_0_avail"

    # Cross-check: reverse=True and reverse=False must match on economic totals
    alt = _two_gtc_scenario(amend_at, fx_refreshed, credit, not reverse)
    alt_out = reconcile(alt) if (not reverse) else alt.simulate()
    alt_got = _measure(alt_out)
    assert got["sym1_filled_lots"] == alt_got["sym1_filled_lots"]
    assert got["wallet_0_0_avail"] == alt_got["wallet_0_0_avail"]
    assert got["r30_kinds"] == alt_got["r30_kinds"]
    assert got["r40_kinds"] == alt_got["r40_kinds"]

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"amend_at": amend_at, "fx_refreshed": fx_refreshed, "credit": credit, "reverse": reverse},
        "clock": {"fx_obs": 19, "fx_expire": 28, "amend_at": amend_at, "fx_refresh": 31 if fx_refreshed else None, "fill": 35},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_abs_lots"],
        "branch_evidence": {
            "owner_order_invariant": True,
            "mut_check": "root.wallet_0_0_avail",
            "r30_kinds": got["r30_kinds"],
            "r40_kinds": got["r40_kinds"],
        },
    })


@pytest.mark.parametrize("amend_at", [29, 32])
@pytest.mark.parametrize("fx_refreshed", [True, False])
def test_ag543_h1b_future_fx_divergence_invariance(request, amend_at: int, fx_refreshed: bool):
    b_lo = _two_gtc_scenario(amend_at, fx_refreshed, 56, False, future_fx="1")
    b_hi = _two_gtc_scenario(amend_at, fx_refreshed, 56, False, future_fx="5")
    assert b_lo.financial_request.financial.carry_bundle.events[-1].reference != b_hi.financial_request.financial.carry_bundle.events[-1].reference

    got_lo = _measure(b_lo.simulate())
    got_hi = _measure(b_hi.simulate())
    assert _first_diff(got_lo, got_hi) is None

    mut = deepcopy(got_lo)
    mut["sym1_filled_lots"] += 1
    assert _first_diff(mut, got_hi) == "root.sym1_filled_lots"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"amend_at": amend_at, "fx_refreshed": fx_refreshed},
        "clock": {"future_fx_at": 45, "fill": 35},
        "currency_unit": "native_ticks",
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "exits": got_lo["exits"],
        "raw_row_count": got_lo["raw_row_count"],
        "raw_total_lots": got_lo["raw_total_abs_lots"],
        "branch_evidence": {"future_fx_base": "1", "future_fx_mut": "5", "mut_check": "root.sym1_filled_lots"},
    })


@pytest.mark.parametrize("deadline,expected_kinds", [(26, ["Accepted", "Canceled"]), (30, ["Accepted", "Filled"])])
def test_ag543_h2_regression_stale_sibling_wallet(request, deadline: int, expected_kinds: list[str]):
    value = scenario(110, 3, 24, 24, age=100, send_quote=True)
    req = value.financial_request
    f = req.financial
    events = list(f.carry_bundle.events)
    events[-1] = replace(events[-1], payload=(1, deadline - 19))
    events.append(replace(_event(520, 45, "fx", (1, 100), reference="2", received=50), revision=3))
    bound = plan(replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(events)))), ((10, "a"), (20, "b"), (30, "c")))
    out = bound.simulate()
    got = [str(r.report.kind) for r in out.receipts if r.order_id == 30]
    assert _first_diff(got, expected_kinds) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"deadline": deadline},
        "clock": {"admission": 25, "fill": 30},
        "currency_unit": "native_ticks",
        "got": {"r30_kinds": got},
        "exp": {"r30_kinds": expected_kinds},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": "test_stale_sibling_wallet_cannot_finance_order_or_later_fill"},
    })


@pytest.mark.parametrize("credit,exp_first", [(2, "Rejected"), (48, "Accepted")])
def test_ag543_h3_credit_boundary_and_stale_cancel_guard(request, credit: int, exp_first: str):
    out = _two_gtc_scenario(29, False, credit, False).simulate()
    got = _measure(out)
    assert got["r30_kinds"][0] == exp_first
    assert got["sym1_filled_lots"] == 0
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"credit": credit},
        "clock": {"fx_expire": 28, "fill": 35},
        "currency_unit": "native_ticks",
        "got": {"r30_first": got["r30_kinds"][0], "sym1_filled_lots": got["sym1_filled_lots"]},
        "exp": {"r30_first": exp_first, "sym1_filled_lots": 0},
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_abs_lots"],
        "branch_evidence": {"guard": "credit_admission_and_stale_fx_cancel"},
    })
