"""AG345 independent audit: Revision ledger boundaries — (H1a) after partial
fills (`done=2`), shrink (`5->3`) then grow (`3->final_total`) around funding
(`payment in (11, 13)`) with cuts around revision submission and a final t20 opportunity; (H1b) shift
ONLY the definition-epoch timestamp (`epoch_at in (5, 7)`) checking pre-epoch
amended reserve release, `DEFINITION_CHANGED_CANCEL_ALL`, post-epoch fill, and
cold restore; plus real-`got` mutation.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): side in (-1, 1), payment in (11, 13),
    final_total in (4, 6), cut in (11, 14).
  - H1b [new, ENGINE] (8 cases): epoch_at in (5, 7), requested in (3, 8), cut in (4, 6).
  - H2 [regression, ENGINE] (4 cases): `test_partial_edit_and_funding_keep_only_executable_fee_reserves`
    subset (side in (-1, 1), total in (3, 7), reducing=False, payment=11, cut=12).
  - H3 [new, GUARD] (2 cases): post-epoch `PRICE_TICK_GRID` and `QUANTITY_MINIMUM`
    rejects leave cash untouched.

Seed: 20261345.
Route: native Q121 revision ledger + definition epoch + cold restore (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_definition_queue_transition import rules
from tests.q12116.test_modeled_opportunity_eligibility import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_revision_ledger_boundaries import migrated, revision, verify
from tests.q12116.test_retry_modeled_settlement import book

SEED = 20261345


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


def _two_rev(side: int, final_total: int, cut: int, payment: int):
    # Partial fills: 2 lots at t=6, t=9.
    # Edit 1 (t=7..12): shrink 5 -> 3 (rev 2, amend_latency_ns=5).
    # Edit 2 (t=13..18): grow 3 -> final_total (rev 3, effective t=18).
    # Opportunity shifted t=17 -> t=20 so edit2 applies before the 5-lot fill.
    fs = book(side, 1, "amend", cut=40, repeat=False).financial
    b = fs.order_bundle
    first, edit1 = b.scheduled_commands
    edit1 = replace(edit1, command=replace(edit1.command, demand_count=3, revision_id=2))
    edit2 = replace(
        edit1,
        event_id=edit1.event_id + 1, source_id=edit1.source_id + 1,
        economic_at=13, available_at=13, received_at=13,
        command=replace(edit1.command, command_id=edit1.command.command_id + 1, demand_count=final_total, revision_id=3),
    )
    opps = tuple(
        replace(o, economic_at=20, available_at=20, received_at=20) if o.available_at == 17 else o
        for o in b.opportunities
    )
    fixing, bill = fs.carry_bundle.events
    bill = replace(bill, economic_at=payment, available_at=payment)

    def seen(rows):
        return tuple(row for row in rows if row.available_at <= cut)

    return FinancialExecutionRequestV1(
        financial=replace(
            fs, as_of=cut,
            risk_request=replace(fs.risk_request, frame=replace(fs.risk_request.frame, as_of=cut)),
            order_bundle=replace(b, scheduled_commands=seen((first, edit1, edit2)), opportunities=seen(opps)),
            carry_bundle=replace(fs.carry_bundle, events=seen((fixing, bill))),
            opening_positions=(),
        )
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("payment", [11, 13])
@pytest.mark.parametrize("final_total", [4, 6])
@pytest.mark.parametrize("cut", [11, 17])
def test_ag345_h1a_shrink_then_grow_around_funding_restore(
    request, side: int, payment: int, final_total: int, cut: int
):
    prefix = _two_rev(side, final_total, cut, payment)
    full = _two_rev(side, final_total, 40, payment)
    batch = _simulate(full)
    with NativeFinancialStreamSessionV2(full) as sess:
        _advance(sess)
        warm = sess.result(finalize=True)
    cold = restart(prefix, full)
    assert reports(cold) == reports(warm) == reports(batch)
    assert balances(cold) == balances(warm) == balances(batch)

    done = final_total
    funding = side * 2
    exp_nav = 20000 - done - funding
    row, = orders(cold)
    unit, = cold.native.risk_summary()["actual"]["units"]
    got = {
        "final_rev": int(row["revision_id"]),
        "filled": int(row["filled"]),
        "working": int(row["working"]),
        "fees": int(sum(cold.native.order_execution.report_fee_counts.tolist())),
        "nav": int(cold.nav),
        "im": int(unit["initial_margin"]),
    }
    exp = {
        "final_rev": 3,
        "filled": done,
        "working": 0,
        "fees": done,
        "nav": exp_nav,
        "im": 20 * done,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG345",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "payment": payment, "final_total": final_total, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


def _migrated_epoch(cut: int, epoch_at: int, requested: int):
    raw = rules(100, 3, 12)
    b = raw.order_bundle
    old, new = b.scheduled_commands
    edit = place(
        12, 4, action="amend", order_id=10, revision_id=2,
        demand_unit="lots", demand_count=requested, price_ticks=100,
    )
    defs = tuple(
        replace(d, available_at=epoch_at, received_at=12)
        if i == 0 else d
        for i, d in enumerate(b.definition_events)
    )

    def seen(rows):
        return tuple(row for row in rows if row.available_at <= cut)

    b = replace(
        b, scheduled_commands=seen((old, edit, new)), definition_events=seen(defs),
        liquidity_bundle=replace(b.liquidity_bundle, events=seen(b.liquidity_bundle.events)),
    )
    return _audited(replace(raw, order_bundle=b), cut)


@pytest.mark.parametrize("epoch_at", [5, 7])
@pytest.mark.parametrize("requested", [3, 8])
@pytest.mark.parametrize("cut", [4, 6])
def test_ag345_h1b_shift_definition_epoch_reserve_release(
    request, epoch_at: int, requested: int, cut: int
):
    prefix = _migrated_epoch(cut, epoch_at, requested)
    full = _migrated_epoch(20, epoch_at, requested)
    held_pfx = ((5 if cut < 4 else requested) - 2) * 102 if cut < epoch_at else 0
    assert balances(_simulate(prefix))[0, 0][:2] == (19800 - held_pfx, held_pfx)

    cold = restart(prefix, full)
    assert reports(cold) == reports(_simulate(full))
    got = {
        "fills": [list(x) for x in fills(cold)],
        "reasons": [r["reason"] for r in reports(cold) if r["reason"]],
        "cash_avail": int(balances(cold)[0, 0][0]),
        "cash_held": int(balances(cold)[0, 0][1]),
    }
    # When epoch_at < 7, definition change completes before t=7 snapshot so order 11 fills immediately at t=8.
    # When epoch_at == 7 (same tick as t=7 snapshot), order 11 rests at t=8 holding 3*102=306 cash.
    filled_new = epoch_at < 7
    exp = {
        "fills": [[10, 99, 2], [11, 100, 3]] if filled_new else [[10, 99, 2]],
        "reasons": ["DEFINITION_CHANGED_CANCEL_ALL"],
        "cash_avail": (19800 - 302) if filled_new else 19494,
        "cash_held": 0 if filled_new else 306,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cash_avail"] += 1
    assert _first_diff(bad, exp) == "cash_avail"

    _record(
        {
            "round": "AG345",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"epoch_at": epoch_at, "requested": requested, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("total", [3, 7])
def test_ag345_h2_reg_partial_edit_and_funding(request, side: int, total: int):
    prefix = revision(side, total, 12, False, 11)
    full = revision(side, total, 40, False, 11)
    verify(_simulate(prefix), side, total, 12, False, 11)
    cold = restart(prefix, full)
    verify(cold, side, total, 40, False, 11)
    _record(
        {
            "round": "AG345",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "total": total},
        }
    )


@pytest.mark.parametrize("price,size,error", [(101, 3, "PRICE_TICK_GRID"), (100, 1, "QUANTITY_MINIMUM")])
def test_ag345_h3_post_epoch_invalid_orders_leave_cash(request, price: int, size: int, error: str):
    res = restart(migrated(5, size, price, 3), migrated(20, size, price, 3))
    assert fills(res) == [(10, 99, 2)]
    assert [r["reason"] for r in reports(res) if r["reason"]] == ["DEFINITION_CHANGED_CANCEL_ALL", error]
    assert balances(res)[0, 0][:2] == (19800, 0)
    _record(
        {
            "round": "AG345",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"price": price, "size": size, "error": error},
        }
    )
