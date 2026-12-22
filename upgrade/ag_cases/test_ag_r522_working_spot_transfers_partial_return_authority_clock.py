"""AG522. Separate physical spot inventory transfers from permission to use old prints."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.q12116.test_working_spot_transfers import (
    _simulate,
    account,
    balances,
    change,
    fills,
    reconcile,
    replay,
    transfer,
    view,
)

SEED = 20261522


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("kind", ["credit", "return"])
@pytest.mark.parametrize("amount", [1, 3])
@pytest.mark.parametrize("cut", [6, 12])
def test_ag522_h1a_partial_return_credit_authority(
    request, route: str, kind: str, amount: int, cut: int
):
    raw = change(route, kind, amount)
    credited = kind == "credit"
    moved = amount if credited else 0
    before = _simulate(view(raw, 6))
    reconcile(before, sold=2, locked=0, pending=4, sender=int(credited))
    out = replay(raw, cut)
    avail = (6 if credited else 2) + amount
    got_fills = [list(x) for x in fills(out)]
    exp_fills = [[12, 101, 2], [12, 101, avail]]
    assert got_fills == exp_fills
    reconcile(
        out, sold=2 + avail, locked=0, pending=4 - amount,
        sender=int(credited), own=8 + moved, peer=6 - moved,
    )
    times = out.native.order_execution.account_report_times.reshape(-1, 3).tolist()
    assert times.count([7, 7, 12]) == 1
    _record(
        {
            "round": "AG522",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"route": route, "kind": kind, "amount": amount, "cut": cut},
            "clock": {"req_at": 2, "auth_at": 7, "cut": cut},
            "currency": "minor_units_int",
            "got": {
                "fills": got_fills,
                "owner0_base": list(balances(out)[0, 1][:2]),
                "owner1_base": list(balances(out)[1, 1][:2]),
            },
            "exp": {"fills": exp_fills, "sold_total": 2 + avail},
        }
    )


@pytest.mark.parametrize("kind", ["credit", "return"])
@pytest.mark.parametrize("economic", [6, 8])
def test_ag522_h1b_old_vs_new_print_authority_clock_and_mutation(
    request, kind: str, economic: int
):
    raw_6 = change("depth", kind, 4, late=6)
    raw_8 = change("depth", kind, 4, late=8)
    assert raw_6.order_bundle.liquidity_bundle.events != raw_8.order_bundle.liquidity_bundle.events
    raw = raw_6 if economic == 6 else raw_8
    out = replay(raw, 7)
    extra = 4 if kind == "credit" else 0
    second = 6 + extra if economic > 7 else 0
    exp_fills = [[12, 101, 2]] + ([[12, 101, second]] if second else [])
    got_fills = [list(x) for x in fills(out)]
    assert got_fills == exp_fills
    reconcile(out, sold=2 + second, own=8 + extra, peer=6 - extra)
    mutated = deepcopy(got_fills)
    mutated[0][2] += 1
    diff = _first_diff(mutated, exp_fills)
    assert diff
    _record(
        {
            "round": "AG522",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"kind": kind, "print_econ": economic},
            "clock": {"auth_at": 7, "print_econ": economic, "cut": 7},
            "currency": "minor_units_int",
            "got": {"fills": got_fills, "post_cut_inputs_differ": True, "mutation_diff": diff},
            "exp": {"fills": exp_fills},
        }
    )


@pytest.mark.parametrize("credit_first", [True, False])
def test_ag522_h2_regression_partial_credit_and_refund(request, credit_first: bool):
    parts = [("credit", 2), ("return", 3)]
    if not credit_first:
        parts.reverse()
    raw = account(
        "depth",
        events=(
            transfer(71, 2, "request", (1, 0, 1, 5), cost=2),
            *(transfer(72 + i, 7 + i, kind, (71, amount)) for i, (kind, amount) in enumerate(parts)),
        ),
    )
    out = replay(raw, 12)
    assert fills(out) == [(12, 101, 2), (12, 101, 8)]
    reconcile(out, sold=10, own=10, peer=4, sender=1, cash_fee=2)
    _record(
        {
            "round": "AG522",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"credit_first": credit_first},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"fills": [list(x) for x in fills(out)], "cash_fee": 2},
            "exp": {"fills": [[12, 101, 2], [12, 101, 8]]},
        }
    )


@pytest.mark.parametrize("guard", ["fee_exceeds_spendable", "over_settle_principal"])
def test_ag522_h3_guard_transfer_limits(request, guard: str):
    if guard == "fee_exceeds_spendable":
        move = replace(transfer(71, 6, "request", (0, 1, 1, 2)), fees=((1, 3, 911),))
        raw = account("depth", demand=4, events=(move,))
        with pytest.raises(ValueError, match="InsufficientSpendable") as exc:
            _simulate(view(raw, 20))
    else:
        raw = account(
            "depth",
            events=(
                transfer(71, 2, "request", (1, 0, 1, 4)),
                transfer(72, 7, "credit", (71, 3)),
                transfer(73, 8, "return", (71, 2)),
            ),
        )
        with pytest.raises(ValueError, match="partial transfer count") as exc:
            _simulate(view(raw, 20))
    _record(
        {
            "round": "AG522",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
