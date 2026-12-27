"""AG462. Separate grid validation at placement from amendment and reserve cancellation."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.q12116.test_definition_fee_collision import reconcile, transition
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261462


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


@pytest.mark.parametrize("source", [9, 10, 11])
@pytest.mark.parametrize("price", [100, 101])
@pytest.mark.parametrize("fee_at", [8, 10])
@pytest.mark.parametrize("cut", [8, 11])
def test_ag462_h1_order_grid_and_fee_clocks_never_reprice_fill1(
    request, source: int, price: int, fee_at: int, cut: int
):
    raw = transition(price=price, source=source, fee_at=fee_at)
    out = replay(raw, cut)
    first = 11 if source >= 10 else 13
    ids = [14, 15] if price == 100 else [15]
    times = [first, 13][: len(ids)]
    rows = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(r["order_id"], r["economic_at"], r["received_at"]) for r in rows] == [
        (10, 5, 9),
        *((i, t, t + 4) for i, t in zip(ids, times, strict=True)),
    ]
    assert [
        r["reason"] for r in reports(out) if r["order_id"] == 14 and r["reason"]
    ] == ([] if price == 100 else ["PRICE_TICK_GRID"])
    fees = [3] + [1 if t >= fee_at else 3 for t in times]
    n = len(fees)
    assert out.native.order_execution.report_fee_counts.tolist() == fees
    assert out.native.order_execution.fee_volume_counts.tolist() == [100 * n]
    assert balances(out)[0, 0][:2] == (600 - 100 * n - sum(fees), 0)
    assert balances(out)[0, 1][:2] == (n, 0)
    assert out.nav == 600 - sum(fees)
    _record({
        "round": "AG462", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"source": source, "price": price, "fee_at": fee_at, "cut": cut},
        "got": {"fees": fees, "nav": int(out.nav), "fill_ids": [r["order_id"] for r in rows]},
    })


@pytest.mark.parametrize("effect", [7, 8, 9])
@pytest.mark.parametrize("received", [8, 14])
@pytest.mark.parametrize("opening", [204, 306])
def test_ag462_h2_amend_remainder_around_definition_change(
    request, effect: int, received: int, opening: int
):
    raw = transition(action="amend", effect=effect, received=received, opening=opening, late=True)
    out = replay(raw, 8)
    reconcile(out, [(10, 100, 1), (14, 100, 1), (15, 100, 1)])
    old = next(r for r in orders(out) if r["order_id"] == 10)
    edited = effect == 7
    assert old["filled"] == 103 and old["actual_fill_lots"] == 1
    assert old["revision_id"] == 1 + int(edited)
    assert old["terminal_remainder"] == (405 if edited else opening) - 103
    assert old["working"] == 0 and old["reservation_id"] is None
    history = [r for r in reports(out) if r["order_id"] == 10]
    assert [(r["economic_at"], r["received_at"]) for r in history if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"] == [
        (8, max(received, 12))
    ]
    assert [r["economic_at"] for r in history if r["reason"] == "ORDER_ALREADY_TERMINAL"] == (
        [effect] if effect >= 8 else []
    )
    prefix = _simulate(view(raw, 8))
    reconcile(prefix, [(10, 100, 1)])
    _record({
        "round": "AG462", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"effect": effect, "received": received, "opening": opening},
        "got": {"edited": edited, "terminal_remainder": int(old["terminal_remainder"])},
    })


@pytest.mark.parametrize("effect", [7, 9])
def test_ag462_h3_reg_cancel_remainder_baseline(request, effect: int):
    raw = transition(action="cancel", effect=effect, received=14, opening=204, late=True)
    out = replay(raw, 9)
    reconcile(out, [(10, 100, 1), (14, 100, 1), (15, 100, 1)])
    history = [r for r in reports(out) if r["order_id"] == 10]
    cancelled = [r for r in history if r["reason"] == "DEFINITION_CHANGED_CANCEL_ALL"]
    assert len(cancelled) == (0 if effect == 7 else 1)
    _record({
        "round": "AG462", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"effect": effect},
    })
