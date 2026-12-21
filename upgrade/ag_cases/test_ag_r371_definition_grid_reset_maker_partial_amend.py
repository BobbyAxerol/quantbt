"""AG371 independent audit: Definition queue transition — composes maker partial
fill (`2` lots @ `100` before `gap`/`market_halt`), an `OrderExecutionDefinition`
tick-grid shift (`price_tick_multiple=5` at `available_at=5`, `received in (5, 12)`),
AND a post-reset order (`ord 11`) tested on the new grid (`100` valid vs `101`
rejected `PRICE_TICK_GRID`) inside the SAME replay (per Codex `06:09:42Z` REVIEW!).
Moves standalone `outage()` and `rules()` cases to `H2` regression.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): status in ("gap", "market_halt"),
    received in (5, 12), price in (100, 101), ahead in (1, 4) — composed partial
    fill + outage + definition tick-grid shift + post-reset order on new grid.
  - H2 [regression, ENGINE] (6 cases): 4 `outage()` reference cases + 2 `rules()`
    reference cases from `test_definition_queue_transition.py`.
  - H3 [new, GUARD] (3 cases): `quantum` in ("2", "3") refuses inventory rescaling
    (`canonical price/quantity encoding`) and `quantum="0.5"` refuses `OFF_GRID`.

Seed: 20261371.
Route: native Q121 public depth + definition transition + cold restore.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import OrderExecutionDefinition
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_definition_queue_transition import outage, rules
from tests.q12116.test_modeled_opportunity_eligibility import _simulate
from tests.q12116.test_order_depth_cash_path import charged

SEED = 20261371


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


def _composed_outage_and_def(status: str, received: int, price: int, ahead: int):
    events = [
        book_event(1, 1, levels=((1, 100, 1), (-1, 101, 3))),
        book_event(2, 3, kind="trade", trade_id=72, aggressor_side=-1, price_ticks=100, lots=3, previous=1, epoch=1),
        book_event(3, 4, kind=status, previous=2, received=10),
        book_event(4, 7, epoch=2, reset=True, levels=((-1, 100, 5), (1, 95, ahead))),
    ]
    commands = [
        place(10, 2, lots=6, price=100, post_only=True),
        place(11, 8, lots=3, price=price),
    ]
    raw = charged(request(events, commands), 2)
    b = raw.order_bundle
    updated = replace(
        b.instruments[0],
        definition_revision=2,
        minimum_lots=2,
        maximum_lots=5,
        minimum_quote_notional_count=300,
    )
    change = OrderExecutionDefinition(
        event_id=201,
        source_id=77,
        source_sequence=0,
        economic_at=3,
        available_at=5,
        received_at=received,
        binding=updated,
        display_alias="V2",
        price_tick_multiple=5,
    )
    return replace(raw, order_bundle=replace(b, definition_events=(change,)))


@pytest.mark.parametrize("status", ["gap", "market_halt"])
@pytest.mark.parametrize("received", [5, 12])
@pytest.mark.parametrize("price", [100, 101])
@pytest.mark.parametrize("ahead", [1, 4])
def test_ag371_h1_composed_partial_outage_def_grid_shift(
    request, status: str, received: int, price: int, ahead: int
):
    raw = _composed_outage_and_def(status, received, price, ahead)
    out = run(raw)
    (cancel,) = [r for r in reports(out) if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"]
    error = "PRICE_TICK_GRID" if price == 101 else None
    ord11_reasons = [r["reason"] for r in reports(out) if r["order_id"] == 11 and r["reason"]]
    exp_fills = [[10, 100, 2]] + ([] if error else [[11, 100, 3]])
    exp_fee_total = 2 * len(exp_fills)
    exp_avail = 20000 - 200 - 2 - (0 if error else 300 + 2)
    exp_base = 2 + (0 if error else 3)

    got = {
        "cancel_oid_at": [int(cancel["order_id"]), int(cancel["economic_at"])],
        "tick_multiples": out.native.order_execution.definition_tick_multiples.tolist(),
        "ord11_reasons": ord11_reasons,
        "fills": [list(f) for f in fills(out)],
        "quote_bal": [int(balances(out)[0, 0][0]), int(balances(out)[0, 0][1])],
        "base_bal": [int(balances(out)[0, 1][0]), int(balances(out)[0, 1][1])],
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "cancel_oid_at": [10, 5],
        "tick_multiples": [1, 5],
        "ord11_reasons": [error] if error else [],
        "fills": exp_fills,
        "quote_bal": [exp_avail, 0],
        "base_bal": [exp_base, 0],
        "nav_exact": format(Decimal(20000 - exp_fee_total).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["ord11_reasons"] = ["WRONG"]
    assert _first_diff(bad, exp) == "ord11_reasons"

    _record(
        {
            "round": "AG371",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"status": status, "received": received, "price": price, "ahead": ahead},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("status", ["gap", "market_halt"])
@pytest.mark.parametrize("excess", [-1, 1])
def test_ag371_h2_reg_outage_partial_amend_baseline(request, status: str, excess: int):
    full = outage(15, status, 1, max(1, 1 + excess), 4)
    out = _simulate(full)
    qty = min(2, max(0, excess))
    assert fills(out) == [(10, 100, 2)] + ([(10, 100, qty)] if qty else [])
    (row,) = orders(out)
    assert (row["revision_id"], row["working"]) == (2, 2 - qty)
    _record(
        {
            "round": "AG371",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"status": status, "excess": excess},
        }
    )


@pytest.mark.parametrize("price,size,error", [(100, 3, None), (101, 4, "PRICE_TICK_GRID")])
def test_ag371_h2_reg_definition_tick_grid_baseline(request, price: int, size: int, error):
    out = run(rules(price, size, 5))
    assert [r["reason"] for r in reports(out) if r["order_id"] == 11 and r["reason"]] == ([error] if error else [])
    _record(
        {
            "round": "AG371",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"price": price, "size": size},
        }
    )


@pytest.mark.parametrize("quantum,match", [("2", "canonical price/quantity encoding"), ("3", "canonical price/quantity encoding"), ("0.5", "OFF_GRID")])
def test_ag371_h3_definition_rescale_and_off_grid_rejected(request, quantum: str, match: str):
    with pytest.raises(ValueError, match=match):
        run(rules(100, 3, 9, quantum=quantum))
    _record(
        {
            "round": "AG371",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"quantum": quantum},
            "expected": match,
        }
    )
