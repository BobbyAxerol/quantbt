"""AG511. Retry and conflict around modeled settlement and a fixing."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionCommand
from tests.q12116.test_retry_modeled_settlement import (
    _simulate,
    balances,
    book,
    commands,
    reports,
    restart,
    retry,
)

SEED = 20261511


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


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("clip", [1, 2])
@pytest.mark.parametrize("action", ["cancel", "amend"])
@pytest.mark.parametrize("cut", [8, 12])
def test_ag511_h1a_retry_before_and_after_fixing(
    request, side: int, clip: int, action: str, cut: int
):
    single = _simulate(book(side, clip, action, repeat=False))
    out = restart(book(side, clip, action, cut=cut), book(side, clip, action))
    assert reports(out) == reports(single)
    assert len(commands(out)) == 2
    fills = [r for r in reports(out) if r["report_kind"] == 3]
    fixing = 1 + clip
    total = {"cancel": fixing, "amend": 4}[action]
    exp_fills = [[6, 12, 10, 1], [9, 15, 10, 1]]
    if total > fixing:
        exp_fills.append([17, 23, 30, 2] if action == "amend" else [17, 23, 10, 1])
    got_fills = [
        [int(r["economic_at"]), int(r["received_at"]), int(r["command_id"]), int(r["revision_id"])]
        for r in fills
    ]
    assert got_fills == exp_fills
    got_fees = sum(out.native.order_execution.report_fee_counts.tolist())
    assert got_fees == total
    (unit,) = out.native.risk_summary()["actual"]["units"]
    assert unit["position_lots"] == [[0, side * total]]
    assert unit["initial_margin"] == 20 * total
    exp_cash = 20000 - total - side * fixing
    got_cash = list(balances(out)[0, 1][:2])
    assert got_cash == [exp_cash, 0]
    assert int(out.nav) == exp_cash
    _record(
        {
            "round": "AG511",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "clip": clip, "action": action, "cut": cut},
            "clock": {"fill1": 6, "fill2": 9, "fixing": 10, "cut": cut, "fill2_receipt": 15},
            "currency": "minor_units_int",
            "got": {"fills": got_fills, "fees": got_fees, "cash": got_cash, "cmd_count": len(commands(out))},
            "exp": {"fills": exp_fills, "fees": total, "cash": [exp_cash, 0], "cmd_count": 2},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("action", ["cancel", "amend"])
def test_ag511_h1b_repeat_vs_single_cold_restore_and_mutation(
    request, side: int, action: str
):
    single = _simulate(book(side, 1, action, repeat=False))
    cold = restart(book(side, 1, action, cut=11, repeat=True), book(side, 1, action, repeat=True))
    assert reports(cold) == reports(single)
    got_cash = list(balances(cold)[0, 1][:2])
    exp_cash = [20000 - (2 if action == "cancel" else 4) - side * 2, 0]
    assert got_cash == exp_cash
    mutated = deepcopy(got_cash)
    mutated[0] += 1
    diff = _first_diff(mutated, exp_cash)
    assert diff
    _record(
        {
            "round": "AG511",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "action": action, "cut": 11},
            "clock": {"fixing": 10, "cut": 11},
            "currency": "minor_units_int",
            "got": {"cash": got_cash, "mutation_diff": diff},
            "exp": {"cash": exp_cash},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
def test_ag511_h2_regression_below_filled(request, side: int):
    single = _simulate(book(side, 1, "below_filled", repeat=False))
    out = restart(book(side, 1, "below_filled", cut=15), book(side, 1, "below_filled"))
    assert reports(out) == reports(single)
    got_fees = sum(out.native.order_execution.report_fee_counts.tolist())
    assert got_fees == 5
    got_cash = list(balances(out)[0, 1][:2])
    assert got_cash == [20000 - 5 - side * 2, 0]
    _record(
        {
            "round": "AG511",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"side": side, "clip": 1, "action": "below_filled"},
            "clock": {"cut": 15},
            "currency": "minor_units_int",
            "got": {"fees": got_fees, "cash": got_cash},
            "exp": {"fees": 5, "cash": [20000 - 5 - side * 2, 0]},
        }
    )


@pytest.mark.parametrize("field", ["demand_count", "price_ticks"])
def test_ag511_h3_guard_mutated_retry_same_id(request, field: str):
    raw = book(1, 1, "amend", repeat=False)
    b = raw.financial.order_bundle
    order, update = b.scheduled_commands
    mutated_cmd = replace(
        update.command,
        **({field: 3} if field == "demand_count" else {field: 101}),
    )
    bad_retry = replace(retry(update, 51, 8), command=mutated_cmd)
    bad = replace(
        raw,
        financial=replace(
            raw.financial,
            order_bundle=replace(b, scheduled_commands=(order, update, bad_retry)),
        ),
    )
    with pytest.raises((ValueError, RuntimeError)) as exc:
        _simulate(bad)
    _record(
        {
            "round": "AG511",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"mutated_field": field},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"error_type": type(exc.value).__name__, "error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
