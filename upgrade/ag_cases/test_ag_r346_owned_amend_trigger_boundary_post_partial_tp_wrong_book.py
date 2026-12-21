"""AG346 independent audit: Owned amend trigger boundary after partial TP
(`2` of `5` lots closed on bar 2 via 2-symbol `CandleFillCapacityV1`), shifting
stop-widening `amend(..., 1, stop=0.20, bar=bar, symbol=sym)` across the bar-3
gap (`bar=3` vs `bar=4`) and comparing right book `"X"` vs wrong book `"Y"`,
across V4/V5, python/rust, and long/short.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): backend in (python, rust), version in (4, 5),
    side in (1, -1), (bar, sym) in ((3, "X"), (4, "X"), (3, "Y")).
    Verifies exact fills (partial TP=2 @ 100+10*side, remaining 3 via TP @ 100+4*side
    on V4 bar 3 X vs SL @ 100 otherwise), integer `reject_codes` (`[12]` on
    V5 bar 4 X and wrong book Y, `[]` otherwise), fees (1/256), equity,
    final_pos=0, and mutates real `got["equity"]`.
  - H2 [regression, ENGINE] (4 cases): `test_disabling_stop_cannot_withdraw_an_already_triggered_exit`
    subset (backend in (python, rust), distance in (4, 6), version=4, side=1, leg=1, depth=2).
  - H3 [new, GUARD] (2 cases): non-owner `"beta"` on right book `"X"` rejected
    (`reject_code=[12]`, backend in (python, rust)).

Seed: 20261346.
Route: event_driven_chronological (2-symbol X/Y, python & rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.owned_protection import protection_ids
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_owned_amend_trigger_boundary import amend, base
from tests.q12116.test_r3_b_chronology import (
    FLAT,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    _market,
    _run,
)

SEED = 20261346


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "reject_codes", "final_pos", "fees", "equity"):
        if got[k] != exp[k]:
            return k
    return None


def _sim_xy(frame, version: int, backend: str, commands):
    cap2 = CandleFillCapacityV1(tuple((float(q), float(q)) for q in (0, 5, 2, 0, 5, 5)))
    openings = tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist())
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    return QuantBTEndpoint.event_driven_chronological(
        chronology=cls(opening_ns=openings, path="OHLC", fill_capacity=cap2),
        input_mode="orders", profile="audit", backend=backend,
        initial_capital=1000.0, leverage=10.0, fee_rate=1 / 256, slippage_bps=0.0,
        use_funding=False, funding_rate=0.0, qty_step=1.0,
    ).simulate(data={"X": frame, "Y": frame}, symbols=["X", "Y"], order_commands=commands)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("bar,sym", [(3, "X"), (4, "X"), (3, "Y")])
def test_ag346_h1_post_partial_tp_amend_bar_shift_and_wrong_book(
    request, backend: str, version: int, side: int, bar: int, sym: str
):
    frame = _market(
        FLAT, FLAT,
        candle(side, 10, 11, 10, 10),
        candle(side, -6),
        FLAT,
        candle(side, 0, 4, 0),
    )
    entry = base(frame, side)
    tp, sl, _ = protection_ids(entry)
    cmd = amend(frame, entry, 1, symbol=sym, stop=0.20, bar=bar)
    out = _sim_xy(frame, version, backend, [entry, cmd])

    reprice_before_gap = (version == 4 and bar == 3 and sym == "X")
    exp_last = [tp, 3.0, float(100 + side * 4)] if reprice_before_gap else [sl, 3.0, 100.0]
    exp_fills = [
        ["base", 5.0, 100.0],
        [tp, 2.0, float(100 + side * 10)],
        exp_last,
    ]
    exp_rej = [12] if (sym == "Y" or (version == 5 and bar == 4)) else []
    exp_signed = [
        (5 * side, 100.0),
        (-2 * side, float(100 + side * 10)),
        (-3 * side, exp_last[2]),
    ]
    exp_fees = sum(abs(q) * px for q, px in exp_signed) / 256.0
    exp_eq = 1000.0 + sum((100 - px) * q for q, px in exp_signed) - exp_fees
    ev = out.metadata["chronology_lifecycle_v1"]
    got = {
        "fills": [[f.order_id, float(f.qty), float(f.price)] for f in out.fills],
        "reject_codes": [int(c) for c in ev.loc[ev.event_name == "reject", "reject_code"].tolist()],
        "final_pos": float(out.positions.iloc[-1].sum()),
        "fees": round(float(out.fees.sum()), 12),
        "equity": round(float(out.equity.iloc[-1]), 12),
    }
    exp = {
        "fills": exp_fills,
        "reject_codes": exp_rej,
        "final_pos": 0.0,
        "fees": round(exp_fees, 12),
        "equity": round(exp_eq, 12),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity"] += 0.25
    assert _first_diff(bad, exp) == "equity"

    _record(
        {
            "round": "AG346",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "clock": f"V{version}", "side": side, "bar": bar, "symbol": sym},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("distance", [4, 6])
def test_ag346_h2_reg_disabling_stop_after_trigger(request, backend: str, distance: int):
    frame = _market(FLAT, FLAT, candle(1, -distance), FLAT, FLAT, candle(1, 0, 4, 0))
    entry = base(frame, 1)
    tp, sl, _ = protection_ids(entry)
    out = _run(frame, [entry, amend(frame, entry, 1)], 4, backend, capacity=(0, 5, 2, 0, 5, 5), fee=1 / 256)
    if distance >= 5:
        assert [(f.order_id, float(f.qty), float(f.price)) for f in out.fills] == [
            ("base", 5.0, 100.0), (sl, 2.0, float(100 - distance)), (sl, 3.0, 100.0),
        ]
    else:
        assert [(f.order_id, float(f.qty), float(f.price)) for f in out.fills] == [
            ("base", 5.0, 100.0), (tp, 5.0, 104.0),
        ]
    _record(
        {
            "round": "AG346",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "distance": distance},
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_ag346_h3_non_owner_amend_on_right_book_rejected(request, backend: str):
    frame = _market(FLAT, FLAT, candle(1, 10, 11, 10, 10), candle(1, -6), FLAT, candle(1, 0, 4, 0))
    entry = base(frame, 1)
    tp, sl, _ = protection_ids(entry)
    cmd = amend(frame, entry, 1, symbol="X", owner="beta", stop=0.20, bar=3)
    out = _sim_xy(frame, 4, backend, [entry, cmd])
    ev = out.metadata["chronology_lifecycle_v1"]
    assert [int(c) for c in ev.loc[ev.event_name == "reject", "reject_code"].tolist()] == [11]
    assert [(f.order_id, float(f.qty), float(f.price)) for f in out.fills] == [
        ("base", 5.0, 100.0), (tp, 2.0, 110.0), (sl, 3.0, 100.0),
    ]
    _record(
        {
            "round": "AG346",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"backend": backend},
        }
    )
