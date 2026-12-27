"""AG421 independent audit: Definition queue transition
(`test_definition_queue_transition.py` & `AG371`). Keeps `price=100`, `size=3`,
`price_tick_multiple=5`, shifting ONLY `minimum_quote_notional_count` across
`(299, 300, 301)` when definition revision 2 takes effect at `available_at=5`!
Compares against working order `10` (already filled `2` @ `99` before change,
only `3` leaves canceled with `DEFINITION_CHANGED_CANCEL_ALL`), tests
shifting `received_at in (5, 12)` past order `11` (`t=8`), AND cold restores
both before (`cut=4`) and after (`cut=6`) the definition change!

Hypotheses:
  - H1 [new, ENGINE] (12 cases): min_notional in (299, 300, 301),
    received in (5, 12), cut in (4, 6).
    Verifies cancel leaves only (3 of 5), one-time fee, exact cash refund,
    order 11 rejection reason (`None` for 299/300, `NOTIONAL_MINIMUM` for 301),
    exact fills, balances, normalized `Decimal` NAV, and cold restore parity!
  - H2 [regression, ENGINE] (4 cases): reference `test_definition_cancel_releases_only_leaves`
    subset (received in (5, 12), (price, size, error) in ((100, 2, 'NOTIONAL_MINIMUM'), (100, 3, None))).
  - H3 [new, GUARD] (2 cases): `min_notional=301` rejects `3 @ 100` (`300 < 301`)
    with `NOTIONAL_MINIMUM` and zero order-11 fill/fee across `received in (5, 12)`.

Seed: 20261421.
Route: NativeFinancialStreamSessionV2 / definition queue transition.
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
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_fee_tier_working_cash import restore
from tests.q12116.test_modeled_opportunity_eligibility import _audited, _simulate
from tests.q12116.test_order_depth_cash_path import charged

SEED = 20261421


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


def _rules_notional(min_notional: int, received: int, size: int = 3, price: int = 100):
    raw = charged(
        request(
            [
                book_event(1, 1, levels=((-1, 99, 2),)),
                book_event(2, 7, epoch=2, reset=True, levels=((-1, 100, 10),)),
            ],
            [place(10, 2, lots=5, price=100), place(11, 8, lots=size, price=price)],
        ),
        2,
    )
    b = raw.order_bundle
    updated = replace(
        b.instruments[0],
        definition_revision=2,
        quantity_quantum="1",
        minimum_lots=2,
        maximum_lots=5,
        minimum_quote_notional_count=min_notional,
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


@pytest.mark.parametrize("min_notional", [299, 300, 301])
@pytest.mark.parametrize("received", [5, 12])
@pytest.mark.parametrize("cut", [4, 6])
def test_ag421_h1_notional_299_300_301_received_shift_and_restore(
    request, min_notional: int, received: int, cut: int
):
    raw = _rules_notional(min_notional, received, size=3, price=100)
    full = _audited(raw, 20)
    direct = _simulate(full)
    cold = restore(_audited(raw, cut), full)
    assert reports(direct) == reports(cold)

    rejected = 300 < min_notional
    (cancel,) = [r for r in reports(cold) if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"]
    o11_reasons = [r["reason"] for r in reports(cold) if r["order_id"] == 11 and r["reason"]]
    exp_fills = [[10, 99, 2]] + ([] if rejected else [[11, 100, 3]])
    exp_cash = 19800 - (0 if rejected else 302)
    exp_base = 2 + (0 if rejected else 3)
    exp_nav = 20000 - (0 if rejected else 2)

    got = {
        "cancel_oid_at": [int(cancel["order_id"]), int(cancel["economic_at"])],
        "o11_reasons": o11_reasons,
        "def_ids": list(cold.native.order_execution.definition_ids.tolist()),
        "def_ticks": list(cold.native.order_execution.definition_tick_multiples.tolist()),
        "fills": [list(x) for x in fills(cold)],
        "fees": list(cold.native.order_execution.report_fee_counts.tolist()),
        "cash_bal": [int(x) for x in balances(cold)[0, 0][:2]],
        "base_bal": [int(x) for x in balances(cold)[0, 1][:2]],
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
    }
    exp = {
        "cancel_oid_at": [10, 5],
        "o11_reasons": ["NOTIONAL_MINIMUM"] if rejected else [],
        "def_ids": [1, 2],
        "def_ticks": [1, 5],
        "fills": exp_fills,
        "fees": [2] if rejected else [2, 2],
        "cash_bal": [exp_cash, 0],
        "base_bal": [exp_base, 0],
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cancel_oid_at"][1] += 1
    assert bad["nav_exact"] == got["nav_exact"]
    assert _first_diff(bad, exp) == "cancel_oid_at"

    _record(
        {
            "round": "AG421",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"min_notional": min_notional, "received": received, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("received", [5, 12])
@pytest.mark.parametrize("size,error", [(2, "NOTIONAL_MINIMUM"), (3, None)])
def test_ag421_h2_reg_definition_cancel_baseline(request, received: int, size: int, error):
    out = run(_rules_notional(300, received, size=size, price=100))
    assert [r["reason"] for r in reports(out) if r["order_id"] == 11 and r["reason"]] == ([error] if error else [])
    _record(
        {
            "round": "AG421",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"received": received, "size": size},
        }
    )


@pytest.mark.parametrize("received", [5, 12])
def test_ag421_h3_notional_301_rejects_300_order_with_zero_fee(request, received: int):
    out = run(_rules_notional(301, received, size=3, price=100))
    assert fills(out) == [(10, 99, 2)]
    assert [r["reason"] for r in reports(out) if r["order_id"] == 11 and r["reason"]] == ["NOTIONAL_MINIMUM"]
    assert out.native.order_execution.report_fee_counts.tolist() == [2]
    _record(
        {
            "round": "AG421",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"received": received},
            "expected": "notional_301_rejects_300_order_single_fee",
        }
    )
