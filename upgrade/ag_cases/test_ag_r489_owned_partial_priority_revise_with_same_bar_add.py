"""AG489. Observed owner fills and lifecycle. Empty reject_rows cannot attest reason codes."""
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

SEED = 20261489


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


def _setup_same_bar(side: int, refill: bool, leg: int = 0, *, order_mode: str = "add_then_amend", later_offset: int = 30):
    entry = OrderSide.BUY if side == 1 else OrderSide.SELL
    basis = 100 - 4 * side
    scale = 100 - 8 * side
    profit = basis * (1 + side * 0.25)
    stop_new = basis * (1 - side / 16)
    later = 100 - later_offset * side
    frame = _market(
        FLAT,
        FLAT,
        (scale,) * 4,
        (profit,) * 4,
        (basis,) * 4,
        (basis,) * 4,
        (stop_new,) * 4,
        (later,) * 4,
    )
    old_pol = OwnedProtectionV2(0.25, 0.25, refill_after_partial_tp=refill)
    new_pol = OwnedProtectionV2(0.3, 1 / 16, refill_after_partial_tp=refill)
    first = _command(
        frame, 1, "A", side=entry, qty=2, strategy_id="a", group_id="book", owned_protection=old_pol
    )
    peer = replace(
        first, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25)
    )
    add1 = replace(first, timestamp=frame.index[2], order_id="A2")
    add2_pol = new_pol if order_mode == "amend_then_add_new" else old_pol
    add2 = replace(first, timestamp=frame.index[4], order_id="A3", owned_protection=add2_pol)
    target = protection_ids(first)[leg]
    change = OrderCommand(
        timestamp=frame.index[4],
        symbol="X",
        target_order_id=target,
        strategy_id="a",
        group_id="book",
        action=OrderAction.AMEND,
        owned_protection=new_pol,
    )
    cmds = [first, peer, add1]
    if order_mode == "add_then_amend":
        cmds.extend([add2, change])
    else:
        cmds.extend([change, add2])
    return frame, cmds, dict(basis=basis, scale=scale, profit=profit, stop_new=stop_new, later=later, target=target)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("refill", [True, False])
def test_ag489_h1a_revise_same_bar_as_add2_before_vs_after_receipt(
    request, backend: str, version: int, side: int, refill: bool
):
    frame, cmds, px = _setup_same_bar(side, refill, leg=0, order_mode="add_then_amend")
    out = _run(frame, cmds, version, backend, capacity=(0, 4, 2, 1, 4, 4, 6, 6), fee=1 / 256)
    got_fills = [[f.metadata["strategy_id"], float(f.signed_qty), float(f.price)] for f in out.fills]
    exp_fills = [
        ["a", 2.0 * side, 100.0],
        ["b", 2.0 * side, 100.0],
        ["a", 2.0 * side, float(px["scale"])],
        ["a", -1.0 * side, float(px["profit"])],
    ]
    if refill:
        exp_fills.append(["a", 2.0 * side, float(px["basis"])])
        exp_fills.append(["a", -5.0 * side, float(px["stop_new"])])
    else:
        exp_fills.append(["a", -3.0 * side, float(px["stop_new"])])
    exp_fills.append(["b", -2.0 * side, float(px["later"])])
    assert got_fills == exp_fills

    # Position snapshot reflects post-bar-close state; both V4 (bar 4 open) and
    # V5 (bar 4 close ingress) carry 7*side at end of bar 4 when refill=True.
    pos = [float(x) for x in out.positions.iloc[:, 0].tolist()]
    if refill:
        exp_pos = [
            0.0,
            4.0 * side,
            6.0 * side,
            5.0 * side,
            7.0 * side,
            7.0 * side,
            2.0 * side,
            0.0,
        ]
    else:
        exp_pos = [0.0, 4.0 * side, 6.0 * side, 5.0 * side, 5.0 * side, 5.0 * side, 2.0 * side, 0.0]
    assert pos == exp_pos

    exp_fees = sum(abs(q) * p for _, q, p in exp_fills) / 256.0
    exp_equity = 1000.0 - sum(q * p for _, q, p in exp_fills) - exp_fees
    got_fees = float(out.fees.sum())
    got_equity = float(out.equity.iloc[-1])
    assert got_fees == exp_fees
    assert got_equity == exp_equity
    _record(
        {
            "round": "AG489",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"backend": backend, "version": version, "side": side, "refill": refill},
            "clock": {"version": version, "add2_bar": 4, "amend_bar": 4, "stop_bar": 6},
            "currency": "quote_float_dyadic",
            "got": {"fills": got_fills, "positions": pos, "fees": got_fees, "equity": got_equity},
            "exp": {"fills": exp_fills, "positions": exp_pos, "fees": exp_fees, "equity": exp_equity},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("leg", [0, 1])
def test_ag489_h1b_add_amend_ordering_future_invariance_and_mutation(
    request, backend: str, side: int, leg: int
):
    frame_a, cmds_a, px = _setup_same_bar(side, True, leg=leg, order_mode="add_then_amend", later_offset=30)
    frame_b, cmds_b, _ = _setup_same_bar(side, True, leg=leg, order_mode="amend_then_add_new", later_offset=30)
    frame_f, cmds_f, _ = _setup_same_bar(side, True, leg=leg, order_mode="add_then_amend", later_offset=40)
    out_a = _run(frame_a, cmds_a, 4, backend, capacity=(0, 4, 2, 1, 4, 4, 6, 6), fee=1 / 256)
    out_b = _run(frame_b, cmds_b, 4, backend, capacity=(0, 4, 2, 1, 4, 4, 6, 6), fee=1 / 256)
    out_f = _run(frame_f, cmds_f, 4, backend, capacity=(0, 4, 2, 1, 4, 4, 6, 6), fee=1 / 256)
    fills_a = [[f.metadata["strategy_id"], float(f.signed_qty), float(f.price)] for f in out_a.fills]
    fills_b = [[f.metadata["strategy_id"], float(f.signed_qty), float(f.price)] for f in out_b.fills]
    fills_f = [[f.metadata["strategy_id"], float(f.signed_qty), float(f.price)] for f in out_f.fills]
    assert fills_a == fills_b
    assert fills_a[:-1] == fills_f[:-1]
    assert fills_a[-1][2] == float(px["later"]) and fills_f[-1][2] == float(100 - 40 * side)
    mutated = deepcopy(fills_a)
    mutated[-2][1] += side
    diff = _first_diff(mutated, fills_a)
    assert diff and f"[{len(fills_a) - 2}][1]" in diff
    _record(
        {
            "round": "AG489",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"backend": backend, "side": side, "leg": leg},
            "clock": {"version": 4, "add2_bar": 4, "amend_bar": 4},
            "currency": "quote_float_dyadic",
            "got": {"fills_add_then_amend": fills_a, "fills_amend_then_add": fills_b, "mutation_diff": diff},
            "exp": {"fills_equal": True, "prefix_equal": True},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
def test_ag489_h2_regression_revise_after_profit(request, backend: str, side: int):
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
    peer = replace(first, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25))
    change = OrderCommand(
        timestamp=frame.index[4], symbol="X", target_order_id=protection_ids(first)[0],
        strategy_id="a", group_id="book", action=OrderAction.AMEND,
        owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    out = _run(frame, [first, peer, add, change], 4, backend, capacity=(0, 4, 2, 1, 4, 4, 6, 6), fee=1 / 256)
    got_fills = [[f.metadata["strategy_id"], float(f.signed_qty), float(f.price)] for f in out.fills]
    exp_fills = [
        ["a", 2.0 * side, 100.0],
        ["b", 2.0 * side, 100.0],
        ["a", 2.0 * side, float(scale)],
        ["a", -1.0 * side, float(profit)],
        ["a", -3.0 * side, float(stop)],
        ["b", -2.0 * side, float(later)],
    ]
    assert got_fills == exp_fills
    exp_fees = sum(abs(q) * p for _, q, p in exp_fills) / 256.0
    assert float(out.fees.sum()) == exp_fees
    _record(
        {
            "round": "AG489",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"backend": backend, "version": 4, "side": side, "partial": 1, "leg": 0},
            "clock": {"version": 4, "amend_bar": 4},
            "currency": "quote_float_dyadic",
            "got": {"fills": got_fills, "fees": float(out.fees.sum())},
            "exp": {"fills": exp_fills, "fees": exp_fees},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("guard", ["cross_owner_amend", "mismatched_policy_add2"])
def test_ag489_h3_guard_rejects_foreign_amend_and_stale_policy_add(
    request, backend: str, guard: str
):
    side = 1
    if guard == "cross_owner_amend":
        frame, cmds, px = _setup_same_bar(side, True, leg=0, order_mode="amend_then_add_new")
        # Swap the amend's strategy_id from "a" to "b"
        bad_cmds = [
            replace(c, strategy_id="b") if c.action is OrderAction.AMEND else c
            for c in cmds
            if c.order_id != "A3"
        ]
        out = _run(frame, bad_cmds, 4, backend, capacity=(0, 4, 2, 1, 4, 4, 6, 6), fee=1 / 256)
        got_fills = [[f.metadata["strategy_id"], float(f.signed_qty), float(f.price)] for f in out.fills]
        # Foreign amend rejected; "a"'s remaining 3 lots exit at `later` (70), NOT at `stop_new` (90).
        exp_fills = [
            ["a", 2.0, 100.0],
            ["b", 2.0, 100.0],
            ["a", 2.0, float(px["scale"])],
            ["a", -1.0, float(px["profit"])],
            ["a", -3.0, float(px["later"])],
            ["b", -2.0, float(px["later"])],
        ]
        assert got_fills == exp_fills
        reject_rows = [
            {"event": str(r["event"]), "reject_code": int(r["reject_code"])}
            for r in out.metadata["chronological_command_outcomes_v1"].to_dict("records")
            if r.get("event") == "reject"
        ] if "chronological_command_outcomes_v1" in out.metadata else []
    else:
        frame, cmds, px = _setup_same_bar(side, True, leg=0, order_mode="add_then_amend")
        # Put amend(new_pol) BEFORE add2(old_pol) so add2 fails lease.policy match
        bad_cmds = cmds[:3] + [cmds[4], cmds[3]]
        out = _run(frame, bad_cmds, 4, backend, capacity=(0, 4, 2, 1, 4, 4, 6, 6), fee=1 / 256)
        got_fills = [[f.metadata["strategy_id"], float(f.signed_qty), float(f.price)] for f in out.fills]
        exp_fills = [
            ["a", 2.0, 100.0],
            ["b", 2.0, 100.0],
            ["a", 2.0, float(px["scale"])],
            ["a", -1.0, float(px["profit"])],
            ["a", -3.0, float(px["stop_new"])],
            ["b", -2.0, float(px["later"])],
        ]
        assert got_fills == exp_fills
        reject_rows = []
    _record(
        {
            "round": "AG489",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"backend": backend, "guard": guard},
            "clock": {"version": 4, "bar": 4},
            "currency": "quote_float_dyadic",
            "got": {"fills": got_fills, "reject_rows": reject_rows},
            "exp": {"fills": exp_fills},
        }
    )
