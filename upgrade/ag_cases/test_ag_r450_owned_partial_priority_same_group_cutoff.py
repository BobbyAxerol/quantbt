"""AG450. Protect each owner after same-time edits and a capacity-limited stop."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

SEED = 20261450
FEE_RATE = 1 / 256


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


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("send_order", ["a_first", "b_first"])
@pytest.mark.parametrize("depth5", [1, 2])
@pytest.mark.parametrize("group_b", ["book", "book_b"], ids=["same_group", "diff_group"])
def test_ag450_h1_same_group_amend_cancel_same_cutoff_depth1_2(
    request, backend: str, version: int, send_order: str, depth5: int, group_b: str
):
    side = 1
    partial = 1
    basis = 96.0
    scale = 92.0
    profit = basis * 1.25  # 120.0
    stop = basis * (1 - 1 / 16)  # 90.0
    later = 70.0
    frame = _market(
        FLAT, FLAT, (scale,) * 4, (profit,) * 4, FLAT, (stop,) * 4, (later,) * 4, FLAT
    )
    first = _command(
        frame, 1, "A", side=OrderSide.BUY, qty=2,
        strategy_id="a", group_id="book", owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(
        first, order_id="B", strategy_id="b", group_id=group_b,
        owned_protection=OwnedProtectionV2(0.4, 0.25),
    )
    amend_a = OrderCommand(
        timestamp=frame.index[4], symbol="X",
        target_order_id=protection_ids(first)[1],
        strategy_id="a", group_id="book",
        action=OrderAction.AMEND,
        owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    cancel_b = OrderCommand(
        timestamp=frame.index[4], symbol="X",
        target_order_id=protection_ids(peer)[0],
        strategy_id="b", group_id=group_b,
        action=OrderAction.CANCEL,
    )
    pair = [amend_a, cancel_b] if send_order == "a_first" else [cancel_b, amend_a]
    out = _run(
        frame, [first, peer, add, *pair], version, backend,
        capacity=(0, 4, 2, partial, 4, depth5, 6, 6), fee=FEE_RATE,
    )

    # Owner "a" holds 4 - partial = 3 lots after bar 3 partial profit.
    # Bar 5 hits "a"'s amended stop (90.0) with depth5 in (1, 2) -> "a" exits depth5 @ 90.0,
    # leaving (3 - depth5) for "a" and 2 for "b" -> both exit bar 6 @ 70.0!
    exp_a_b5 = depth5
    exp_a_b6 = 3 - depth5
    exp_fills = [
        ["a", 2, 100.0],
        ["b", 2, 100.0],
        ["a", 2, scale],
        ["a", -partial, profit],
        ["a", -exp_a_b5, stop],
        ["a", -exp_a_b6, later],
        ["b", -2, later],
    ]
    exp_fees = sum(abs(q) * p for _, q, p in exp_fills) * FEE_RATE
    exp_eq = 1000.0 - sum(q * p for _, q, p in exp_fills) - exp_fees

    # Track per-owner net inventory never goes negative:
    inv = {"a": 0, "b": 0}
    for f in out.fills:
        inv[f.metadata["strategy_id"]] += int(f.signed_qty)
        assert inv["a"] >= 0 and inv["b"] >= 0
    assert inv == {"a": 0, "b": 0}

    got = {
        "fills": [[f.metadata["strategy_id"], int(f.signed_qty), float(f.price)] for f in out.fills],
        "positions": [int(x) for x in out.positions.iloc[:, 0].tolist()],
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "positions": [0, 4, 6, 6 - partial, 6 - partial, 6 - partial - exp_a_b5, 0, 0],
        "fees": exp_fees,
        "equity": exp_eq,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG450", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"backend": backend, "version": version, "send_order": send_order, "depth5": depth5, "group_b": group_b},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
def test_ag450_h2_reg_amend_leg1_partial2_baseline(request, backend: str, version: int):
    frame = _market(FLAT, FLAT, (92,) * 4, (120,) * 4, FLAT, (90,) * 4, (70,) * 4, FLAT)
    first = _command(
        frame, 1, "A", side=OrderSide.BUY, qty=2,
        strategy_id="a", group_id="book", owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(first, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25))
    change = OrderCommand(
        timestamp=frame.index[4], symbol="X", target_order_id=protection_ids(first)[1],
        strategy_id="a", group_id="book", action=OrderAction.AMEND,
        owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    out = _run(frame, [first, peer, add, change], version, backend, capacity=(0, 4, 2, 2, 4, 4, 6, 6), fee=FEE_RATE)
    assert [(f.metadata["strategy_id"], f.signed_qty, f.price) for f in out.fills] == [
        ("a", 2, 100), ("b", 2, 100), ("a", 2, 92), ("a", -2, 120), ("a", -2, 90), ("b", -2, 70),
    ]
    _record({
        "round": "AG450", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"backend": backend, "version": version},
    })


@pytest.mark.parametrize("mutation", ["cross_owner_leak", "overfill_owner_a"])
def test_ag450_h3_negative_oracle_mutations(request, mutation: str):
    exp = {
        "fills": [["a", 2, 100.0], ["b", 2, 100.0], ["a", 2, 92.0], ["a", -1, 120.0],
                  ["a", -2, 90.0], ["a", -1, 70.0], ["b", -2, 70.0]],
    }
    bad = deepcopy(exp)
    if mutation == "cross_owner_leak":
        bad["fills"][4][0] = "b"
    else:
        bad["fills"][4][1] = -4
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG450", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
