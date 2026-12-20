"""AG267 independent audit: Triggered-but-unfilled (capacity=0) stop vs 1 tick
before trigger when AMEND arrives, across V4/V5 Python/Rust; plus separate
intrabar closed-bar trailing ratchet route across reference/rust/numba; plus
owned-protection amend guards.

Hypotheses:
  - H1 [ENGINE] (V4 & V5, Python & Rust): Entry qty=5 at bar 1 (100, side in (1,-1)).
    Bar 2 moves to -distance (distance in (4, 5, 6), stop=0.05 -> 1 tick before
    trigger vs exact touch vs gap-through) with capacity[2]=0 so the stop is ARMED
    but unfilled. Bar 3 delivers AMEND (stop in (None, 0.20), leg in (0, 1)) with
    capacity[3]=0. Bar 4 is FLAT (cap=5), bar 5 moves +4 (cap=5).
    * distance >= 5: stop stays armed across bar-3 AMEND (stop=None rejected,
      stop=0.20 accepted without disarming) and exits at bar 4 open (100).
    * distance == 4: stop never triggered -> bar-3 AMEND applies and TP exits at
      bar 5 (100 + side*4).
  - H2 [ENGINE] (Separate route explicitly noted: intrabar_bracket_chronological
    across RUNTIMES=('reference', 'rust', 'numba')): Closed-bar trailing ratchet
    (trail=[nan, 4, 10, nan]) across opening gaps (105, 106, 107) on OHLC/OLHC,
    both sides. All 3 runtimes match independent integer oracle.
  - H3 [GUARD]: Manual qty/price/trigger_price on OwnedProtectionV2 AMEND raises
    ValueError; foreign-owner / foreign-symbol AMEND rejected (reject==1) leaving
    alpha's protection untouched.

Seed: 20261267.
Routes: QuantBTEndpoint.event_driven_chronological (V4/V5, python/rust) +
        QuantBTEndpoint.intrabar_bracket_chronological (separate H2 run).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt import OrderAction, OrderCommand, OrderSide
from quantbt.core.owned_protection import OwnedProtectionV2, protection_ids
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_owned_amend_trigger_boundary import amend, base, check
from tests.q12116.test_r3_b_chronology import FLAT, _endpoint, _market, _run
from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, reduced, signal, tape

SEED = 20261267


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    if len(got["fills"]) != len(exp["fills"]):
        return ("fills_len", len(got["fills"]), len(exp["fills"]))
    for i, (gf, ef) in enumerate(zip(got["fills"], exp["fills"], strict=True)):
        for k in ("order_id", "signed_qty", "price"):
            if gf[k] != ef[k]:
                return (i, k)
    for k in ("reject_count", "equity", "fees"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("distance", [4, 5, 6])
@pytest.mark.parametrize("new_stop", [None, 0.20])
def test_ag267_h1_amend_after_cap0_trigger_vs_pretrigger_v4_v5(
    backend: str, version: int, side: int, distance: int, new_stop
):
    # Bar 0: FLAT, Bar 1: entry (FLAT), Bar 2: -distance with cap=0 (armed but unfilled when >=5),
    # Bar 3: AMEND arrives with cap=0, Bar 4: FLAT (cap=5), Bar 5: +4 (cap=5)
    frame = _market(
        FLAT, FLAT, candle(side, -distance), FLAT, FLAT, candle(side, 0, 4, 0)
    )
    entry = base(frame, side)
    tp, sl, _ = protection_ids(entry)
    cmd = amend(frame, entry, leg=1, stop=new_stop, bar=3)
    out = _run(
        frame,
        [entry, cmd],
        version,
        backend,
        capacity=(0, 5, 0, 0, 5, 5),
        fee=1 / 256,
    )
    triggered = distance >= 5
    exp_fills = [("base", 5 * side, 100)]
    if triggered:
        exp_fills.append((sl, -5 * side, 100))
    else:
        exp_fills.append((tp, -5 * side, 100 + side * 4))
    exp_rejected = triggered and (new_stop is None)
    check(out, side, exp_fills, rejected=exp_rejected)

    exp_fee = sum(abs(q) * px for _, q, px in exp_fills) / 256
    exp = {
        "fills": [{"order_id": oid, "signed_qty": q, "price": float(px)} for oid, q, px in exp_fills],
        "reject_count": int(exp_rejected),
        "fees": exp_fee,
        "equity": 1000.0 + sum((100.0 - px) * q for _, q, px in exp_fills) - exp_fee,
    }
    got = {
        "fills": [
            {"order_id": f.order_id, "signed_qty": f.signed_qty, "price": float(f.price)}
            for f in out.fills
        ],
        "reject_count": out.metadata["chronology_lifecycle_v1"]["event_name"].tolist().count("reject"),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    assert _first_diff(got, exp) is None, (got, exp)

    if backend == "rust" and version == 5 and side == 1 and distance == 5 and new_stop is None:
        mut = deepcopy(got)
        mut["fills"][1]["order_id"] = tp
        assert _first_diff(mut, exp) == (1, "order_id")
        mut_rej = deepcopy(got)
        mut_rej["reject_count"] = 0
        assert _first_diff(mut_rej, exp) == "reject_count"
        _record({
            "round": "AG267",
            "tag": "ENGINE",
            "mechanism": "owned_amend_cap0_trigger_v4_v5",
            "distance": distance,
            "new_stop": new_stop,
            "reject_count": got["reject_count"],
            "mut_oid_pinpoint": [1, "order_id"],
            "mut_rej_pinpoint": "reject_count",
        })


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize(
    "opening,trough,exit_bar,exit_distance",
    [
        (105, 103, 2, 5),  # Gap through trigger
        (106, 103, 2, 6),  # Exact opening touch
        (107, 106, 2, 6),  # 1 tick above trigger, then touch
        (107, 107, 3, 4),  # No touch; looser trail must not move stop back
    ],
)
def test_ag267_h2_separate_intrabar_trailing_gap_clock(
    runtime: str, side: int, path: str, opening: int, trough: int, exit_bar: int, exit_distance: int
):
    # Separate route from H1: intrabar_bracket_chronological across reference/rust/numba
    rebound = 121 if opening <= 106 else 114
    bars = ((100, 115, 99, 110), (opening, rebound, trough, 109), (104, 123, 103, 115))
    frame = reduced(tape(bars, side), 60)
    result = signal(
        frame,
        side,
        path,
        runtime,
        stop=np.nan,
        target=20,
        quantity=2,
        trail=[np.nan, 4.0, 10.0, np.nan],
        costs=dict(COSTS, fee_rate=1 / 256),
    )
    price = 100 + side * exit_distance
    assert [(f.qty * f.side, f.price) for f in result.fills] == [
        (2 * side, 100),
        (-2 * side, price),
    ]
    assert result.metadata["fills_report"]["reason"].tolist() == ["entry", "stop_loss"]
    assert result.positions.iloc[:, 0].tolist() == [0] + [2 * side] * (exit_bar - 1) + [0] * (len(result.positions) - exit_bar)
    fee = 2 * (100 + price) / 256
    assert result.fees.sum() == fee
    assert result.equity.iloc[-1] == 1000 + 2 * exit_distance - fee


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("symbol,owner", [("Y", "alpha"), ("X", "beta")])
def test_ag267_h3_owned_amend_manual_edit_and_foreign_book_guards(
    backend: str, symbol: str, owner: str
):
    frame = _market(FLAT, FLAT, FLAT, FLAT, candle(1, 0, 4, 0), FLAT)
    entry = base(frame, 1)
    # Guard 1: manual qty/price edit on OwnedProtectionV2 AMEND rejected
    with pytest.raises(ValueError, match="owned policy amendment is separate"):
        OrderCommand(
            timestamp=frame.index[3],
            action=OrderAction.AMEND,
            symbol="X",
            target_order_id=protection_ids(entry)[1],
            strategy_id="alpha",
            group_id="grid",
            qty=2.0,
            owned_protection=OwnedProtectionV2(0.04, 0.09),
        )
    # Guard 2: foreign symbol / owner AMEND rejected leaving alpha protection untouched
    cmd = amend(frame, entry, leg=1, symbol=symbol, owner=owner, stop=0.09)
    ep = _endpoint(frame, 5, backend, fee=1 / 256)
    out = ep.simulate(
        data={"X": frame, "Y": frame}, symbols=["X", "Y"], order_commands=[entry, cmd]
    )
    check(out, 1, [("base", 5, 100)], rejected=True)
    if backend == "rust" and owner == "beta":
        _record({"round": "AG267", "tag": "GUARD", "symbol": symbol, "owner": owner})
