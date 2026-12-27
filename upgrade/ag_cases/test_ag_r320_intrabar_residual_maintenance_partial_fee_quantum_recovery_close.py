"""AG320 independent audit: Intrabar residual maintenance across `reference`,
`numba`, and `rust` backends — shifting the carried entry fee by 1 quantum
(`1/2**55`) across the exact maintenance boundary AND changing the Close
recovery price after breach (`128.0` vs `160.0`), verifying liquidation cannot
be undone by a later recovery close, exact fees, positions, and equity.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): backend in (reference, numba, rust),
    path in (OHLC, OLHC), offset in (-1, 0, 1), recover_close in (128.0, 160.0).
    All 3 backends must agree identically on liquidation, carried fee, final
    position, and terminal equity.
  - H2 [ENGINE] (regression, 4 cases): `test_risk_preview_includes_carried_entry_fee`
    subset (backend in (reference, rust), path="OHLC", offset in (-1, 1), gap=True).
  - H3 [GUARD] (new, 1 case): single-field mutation on `liquidated` caught.

Seed: 20261320.
Route: public QuantBTEndpoint.intrabar_bracket_chronological (all 3 backends).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path

import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from tests.q12116.test_chronological_input_funding_replacement import IDX, frame

SEED = 20261320


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("liquidated", "final_pos", "final_equity", "entry_fee"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("backend", ["reference", "numba", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("recover_close", [128.0, 160.0])
def test_ag320_h1_carried_fee_quantum_and_recovery_close_all_backends(
    request, backend: str, path: str, offset: int, recover_close: float
):
    rate = F(1, 1024) + offset * F(1, 2**55)
    capital = F(72) + F(128, 1024)
    low_eq = capital - rate * 128 - 64
    survives = float(low_eq) > 8.0

    prices = frame([128.0] * 5)
    prices.loc[IDX[2], "low"] = 64.0
    prices.loc[IDX[2], "high"] = max(128.0, recover_close)
    prices.loc[IDX[2], "close"] = recover_close
    prices.loc[IDX[3], ["open", "high", "low", "close"]] = recover_close
    prices.loc[IDX[4], ["open", "high", "low", "close"]] = recover_close

    ep = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=backend,
        initial_capital=float(capital),
        leverage=4.0,
        maintenance_ratio=0.125,
        fee_rate=float(rate),
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
        tick_size=1.0,
    )
    res = ep.simulate(
        data=prices,
        symbols=["A"],
        intent=IntrabarIntentTape.from_arrays(
            entry_side=[1, 0, 0, 0, 0], entry_size=[1, 0, 0, 0, 0]
        ),
    )
    exp_eq = float(72.0 + (recover_close - 128.0)) if survives else 0.0
    got = {
        "liquidated": bool(res.liquidated),
        "final_pos": int(res.positions.iloc[-1, 0]),
        "final_equity": round(float(res.equity.iloc[-1]), 9),
        "entry_fee": round(float(res.fills[0].fee), 12),
    }
    exp = {
        "liquidated": not survives,
        "final_pos": int(survives),
        "final_equity": round(exp_eq, 9),
        "entry_fee": round(float(128 * rate), 12),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["liquidated"] = not bad["liquidated"]
    assert _first_diff(bad, exp) == "liquidated"

    _record(
        {
            "round": "AG320",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "backend": backend,
                "path": path,
                "offset": offset,
                "recover_close": recover_close,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("backend", ["reference", "rust"])
@pytest.mark.parametrize("offset", [-1, 1])
def test_ag320_h2_reg_risk_preview_includes_entry_fee(request, backend: str, offset: int):
    rate = F(1, 1024) + offset * F(1, 2**55)
    capital = F(72) + F(128, 1024)
    low = capital - rate * 128 - 64
    prices = frame([128.0] * 5)
    prices.loc[IDX[2], "low"] = 64.0
    prices.loc[IDX[2], "open"] = 64.0
    ep = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC",
        backend=backend,
        initial_capital=float(capital),
        leverage=4.0,
        maintenance_ratio=0.125,
        fee_rate=float(rate),
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
        tick_size=1.0,
    )
    res = ep.simulate(
        data=prices,
        symbols=["A"],
        intent=IntrabarIntentTape.from_arrays(
            entry_side=[1, 0, 0, 0, 0], entry_size=[1, 0, 0, 0, 0]
        ),
    )
    assert res.positions.iloc[-1, 0] == int(float(low) > 8)
    assert res.equity.iloc[-1] == (72 if float(low) > 8 else 0)
    _record(
        {
            "round": "AG320",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"backend": backend, "offset": offset},
        }
    )


def test_ag320_h3_comparator_catches_liquidation_flip(request):
    exp = {"liquidated": True, "final_pos": 0, "final_equity": 0.0, "entry_fee": 0.125}
    bad = deepcopy(exp)
    bad["liquidated"] = False
    assert _first_diff(bad, exp) == "liquidated"
    _record(
        {
            "round": "AG320",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
        }
    )
