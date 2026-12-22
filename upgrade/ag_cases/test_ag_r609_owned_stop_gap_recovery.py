"""AG609. owned stop gap recovery."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids

from tests.q12116.test_owned_amend_trigger_boundary import amend, base
from tests.q12116.test_r3_b_chronology import FLAT, _market, _run

SEED = 20261609


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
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
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG609",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "usd",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_peer(backend: str, clock: int, side: int, reverse: bool, depth: int):
    recovery = 100 + side * 15
    frame = _market(FLAT, FLAT, (100 - side * 7,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, side)
    peer = replace(first, order_id="peer", strategy_id="beta", qty=2, owned_protection=OwnedProtectionV2(0.10, 0.25))
    ordered = [peer, first] if reverse else [first, peer]
    out = _run(frame, ordered, clock, backend, capacity=(0, 7, 1, depth, 7), fee=1 / 256)
    stop = protection_ids(first)[1]
    profit = protection_ids(peer)[0]
    exp_t = [[e.order_id, int(e.qty), 100.0] for e in ordered] + [[stop, 1, float(100 - side * 7)]]
    lots = {stop: 4, profit: 2}
    for cap in (depth, 7):
        for k in ([profit, stop] if reverse else [stop, profit]):
            n = min(lots[k], cap)
            if n:
                exp_t.append([k, n, float(recovery)])
                cap -= n
                lots[k] -= n
    return out, exp_t


@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("peer_sl_pct,peer_tp_pct", [(0.05, 0.15), (0.05, 0.16), (0.25, 0.15), (0.25, 0.16)])
def test_ag609_h1a_both_stops_and_tp_tick_shift(
    request, clock: int, reverse: bool, peer_sl_pct: float, peer_tp_pct: float
):
    # Gap to 93 triggers alpha's SL (95) AND (when peer_sl_pct==0.05) peer's SL (95)!
    # Recovery at 115 hits peer's TP at 0.15 (115) and misses 0.16 (116) by 1 tick!
    gap, recovery, depth = 93, 115, 4
    frame = _market(FLAT, FLAT, (gap,) * 4, (recovery,) * 4, (recovery,) * 4)
    first = base(frame, 1)
    peer = replace(first, order_id="peer", strategy_id="beta", qty=2, owned_protection=OwnedProtectionV2(peer_tp_pct, peer_sl_pct))
    ordered = [peer, first] if reverse else [first, peer]
    out = _run(frame, ordered, clock, "rust", capacity=(0, 7, 1, depth, 7), fee=1 / 256)
    stop_a = protection_ids(first)[1]
    tp_b, stop_b, _ = protection_ids(peer)
    both_stops = peer_sl_pct <= 0.05
    b_exit = stop_b if both_stops else tp_b
    exp_t = [[e.order_id, int(e.qty), 100.0] for e in ordered]
    lots = {stop_a: 5, b_exit: 2}
    # Bar 2 has capacity 1 at gap=93 (triggers both stops if both_stops else only stop_a).
    if both_stops and reverse:
        exp_t.append([stop_b, 1, float(gap)])
        lots[stop_b] -= 1
    else:
        exp_t.append([stop_a, 1, float(gap)])
        lots[stop_a] -= 1
    # Bars 3 (cap=depth=4) and 4 (cap=7) at recovery=115:
    # peer TP at 0.16 (116) cannot fill at 115!
    b_can_fill_rec = both_stops or peer_tp_pct <= 0.15
    for cap in (depth, 7):
        order_ids = [b_exit, stop_a] if reverse else [stop_a, b_exit]
        for k in order_ids:
            if k == tp_b and not b_can_fill_rec:
                continue
            n = min(lots[k], cap)
            if n:
                exp_t.append([k, n, float(recovery)])
                cap -= n
                lots[k] -= n
    exp_end_pos = sum(lots.values())
    actual_fills = [[str(j.order_id), int(j.qty), float(j.price)] for j in out.fills]
    got = {"fills": actual_fills, "end_pos": int(out.positions.iloc[-1, 0])}
    exp = {"fills": exp_t, "end_pos": exp_end_pos}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["end_pos"] += 1
    assert _first_diff(mut, exp) == "root.end_pos"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"clock": clock, "reverse": reverse, "peer_sl_pct": peer_sl_pct, "peer_tp_pct": peer_tp_pct},
        "clock": {"clock": clock, "both_stops": both_stops, "tp_reaches_rec": b_can_fill_rec},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.end_pos", "both_stops": both_stops, "tp_tick_shift": peer_tp_pct},
    })


@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
def test_ag609_h1b_python_rust_parity(request, clock: int, side: int):
    o_py, _ = _run_peer("python", clock, side, False, 4)
    o_rs, _ = _run_peer("rust", clock, side, False, 4)
    g_py = {"fills": [[str(j.order_id), int(j.qty), float(j.price)] for j in o_py.fills], "eq": round(float(o_py.equity.iloc[-1]), 10)}
    g_rs = {"fills": [[str(j.order_id), int(j.qty), float(j.price)] for j in o_rs.fills], "eq": round(float(o_rs.equity.iloc[-1]), 10)}
    assert _first_diff(g_py, g_rs) is None
    mut = deepcopy(g_py)
    mut["eq"] += 1.0
    assert _first_diff(mut, g_rs) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"clock": clock, "side": side},
        "clock": {"backends": ["python", "rust"]},
        "got": g_py,
        "exp": g_rs,
        "fills": g_py["fills"],
        "raw_row_count": len(g_py["fills"]),
        "raw_total_lots": sum(r[1] for r in g_py["fills"]),
        "branch_evidence": {"mut_check": "root.eq"},
    })


@pytest.mark.parametrize("rebound", [True, False])
def test_ag609_h2_regression_latched_stop_slippage(request, rebound: bool):
    gap, rec = 91, 114 if rebound else 100
    frame = _market(FLAT, FLAT, (gap,) * 4, FLAT, (rec,) * 4, FLAT)
    entry = base(frame, 1)
    out = _run(frame, [entry], 4, "rust", capacity=(0, 5, 2, 0, 3, 5), fee=1 / 256, slippage_bps=312.5)
    sl = protection_ids(entry)[1]
    exp_t = [["base", 5, 100 * (1 + 1 / 32)], [sl, -2, gap * (1 - 1 / 32)], [sl, -3, rec * (1 - 1 / 32)]]
    actual_fills = [[str(j.order_id), int(j.signed_qty), float(j.price)] for j in out.fills]
    assert actual_fills == exp_t
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"rebound": rebound},
        "clock": {"regression": "latched_stop_slippage"},
        "got": {"fills": actual_fills},
        "exp": {"fills": exp_t},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("owner", ["alpha", "beta"])
def test_ag609_h3_disabled_tp_owner_only_guard(request, owner: str):
    frame = _market(FLAT, FLAT, FLAT, FLAT, (106,) * 4)
    entry = replace(base(frame, 1), owned_protection=OwnedProtectionV2(None, 0.05))
    edit = amend(frame, entry, 0, owner=owner, stop=0.05)
    out = _run(frame, [entry, edit], 5, "rust", capacity=(0, 5, 0, 0, 5))
    rej = int(out.metadata["chronology_lifecycle_v1"].event_name.tolist().count("reject"))
    actual_fills = [[str(f.order_id), int(f.signed_qty)] for f in out.fills]
    assert rej == int(owner != "alpha")
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"owner": owner},
        "clock": {"guard": "owner_only_disabled_tp"},
        "got": {"reject_count": rej},
        "exp": {"reject_count": int(owner != "alpha")},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"guard": f"owner:{owner}"},
    })
