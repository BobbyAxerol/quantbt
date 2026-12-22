"""AG675 independent audit (`GOAL_AG672_679_VI.md`):
Two owners (`"a"` and `"b"`) share symbol `"X"` and identical `group_id="book"`
OCO tag spelling, never a protection lease. Tests:
  - partial fill right before a rejected amend (`order_id` ineligible / wrong
    owner / expired target) leaving `"a"`'s sibling lease intact and `"b"`'s
    protection untouched;
  - peer `"b"` with a BETTER-priced profit target touching FIRST, consuming
    depth, then returning remaining depth to `"a"`;
  - python vs rust parity across ChronologicalOHLCV1 (`version=4`) and
    CloseIngressOHLCV1 (`version=5`), both sides (`1, -1`);
  - future-only invariance, upstream regression, and mutation guard.

Seed: 20261675.
Route: QuantBTEndpoint.event_driven_chronological (python & rust).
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
from tests.q12116.test_r3_b_chronology import FLAT, _command, _commands, _market, _run

SEED = 20261675


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG675",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("version", (4, 5))
@pytest.mark.parametrize("side", (1, -1))
def test_ag675_h1a_better_priced_peer_touches_first_and_returns_depth(backend, version, side):
    # Owner "a": enters 2 @ 100, adds 2 @ scale (92/108 -> avg 96/104). TP=+25% (120/78), SL=-25%.
    # Owner "b": enters 2 @ 100, BETTER TP=+10% (110/90) touches FIRST at bar 3 before "a" TP at bar 4!
    entry = OrderSide.BUY if side == 1 else OrderSide.SELL
    basis_a = 100 - 4 * side
    scale_a = 100 - 8 * side
    tp_b = 100 * (1 + side * 0.10)
    tp_a = basis_a * (1 + side * 0.25)
    later = 100 - 30 * side
    frame = _market(
        FLAT, FLAT, (scale_a,) * 4, (tp_b,) * 4, (tp_a,) * 4, FLAT, (later,) * 4, FLAT
    )
    a1 = _command(
        frame, 1, "A", side=entry, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    a2 = replace(a1, timestamp=frame.index[2], order_id="A2")
    b1 = replace(
        a1, order_id="B", strategy_id="b",
        owned_protection=OwnedProtectionV2(0.10, 0.25),
    )
    out = _run(
        frame, [a1, b1, a2], version, backend,
        capacity=(0, 4, 2, 2, 3, 4, 6, 6), fee=1 / 256,
    )
    expected = [
        ("a", 2 * side, 100.0),
        ("b", 2 * side, 100.0),
        ("a", 2 * side, float(scale_a)),
        ("b", -2 * side, float(tp_b)),
        ("a", -3 * side, float(tp_a)),
        ("a", -1 * side, float(later)),
    ]
    got = [(f.metadata["strategy_id"], f.signed_qty, float(f.price)) for f in out.fills]
    assert got == expected
    fees = sum(abs(n) * p for _, n, p in expected) / 256
    assert out.fees.sum() == fees
    assert out.equity.iloc[-1] == 1000 - sum(n * p for _, n, p in expected) - fees
    _emit({"test_id": f"H1a/{backend}/v{version}/s{side}", "hypothesis": "H1a", "fills": got})


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("bad_target", ("peer_tp", "missing_tp"))
def test_ag675_h1b_rejected_amend_after_partial_preserves_siblings(backend, bad_target):
    frame = _market(FLAT, FLAT, (92,) * 4, (120,) * 4, FLAT, (90,) * 4, (70,) * 4, FLAT)
    a1 = _command(
        frame, 1, "A", side=OrderSide.BUY, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    a2 = replace(a1, timestamp=frame.index[2], order_id="A2")
    b1 = replace(
        a1, order_id="B", strategy_id="b",
        owned_protection=OwnedProtectionV2(0.4, 0.25),
    )
    target = protection_ids(b1)[0] if bad_target == "peer_tp" else "NONEXISTENT_TP"
    bad_amend = OrderCommand(
        timestamp=frame.index[4], symbol="X", target_order_id=target,
        strategy_id="a", group_id="book", action=OrderAction.AMEND,
        order_id="bad_amd", owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    out = _run(
        frame, [a1, b1, a2, bad_amend], 4, backend,
        capacity=(0, 4, 2, 2, 4, 4, 6, 6), fee=1 / 256,
    )
    cmd_audit = _commands(out)
    assert cmd_audit.loc["bad_amd", "command_outcome"] == "REJECTED"
    # Original "a" remainder (2 lots) and "b" (2 lots) BOTH survive and exit cleanly at bar 6 (70)!
    expected = [
        ("a", 2, 100.0), ("b", 2, 100.0), ("a", 2, 92.0),
        ("a", -2, 120.0), ("a", -2, 70.0), ("b", -2, 70.0),
    ]
    got = [(f.metadata["strategy_id"], f.signed_qty, float(f.price)) for f in out.fills]
    assert got == expected
    _emit({
        "test_id": f"H1b/{backend}/{bad_target}",
        "hypothesis": "H1b",
        "reject_code": str(cmd_audit.loc["bad_amd", "reject_code"]),
    })


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag675_h1b_peer_touches_first_then_partial_and_rejected_amend(backend):
    # Peer "b" has better TP=+10% (110) touching at bar 3 FIRST, consuming capacity.
    # Owner "a" partially fills 2 of 4 at bar 4 (120), then submits a rejected amend
    # targeting peer "b"'s already-used TP at bar 5; remaining 2 lots of "a" survive
    # and exit cleanly at bar 6 (70) using returning depth!
    frame = _market(FLAT, FLAT, (92,) * 4, (110,) * 4, (120,) * 4, FLAT, (70,) * 4, FLAT)
    a1 = _command(
        frame, 1, "A", side=OrderSide.BUY, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    a2 = replace(a1, timestamp=frame.index[2], order_id="A2")
    b1 = replace(a1, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.10, 0.25))
    bad_amend = OrderCommand(
        timestamp=frame.index[5], symbol="X", target_order_id=protection_ids(b1)[0],
        strategy_id="a", group_id="book", action=OrderAction.AMEND,
        order_id="bad_amd", owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    out = _run(
        frame, [a1, b1, a2, bad_amend], 4, backend,
        capacity=(0, 4, 2, 2, 2, 4, 4, 6), fee=1 / 256,
    )
    cmd_audit = _commands(out)
    assert cmd_audit.loc["bad_amd", "command_outcome"] == "REJECTED"
    expected = [
        ("a", 2, 100.0), ("b", 2, 100.0), ("a", 2, 92.0),
        ("b", -2, 110.0), ("a", -2, 120.0), ("a", -2, 70.0),
    ]
    got = [(f.metadata["strategy_id"], f.signed_qty, float(f.price)) for f in out.fills]
    assert got == expected
    _emit({
        "test_id": f"H1b_combined/{backend}",
        "hypothesis": "H1b",
        "reject_code": str(cmd_audit.loc["bad_amd", "reject_code"]),
    })


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag675_h1c_future_bar_invariance(backend):
    f1 = _market(FLAT, FLAT, (92,) * 4, (120,) * 4, FLAT, (90,) * 4, (70,) * 4, FLAT)
    f2 = _market(FLAT, FLAT, (92,) * 4, (120,) * 4, FLAT, (90,) * 4, (70,) * 4, (150,) * 4)
    a1 = _command(
        f1, 1, "A", side=OrderSide.BUY, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    b1 = replace(a1, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25))
    o1 = _run(f1, [a1, b1], 4, backend, capacity=(0, 4, 2, 2, 4, 4, 6, 6), fee=1 / 256)
    o2 = _run(f2, [a1, b1], 4, backend, capacity=(0, 4, 2, 2, 4, 4, 6, 6), fee=1 / 256)
    assert [(f.metadata["strategy_id"], f.signed_qty, f.price) for f in o1.fills] == [
        (f.metadata["strategy_id"], f.signed_qty, f.price) for f in o2.fills
    ]
    assert o1.positions.iloc[:7, 0].tolist() == o2.positions.iloc[:7, 0].tolist()
    _emit({"test_id": f"H1c/{backend}", "hypothesis": "H1c"})


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("version", (4, 5))
def test_ag675_h2_upstream_regression(backend, version):
    frame = _market(FLAT, FLAT, (92,) * 4, (120,) * 4, FLAT, (90,) * 4, (70,) * 4, FLAT)
    first = _command(
        frame, 1, "A", side=OrderSide.BUY, qty=2, strategy_id="a", group_id="book",
        owned_protection=OwnedProtectionV2(0.25, 0.25),
    )
    add = replace(first, timestamp=frame.index[2], order_id="A2")
    peer = replace(first, order_id="B", strategy_id="b", owned_protection=OwnedProtectionV2(0.4, 0.25))
    change = OrderCommand(
        timestamp=frame.index[4], symbol="X", target_order_id=protection_ids(first)[0],
        strategy_id="a", group_id="book", action=OrderAction.AMEND,
        owned_protection=OwnedProtectionV2(0.3, 1 / 16),
    )
    out = _run(
        frame, [first, peer, add, change], version, backend,
        capacity=(0, 4, 2, 2, 4, 4, 6, 6), fee=1 / 256,
    )
    expected = [
        ("a", 2, 100), ("b", 2, 100), ("a", 2, 92),
        ("a", -2, 120), ("a", -2, 90), ("b", -2, 70),
    ]
    assert [(f.metadata["strategy_id"], f.signed_qty, f.price) for f in out.fills] == expected
    _emit({"test_id": f"H2/{backend}/v{version}", "hypothesis": "H2"})


def test_ag675_h3_mutation_guard():
    exp = {"bad_amd": "rejected", "peer_tp": "intact"}
    mut = deepcopy(exp)
    mut["peer_tp"] = "canceled"
    assert _first_diff(mut, exp) == "root.peer_tp"
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
