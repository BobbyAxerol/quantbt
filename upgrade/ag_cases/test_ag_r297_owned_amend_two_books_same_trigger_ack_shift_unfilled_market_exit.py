"""AG297 independent audit: Two books ('X' and 'Y') sharing identical price
bars and identical opening protection trigger (`OwnedProtectionV2(0.10, 0.05)`),
amending ONLY book 'X' while shifting the AMEND command between bars 2 and 3 (across
trigger boundary `distance in (4, 5)` and `depth in (0, 2)`), verifying that
only 'X' can change, an already-triggered market exit with ZERO filled qty
(`depth=0`) survives the rejected amend, and book 'Y' stays completely isolated.

Hypotheses:
  - H1 [ENGINE] (new, 64 cases): backend in ('python', 'rust'),
    version in (4, 5), side in (1, -1), amend_bar in (2, 3),
    distance in (4, 5), depth in (0, 2).
    * Pure independent oracle for per-symbol fills, per-symbol terminal
      positions, total fees, equity, and reject count.
    * Single-field mutations on copy of real `got` (`y_terminal_pos`,
      `reject_count`) pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): `test_armed_market_exit_and_peer_policy_change_are_independent`
    subset (backend='rust', version in (4, 5), side=1, leg=0, depth in (0, 2)).
  - H3 [GUARD] (new, 2 cases): Wrong symbol ('Y') or wrong owner ('beta')
    targeting 'X' protection rejects leaving 'X' protection intact.

Seed: 20261297.
Route: `QuantBTEndpoint.event_driven_chronological` (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_owned_amend_trigger_boundary import amend, base
from tests.q12116.test_r3_b_chronology import FLAT, _command, _endpoint, _market, _run

SEED = 20261297


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _ep2(frame, version: int, backend: str, depth_seq: tuple[int, ...], fee: float = 1 / 256):
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    openings = tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist())
    cap = CandleFillCapacityV1(tuple((float(q), float(q)) for q in depth_seq))
    profile = cls(opening_ns=openings, path="OHLC", fill_capacity=cap)
    return QuantBTEndpoint.event_driven_chronological(
        chronology=profile, input_mode="orders", profile="audit", backend=backend,
        initial_capital=1000.0, leverage=10.0, fee_rate=fee, slippage_bps=0.0,
        use_funding=False, funding_rate=0.0, qty_step=1.0,
    )


def _first_diff(got: dict, exp: dict):
    for k in ("x_fills", "y_fills", "x_terminal_pos", "y_terminal_pos", "fees", "equity", "reject_count"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("amend_bar", [2, 3])
@pytest.mark.parametrize("distance", [4, 5])
@pytest.mark.parametrize("depth", [0, 2])
def test_ag297_h1_two_books_same_trigger_ack_shift_isolation(
    request, backend: str, version: int, side: int, amend_bar: int, distance: int, depth: int
):
    frame = _market(FLAT, FLAT, candle(side, -distance), FLAT, FLAT, candle(side, 0, 4, 0))
    entry_x = base(frame, side)
    entry_y = replace(base(frame, side), order_id="base_y", symbol="Y")
    cmd_x = amend(frame, entry_x, leg=0, symbol="X", owner="alpha", stop=None, bar=amend_bar)
    ep = _ep2(frame, version, backend, (0, 5, depth, 0, 5, 5))
    out = ep.simulate(
        data={"X": frame, "Y": frame},
        symbols=["X", "Y"],
        order_commands=[entry_x, entry_y, cmd_x],
    )
    tp_x, sl_x, _ = protection_ids(entry_x)
    _, sl_y, _ = protection_ids(entry_y)

    # Pure independent oracle
    x_amend_before_trigger = (distance < 5) or (version == 4 and amend_bar == 2)
    exp_x = [("base", 5 * side, 100.0)]
    if x_amend_before_trigger:
        exp_x.append((tp_x, -5 * side, float(100 + 4 * side)))
    else:
        if depth:
            exp_x.append((sl_x, -depth * side, float(100 - distance * side)))
        exp_x.append((sl_x, -(5 - depth) * side, 100.0))

    exp_y = [("base_y", 5 * side, 100.0)]
    if distance >= 5:
        if depth:
            exp_y.append((sl_y, -depth * side, float(100 - distance * side)))
        exp_y.append((sl_y, -(5 - depth) * side, 100.0))

    all_fills = exp_x + exp_y
    exp_fees = sum(abs(q) * px for _, q, px in all_fills) / 256
    exp = {
        "x_fills": exp_x,
        "y_fills": exp_y,
        "x_terminal_pos": float(sum(q for _, q, _ in exp_x)),
        "y_terminal_pos": float(sum(q for _, q, _ in exp_y)),
        "fees": exp_fees,
        "equity": 1000.0 + sum((100.0 - px) * q for _, q, px in all_fills) - exp_fees,
        "reject_count": int(not x_amend_before_trigger),
    }
    got = {
        "x_fills": [(f.order_id, int(f.signed_qty), float(f.price)) for f in out.fills if f.symbol == "X"],
        "y_fills": [(f.order_id, int(f.signed_qty), float(f.price)) for f in out.fills if f.symbol == "Y"],
        "x_terminal_pos": float(out.positions.iloc[-1, list(out.symbols).index("X")]),
        "y_terminal_pos": float(out.positions.iloc[-1, list(out.symbols).index("Y")]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
        "reject_count": out.metadata["chronology_lifecycle_v1"]["event_name"].tolist().count("reject"),
    }
    assert _first_diff(got, exp) is None, (backend, version, side, amend_bar, distance, depth, got, exp)

    mut_pins = None
    if backend == "rust" and version == 4 and side == 1 and amend_bar == 3 and distance == 5 and depth == 0:
        m1 = deepcopy(got)
        m1["y_terminal_pos"] = 5.0
        assert _first_diff(m1, exp) == "y_terminal_pos"
        m2 = deepcopy(got)
        m2["reject_count"] = 0
        assert _first_diff(m2, exp) == "reject_count"
        mut_pins = {"y_terminal_pos": "y_terminal_pos", "reject_count": "reject_count"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG297",
        "kind": "new",
        "tag": "ENGINE",
        "backend": backend,
        "version": version,
        "side": side,
        "amend_bar": amend_bar,
        "distance": distance,
        "depth": depth,
        "x_amend_ok": x_amend_before_trigger,
        "reject_count": got["reject_count"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("depth", [0, 2])
def test_ag297_h2_armed_market_exit_and_peer_regression(request, version: int, depth: int):
    frame = _market(FLAT, FLAT, candle(1, -6), FLAT, FLAT, candle(1, 0, 4, 0))
    first = base(frame, 1)
    peer = _command(
        frame, 1, "peer", qty=3, side=first.side,
        strategy_id="beta", group_id="grid", owned_protection=OwnedProtectionV2(0.1, 0.08),
    )
    widen = amend(frame, first, 0, stop=0.20)
    disable = amend(frame, peer, 0, owner="beta")
    res = _run(frame, [first, peer, widen, disable], version, "rust", capacity=(0, 8, depth, 0, 5, 3), fee=1 / 256)
    stop = protection_ids(first)[1]
    exp = [("base", 5, 100), ("peer", 3, 100)]
    if depth:
        exp.append((stop, -depth, 94))
    exp.extend([(stop, -(5 - depth), 100), (protection_ids(peer)[0], -3, 104)])
    assert [(f.order_id, f.signed_qty, f.price) for f in res.fills] == exp
    assert res.positions.iloc[-1, 0] == 0
    _record({"test_id": request.node.nodeid, "round": "AG297", "kind": "regression", "tag": "ENGINE", "version": version, "depth": depth})


@pytest.mark.parametrize("symbol,owner", [("Y", "alpha"), ("X", "beta")])
def test_ag297_h3_wrong_book_or_owner_guard(request, symbol: str, owner: str):
    frame = _market(FLAT, FLAT, FLAT, FLAT, candle(1, 0, 4, 0), FLAT)
    entry = base(frame, 1)
    cmd = amend(frame, entry, 0, symbol=symbol, owner=owner, stop=0.09)
    ep = _endpoint(frame, 4, "rust", fee=1 / 256)
    out = ep.simulate(data={"X": frame, "Y": frame}, symbols=["X", "Y"], order_commands=[entry, cmd])
    assert [(f.order_id, f.signed_qty, f.price) for f in out.fills] == [("base", 5, 100)]
    assert out.metadata["chronology_lifecycle_v1"]["event_name"].tolist().count("reject") == 1
    _record({"test_id": request.node.nodeid, "round": "AG297", "kind": "new", "tag": "GUARD", "symbol": symbol, "owner": owner})
