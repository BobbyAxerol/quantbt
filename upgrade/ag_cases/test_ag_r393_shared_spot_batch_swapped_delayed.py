"""AG393. Unequal sales and delayed receipts in one correction batch."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_recorded_correction_batch import spot_state
from tests.q12116.test_shared_spot_correction_batch import scenario, verify_book
from tests.q12116.test_spot_cross_market_revision_rights import orders, simulate, wallet

SEED = 20261393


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


@pytest.mark.parametrize("a,b", [(1, 3), (3, 1)])
@pytest.mark.parametrize("perm", [(0, 1, 2), (2, 1, 0)])
@pytest.mark.parametrize("late", [11, 12])
@pytest.mark.parametrize("interest", [0, 1])
def test_ag393_h1_swapped_unequal_sellers_with_delayed_receipt(
    request, a: int, b: int, perm: tuple[int, int, int], late: int, interest: int
):
    q = 7 + interest
    fee = 1 if a > b else -1
    out = simulate(scenario(q=q, a=a, b=b, fee=fee, perm=perm, interest=interest, retry=True, late=late))
    verify_book(out, q, a, b, interest)

    left = 2000 - 98 * q + 106 * a
    right = 50 + 123 * b
    held = 7 - a - b
    base = 2 + q - a - b
    got = {
        "wallet": [list(row) for row in wallet(out.native)],
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
        "orders": [[int(r["order_id"]), int(r["filled"]), int(r["working"])] for r in orders(out)],
        "counts": [int(out.native.order_execution.original_fill_count), int(out.native.order_execution.correction_count)],
    }
    exp = {
        "wallet": [[0, left, 0], [1, base - held, held], [2, right, 0]],
        "nav_exact": format(Decimal(left + right + 100 * (base - 2 - interest)).normalize(), "f"),
        "orders": [[10, q, 0], [11, a, 4 - a], [12, b, 3 - b]],
        "counts": [3, 3],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["wallet"][1][2] += 1
    assert _first_diff(bad, exp) == "wallet"

    _record(
        {
            "round": "AG393",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"a": a, "b": b, "perm": list(perm), "late": late, "interest": interest},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("oid", [11, 12])
@pytest.mark.parametrize("cancel_at", [22, 24])
def test_ag393_h2_reg_spend_restored_base_after_cancel(request, oid: int, cancel_at: int):
    raw = scenario(q=8, perm=(0, 1, 2), edits=[(cancel_at, 23 - oid, 0)])
    bund = raw.order_bundle
    sale = bund.recorded_reports[oid - 10]
    qty = 3 if oid == 11 else 2
    quote = 0 if oid == 11 else 2
    op = replace(
        sale.operation, operation_id=40, source_event_id=40, economic_at=23, available_at=23,
        payload=(0, 1, quote, -qty), fees=((quote, qty, 701), (1, 1, 702)),
    )
    finish = replace(
        sale, event_id=330, source_id=330, report_id=130, quantity_lots=qty + 1,
        cumulative_sequence=11, economic_at=23, available_at=23, received_at=31, operation=op,
    )
    req = replace(raw, order_bundle=replace(bund, recorded_reports=(*bund.recorded_reports, finish)))
    if cancel_at > 23:
        with pytest.raises(ValueError, match="exceeds owned base") as exc:
            simulate(req)
        assert exc.value.quantbt_financial_partial.order_execution.correction_count == 3
    else:
        out = simulate(req)
        assert not any(row["working"] for row in orders(out))
    _record(
        {
            "round": "AG393",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"oid": oid, "cancel_at": cancel_at},
        }
    )


@pytest.mark.parametrize("index", [0, 2])
def test_ag393_h3_conflicting_resend_keeps_single_batch(request, index: int):
    raw = scenario(perm=(0, 1, 2), retry=True)
    b = raw.order_bundle
    *prefix, retry = b.recorded_reports
    legs = list(retry.legs)
    (m,) = legs[index].members
    op = m.operation
    legs[index] = replace(
        legs[index],
        members=(replace(m, operation=replace(op, replacement=replace(op.replacement, fees=()))),),
    )
    with pytest.raises(ValueError, match="DuplicateConflict") as exc:
        simulate(replace(raw, order_bundle=replace(b, recorded_reports=(*prefix, replace(retry, legs=tuple(legs))))))
    n = exc.value.quantbt_financial_partial
    assert n.order_execution.correction_count == 3
    assert wallet(n) == [(0, 1224, 0), (1, 4, 5), (2, 173, 0)]
    _record(
        {
            "round": "AG393",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"index": index},
            "expected": "DuplicateConflict_single_batch_preserved",
        }
    )
