"""AG432 independent audit: Owned stop gap recovery (`test_owned_amend_trigger_boundary.py`
& `test_owned_stop_gap_recovery.py`). After SL (5 lots) fills `clip=2` across gap
bar 2, shifts exactly 1 lot of recovery capacity between bar 4 and bar 5 keeping
sum == `3` (`(cap_rec, 3 - cap_rec)` for `cap_rec in (1, 2)`), with two distinct
recovery Opens both exceeding old TP (`10%`: `rec_delta in (12, 15)`), comparing
no-amend control (`edit=None`) vs widening stop (`edit=0, stop=0.20`) during
the bar-3 wait, mirrored `long`/`short` on V4/V5 and `python`/`rust`, with
`fee = 1/256` and `slippage_bps = 312.5` (`1/32`)!

Hypotheses:
  - H1 [new, ENGINE] (48 cases): backend in ("python", "rust"), clock in (4, 5),
    side in (1, -1), cap_rec in (1, 2), rec_delta in (12, 15), edit in (None, 0).
  - H2 [regression, ENGINE] (4 cases): reference `test_only_the_latched_stop_can_claim_rebound_capacity`
    (`clip=2, edit=0, rebound=True`, backend in ("python", "rust"), side in (1, -1)).
  - H3 [new, GUARD] (2 cases): wrong book (`symbol="Y"`, `owner="beta"`) rejects
    amend (`reject == 1`, zero reprice).

Seed: 20261432.
Route: QuantBTEndpoint native_event (python/rust, V4/V5).
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.core.owned_protection import protection_ids
from tests.q12116.test_gap_stop_competition import candle
from tests.q12116.test_owned_amend_trigger_boundary import amend, base, check
from tests.q12116.test_r3_b_chronology import FLAT, _endpoint, _market, _run

SEED = 20261432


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
@pytest.mark.parametrize("clock", [4, 5])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("cap_rec", [1, 2])
@pytest.mark.parametrize("rec_delta", [12, 15])
@pytest.mark.parametrize("edit", [None, 0])
def test_ag432_h1_stop_gap_recovery_capacity_shift_and_amend(
    request, backend: str, clock: int, side: int, cap_rec: int, rec_delta: int, edit
):
    gap = 100 - side * 9
    recovery = 100 + side * rec_delta
    frame = _market(FLAT, FLAT, (gap,) * 4, FLAT, (recovery,) * 4, FLAT)
    entry = base(frame, side)
    orders = [entry] if edit is None else [entry, amend(frame, entry, edit, stop=0.20)]
    out = _run(
        frame, orders, clock, backend,
        capacity=(0, 5, 2, 0, cap_rec, 3 - cap_rec),
        fee=1 / 256,
        slippage_bps=312.5,
    )
    tp, sl, _ = protection_ids(entry)
    exp_fills = [
        ["base", 5 * side, 100 * (1 + side / 32)],
        [sl, -side * 2, gap * (1 - side / 32)],
        [sl, -side * cap_rec, recovery * (1 - side / 32)],
        [sl, -side * (3 - cap_rec), 100 * (1 - side / 32)],
    ]
    exp_fees = sum(abs(q) * p for _, q, p in exp_fills) / 256
    exp_eq = 1000 - sum(q * p for _, q, p in exp_fills) - exp_fees
    events = out.metadata["chronology_lifecycle_v1"]

    got = {
        "fills": [[f.order_id, int(f.signed_qty), float(f.price)] for f in out.fills],
        "triggers": events.loc[events.event_name == "trigger", "order_id"].tolist(),
        "tp_filled": tp in events.loc[events.event_name == "fill", "order_id"].tolist(),
        "final_pos": int(out.positions.iloc[-1, 0]),
        "fees": float(out.fees.sum()),
        "equity": float(out.equity.iloc[-1]),
    }
    exp = {
        "fills": exp_fills,
        "triggers": [sl],
        "tp_filled": False,
        "final_pos": 0,
        "fees": float(exp_fees),
        "equity": float(exp_eq),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][2][0] = tp
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG432",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "clock": clock, "side": side, "cap_rec": cap_rec, "rec_delta": rec_delta, "edit": edit},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("side", [1, -1])
def test_ag432_h2_reg_rebound_capacity_baseline(request, backend: str, side: int):
    gap = 100 - side * 9
    recovery = 114 if side == 1 else 87
    frame = _market(FLAT, FLAT, (gap,) * 4, FLAT, (recovery,) * 4, FLAT)
    entry = base(frame, side)
    out = _run(
        frame, [entry, amend(frame, entry, 0, stop=0.20)], 5, backend,
        capacity=(0, 5, 2, 0, 3, 5), fee=1 / 256, slippage_bps=312.5,
    )
    tp, sl, _ = protection_ids(entry)
    assert [f.order_id for f in out.fills] == ["base", sl, sl]
    assert tp not in [f.order_id for f in out.fills]
    _record(
        {
            "round": "AG432",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "side": side},
        }
    )


@pytest.mark.parametrize("symbol,owner", [("Y", "alpha"), ("X", "beta")])
def test_ag432_h3_wrong_book_amend_rejected(request, symbol: str, owner: str):
    frame = _market(FLAT, FLAT, FLAT, FLAT, candle(1, 0, 4, 0), FLAT)
    entry = base(frame, 1)
    cmd = amend(frame, entry, 0, symbol=symbol, owner=owner, stop=0.09)
    out = _endpoint(frame, 5, "rust", fee=1 / 256).simulate(
        data={"X": frame, "Y": frame}, symbols=["X", "Y"], order_commands=[entry, cmd]
    )
    check(out, 1, [("base", 5, 100)], rejected=True)
    _record(
        {
            "round": "AG432",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"symbol": symbol, "owner": owner},
            "expected": "wrong_book_rejected",
        }
    )
