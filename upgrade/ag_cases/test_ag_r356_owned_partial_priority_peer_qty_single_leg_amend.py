"""AG356 independent audit: Owned partial priority — two owners share a symbol
and the SAME group spelling (`group_id="book"`). After partial TP (`2` of `4` on
`"a"`), varies ONLY peer `"b"`'s opening lot size (`peer_qty in (1, 3)`), which
child leg `"a"` amends (`leg in (0, 1)`), `side in (1, -1)`, `version in (4, 5)`,
and `backend in ("python", "rust")`. Independently records actual `fills`
(including actual `order_id`s, `strategy_id`s, signed qtys, prices, fees),
per-owner fee totals, positions, and equity, plus real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (32 cases): backend in ("python", "rust"), version in (4, 5),
    side in (1, -1), peer_qty in (1, 3), leg in (0, 1).
    Only `"a"`'s amended stop executes on bar 5 at `stop`; `"b"` holds and exits
    at bar 6 `later`. Verifies exact `order_id`s, `strategy_id`s, fees, and equity.
  - H2 [regression, ENGINE] (4 cases): `test_revise_after_profit_only_on_eligible_inventory`
    subset (backend in ("python", "rust"), version=4, side=1, partial=2, leg in (0, 1), action="amend").
  - H3 [new, GUARD] (2 cases): non-owner `"b"` amending `"a"`'s child (`group_id="book"`)
    is rejected with `reject_code == 11` (`STRATEGY_INVENTORY_LIFECYCLE_OWNER_CONFLICT`)
    and `"a"` exits at bar 6 `later` rather than bar 5 `stop` (version in (4, 5), rust).

Seed: 20261356.
Route: event_driven_chronological (V4/V5, python & rust).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import OrderAction, OrderCommand, OrderSide
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids
from tests.q12116.test_r3_b_chronology import FLAT, _command, _market, _run

SEED = 20261356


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
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("peer_qty", [1, 3])
@pytest.mark.parametrize("leg", [0, 1])
def test_ag356_h1_owned_partial_peer_qty_and_single_leg_amend(
    request, backend: str, version: int, side: int, peer_qty: int, leg: int
):
    entry = OrderSide.BUY if side == 1 else OrderSide.SELL
    basis = 100 - 4 * side
    scale = 100 - 8 * side
    profit = basis * (1 + side * 0.25)
    stop = basis * (1 - side / 16)
    later = 100 - 30 * side
    frame = _market(FLAT, FLAT, (scale,) * 4, (profit,) * 4, FLAT, (stop,) * 4, (later,) * 4, FLAT)
    first = _command(
        frame, 1, "A", side=entry, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(
        first, order_id="B", qty=peer_qty, strategy_id="b",
        owned_protection=OwnedProtectionV2(0.4, 0.25),
    )
    tp_id, sl_id, _ = protection_ids(first)
    target = (tp_id, sl_id)[leg]
    change = OrderCommand(
        timestamp=frame.index[4], symbol="X", target_order_id=target,
        strategy_id="a", group_id="book", action=OrderAction.AMEND,
        owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    assert first.group_id == peer.group_id == add.group_id == change.group_id == "book"
    assert peer.qty == peer_qty and first.qty == add.qty == 2
    assert change.target_order_id == target and change.strategy_id == "a"

    cap = (0, 8, 2, 2, 8, 8, 10, 10)
    out = _run(frame, [first, peer, add, change], version, backend, capacity=cap, fee=1 / 256)

    actual_fills = [
        [str(f.order_id), str(f.metadata["strategy_id"]), float(f.signed_qty), float(f.price)]
        for f in out.fills
    ]
    fee_a = sum(float(f.fee) for f in out.fills if f.metadata["strategy_id"] == "a")
    fee_b = sum(float(f.fee) for f in out.fills if f.metadata["strategy_id"] == "b")
    exp_fills = [
        ["A", "a", float(2 * side), 100.0],
        ["B", "b", float(peer_qty * side), 100.0],
        ["A2", "a", float(2 * side), float(scale)],
        [tp_id, "a", float(-2 * side), float(profit)],
        [sl_id, "a", float(-2 * side), float(stop)],
        [protection_ids(peer)[1], "b", float(-peer_qty * side), float(later)],
    ]
    exp_fee_a = sum(abs(q) * p for _, s, q, p in exp_fills if s == "a") / 256.0
    exp_fee_b = sum(abs(q) * p for _, s, q, p in exp_fills if s == "b") / 256.0
    exp_eq = 1000.0 - sum(q * p for _, _, q, p in exp_fills) - (exp_fee_a + exp_fee_b)

    got = {
        "fills": actual_fills,
        "positions": [float(x) for x in out.positions.iloc[:, 0].tolist()],
        "fee_a": round(fee_a, 12),
        "fee_b": round(fee_b, 12),
        "total_fee": round(float(out.fees.sum()), 12),
        "equity": round(float(out.equity.iloc[-1]), 12),
    }
    exp = {
        "fills": exp_fills,
        "positions": [
            0.0, float((2 + peer_qty) * side), float((4 + peer_qty) * side),
            float((2 + peer_qty) * side), float((2 + peer_qty) * side),
            float(peer_qty * side), 0.0, 0.0,
        ],
        "fee_a": round(exp_fee_a, 12),
        "fee_b": round(exp_fee_b, 12),
        "total_fee": round(exp_fee_a + exp_fee_b, 12),
        "equity": round(exp_eq, 12),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][4][0] = protection_ids(peer)[1]
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG356",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "backend": backend,
                "version": version,
                "side": side,
                "peer_qty": peer_qty,
                "leg": leg,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("leg", [0, 1])
def test_ag356_h2_reg_revise_after_profit_subset(request, backend: str, leg: int):
    basis, scale, profit, stop, later = 96, 92, 120.0, 90.0, 70.0
    frame = _market(FLAT, FLAT, (scale,) * 4, (profit,) * 4, FLAT, (stop,) * 4, (later,) * 4, FLAT)
    first = _command(
        frame, 1, "A", side=OrderSide.BUY, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(first, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25))
    target = protection_ids(first)[leg]
    change = OrderCommand(
        timestamp=frame.index[4], symbol="X", target_order_id=target,
        strategy_id="a", group_id="book", action=OrderAction.AMEND,
        owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    out = _run(frame, [first, peer, add, change], 4, backend, capacity=(0, 4, 2, 2, 4, 4, 6, 6), fee=1 / 256)
    tp_id, sl_id, _ = protection_ids(first)
    assert [(f.order_id, f.metadata["strategy_id"], f.signed_qty, f.price) for f in out.fills] == [
        ("A", "a", 2.0, 100.0), ("B", "b", 2.0, 100.0), ("A2", "a", 2.0, 92.0),
        (tp_id, "a", -2.0, 120.0), (sl_id, "a", -2.0, 90.0), (protection_ids(peer)[1], "b", -2.0, 70.0),
    ]
    _record(
        {
            "round": "AG356",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "leg": leg},
        }
    )


@pytest.mark.parametrize("version", [4, 5])
def test_ag356_h3_non_owner_amend_same_group_rejected(request, version: int):
    frame = _market(FLAT, FLAT, (92,) * 4, (120,) * 4, FLAT, (90,) * 4, (70,) * 4, FLAT)
    first = _command(
        frame, 1, "A", side=OrderSide.BUY, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(first, order_id="B", qty=1, strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25))
    target = protection_ids(first)[0]
    chg_b = OrderCommand(
        timestamp=frame.index[4], symbol="X", target_order_id=target,
        strategy_id="b", group_id="book", action=OrderAction.AMEND,
        owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    out = _run(frame, [first, peer, add, chg_b], version, "rust", capacity=(0, 6, 2, 2, 6, 6, 8, 8), fee=1 / 256)
    outcomes = out.metadata["chronological_command_outcomes_v1"]
    bad_rows = outcomes[outcomes["reject_code"] != 0]
    assert bad_rows["reject_code"].tolist() == [11]
    assert bad_rows["reject_reason"].tolist() == ["STRATEGY_INVENTORY_LIFECYCLE_OWNER_CONFLICT"]
    sl_a = [f for f in out.fills if f.order_id == protection_ids(first)[1]]
    assert len(sl_a) == 1 and sl_a[0].price == 70.0
    _record(
        {
            "round": "AG356",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"version": version},
            "expected": "reject_code=11",
        }
    )
