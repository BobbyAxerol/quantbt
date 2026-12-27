"""AG348 independent audit: Trailing reversal reset — reverses through zero
with incoming size (`2`) != outgoing size (`4`). Shifts ONLY the pre-reversal
extreme (`110`, `112` clean reversal controls vs `114` explicit early-exit
control where `114-5=109` hits bar 2) while keeping reversal open (`110`),
incoming `anchor` (`103`), and `stop` (`107`) fixed, and varies `gap in
(False, True)` asserting actual non-gap (`107`/`93`) vs gap (`110`/`90`) exit
prices. Verifies incoming anchor & exit price invariance across `RUNTIMES`,
`OHLC`/`OLHC`, `side in (1, -1)`, both-side fees (`1/256`), and real-`got`
mutation.

Hypotheses:
  - H1 [new, ENGINE] (72 cases): runtime in RUNTIMES, path in ("OHLC", "OLHC"),
    side in (1, -1), pre_extreme in (110, 112, 114), gap in (False, True).
  - H2 [regression, ENGINE] (4 cases): `test_reversal_next_bar_trail_belongs_to_incoming_position`
    subset (runtime in ("rust", "reference"), gap in (False, True), path=OHLC, side=1, anchor=103).
  - H3 [new, GUARD] (2 cases): wide incoming `trailing_value=20` does not falsely
    inherit outgoing tight `trailing_value=5` (runtime in ("rust", "reference")).

Seed: 20261348.
Route: intrabar_bracket_chronological (rust, numba, reference).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape

SEED = 20261348


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "positions", "fees", "equity"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("pre_extreme", [110, 112, 114])
@pytest.mark.parametrize("gap", [False, True])
def test_ag348_h1_pre_reversal_extreme_does_not_leak_to_incoming_trail(
    request, runtime: str, path: str, side: int, pre_extreme: int, gap: bool
):
    anchor = 103
    stop = anchor + 4
    last = (stop + 3) if gap else anchor
    frame = reduced(
        tape(((100, pre_extreme), (pre_extreme, 109, 110), (110, anchor), (last, stop + 4)), side),
        60,
    )
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan],
        level_mode=mode,
    )
    assert float(frame["high" if side == 1 else "low"].iloc[1]) == float(100 + side * (pre_extreme - 100))
    assert float(frame["open"].iloc[4]) == float(100 + side * (last - 100))
    assert float(frame["open"].iloc[3]) == float(100 + 10 * side)
    assert list(intent.entry_size) == [4.0, 0.0, 2.0, 0.0, 0.0]

    result = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend=runtime, level_mode=mode,
        tick_size=1.0, qty_step=1.0, maintenance_ratio=0.0, slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)

    # pre_extreme in (110, 112): clean reversal (outgoing exits at reversal open 110).
    # pre_extreme == 114: explicit early-exit control (114-5=109 hits bar 2 before reversal).
    # In ALL cases the incoming reversal at 110 anchors at 103 and exits at stop (107/93)
    # when gap=False or gap open (110/90) when gap=True (zero leak).
    reverse = 100 + 10 * side
    outgoing_exit = (100 + 9 * side) if pre_extreme == 114 else reverse
    pos_after_bar2 = 0.0 if pre_extreme == 114 else float(4 * side)
    exit_price = 100 + side * ((last if gap else stop) - 100)
    assert exit_price == (100 + side * 10 if gap else 100 + side * 7)
    expected = [
        (side * 4, 100),
        (-side * 4, outgoing_exit),
        (-side * 2, reverse),
        (side * 2, exit_price),
    ]
    exp_fee = sum(abs(q) * p for q, p in expected) / 256.0
    exp_eq = 1000.0 - sum(q * p for q, p in expected) - exp_fee
    got = {
        "fills": [[float(f.side * f.qty), float(f.price)] for f in result.fills],
        "positions": [float(x) for x in result.positions.iloc[:, 0].tolist()],
        "fees": round(float(result.fees.sum()), 12),
        "equity": round(float(result.equity.iloc[-1]), 12),
    }
    exp = {
        "fills": [[float(q), float(p)] for q, p in expected],
        "positions": [0.0, float(4 * side), pos_after_bar2, float(-2 * side), 0.0],
        "fees": round(exp_fee, 12),
        "equity": round(exp_eq, 12),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity"] += 0.25
    assert _first_diff(bad, exp) == "equity"

    _record(
        {
            "round": "AG348",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "path": path, "side": side, "pre_extreme": pre_extreme, "gap": gap},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("runtime", ["rust", "reference"])
@pytest.mark.parametrize("gap", [False, True])
def test_ag348_h2_reg_reversal_next_bar_trail(request, runtime: str, gap: bool):
    anchor, stop = 103, 107
    last = stop + 3 if gap else anchor
    frame = reduced(tape(((100, 110), (110, 109, 110), (110, anchor), (last, stop + 4)), 1), 60)
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, -1, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan],
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC", backend=runtime, level_mode=IntrabarLevelMode.PRICE_DISTANCE,
        tick_size=1.0, qty_step=1.0, maintenance_ratio=0.0, slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    exit_px = max(last, stop)
    assert [(f.side * f.qty, f.price) for f in res.fills] == [(4, 100), (-4, 110), (-2, 110), (2, exit_px)]
    _record(
        {
            "round": "AG348",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "gap": gap},
        }
    )


@pytest.mark.parametrize("runtime", ["rust", "reference"])
def test_ag348_h3_wide_incoming_trail_does_not_inherit_tight_stop(request, runtime: str):
    # Incoming trailing_value=20 must NOT exit at 107 when bar 3 rises to 111.
    frame = reduced(tape(((100, 110), (110, 109, 110), (110, 103), (103, 111)), 1), 60)
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, -1, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 20, np.nan],
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC", backend=runtime, level_mode=IntrabarLevelMode.PRICE_DISTANCE,
        tick_size=1.0, qty_step=1.0, maintenance_ratio=0.0, slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    assert [(f.side * f.qty, f.price) for f in res.fills] == [(4, 100), (-4, 110), (-2, 110)]
    assert float(res.positions.iloc[-1, 0]) == -2.0
    _record(
        {
            "round": "AG348",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"runtime": runtime},
        }
    )
