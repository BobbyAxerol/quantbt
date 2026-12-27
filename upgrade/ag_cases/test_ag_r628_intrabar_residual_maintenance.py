"""AG628 independent audit: Intrabar residual maintenance with sub-ULP carried
entry fee (`rate = 1/1024 + offset * 2^-55`) across reference, numba, and rust,
both OHLC/OLHC paths, gap vs wick, plus future-bar invariance and negative
mutation check!

Source fixture: `test_intrabar_residual_maintenance.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): `backend in ("reference", "numba", "rust")` x
    `path in ("OHLC", "OLHC")` x `offset in (-1, 1)` x `gap in (True, False)`.
    Independent `Fraction` oracle verifies exact entry fee `128 * rate`,
    liquidation decision `int(float(low) > 8)`, and terminal equity (`72` vs `0`).
  - H2 [regression, ENGINE] (2 cases): `offset == 0` boundary (`path in ("OHLC", "OLHC")`,
    `backend="rust"`, `gap=False`).
  - H3 [new, GUARD] (2 cases): Future bar 4 perturbation after bar 2 liquidation/survival
    (`offset in (-1, 1)`) + `_first_diff` negative mutation check.

Seed: 20261628.
Route: QuantBTEndpoint.intrabar_bracket_chronological (reference/numba/rust).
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

SEED = 20261628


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG628",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_residual(backend: str, path: str, offset: int, gap: bool, bar4_px: float = 128.0):
    rate = F(1, 1024) + offset * F(1, 2**55)
    capital = F(72) + F(128, 1024)
    low = capital - rate * 128 - 64
    prices = frame([128.0, 128.0, 128.0, 128.0, bar4_px])
    prices.loc[IDX[2], "low"] = 64.0
    if gap:
        prices.loc[IDX[2], "open"] = 64.0
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend=backend, initial_capital=float(capital),
        leverage=4.0, maintenance_ratio=0.125, fee_rate=float(rate),
        slippage_bps=0.0, use_funding=False, qty_step=1.0, tick_size=1.0,
    ).simulate(
        data=prices, symbols=["A"],
        intent=IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0, 0, 0], entry_size=[1, 0, 0, 0, 0]),
    )
    survive = float(low) > 8.0
    return res, float(128 * rate), int(survive), (72.0 if survive else 0.0)


@pytest.mark.parametrize("backend", ("reference", "numba", "rust"))
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("offset", (-1, 1))
@pytest.mark.parametrize("gap", (True, False))
def test_ag628_h1a_residual_fee_maintenance(request, backend: str, path: str, offset: int, gap: bool):
    res, exp_fee, exp_pos, exp_eq = _run_residual(backend, path, offset, gap)
    got = {"fee": float(res.fills[0].fee), "pos_end": float(res.positions.iloc[-1, 0]), "eq": float(res.equity.iloc[-1])}
    exp = {"fee": exp_fee, "pos_end": float(exp_pos), "eq": exp_eq}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"backend": backend, "path": path, "offset": offset, "gap": gap},
        "clock": {"path": path, "gap": gap},
        "got": got,
        "exp": exp,
        "fills": [[float(f.price), float(f.qty)] for f in res.fills],
        "branch_evidence": {"sub_ulp_offset": offset},
    })


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_ag628_h2_regression_offset_zero(request, path: str):
    res, exp_fee, exp_pos, exp_eq = _run_residual("rust", path, 0, False)
    got = {"fee": float(res.fills[0].fee), "pos_end": float(res.positions.iloc[-1, 0]), "eq": float(res.equity.iloc[-1])}
    exp = {"fee": exp_fee, "pos_end": float(exp_pos), "eq": exp_eq}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"path": path, "offset": 0},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("offset", (-1, 1))
def test_ag628_h3_future_bar_and_mutation_guard(request, offset: int):
    r0, _, exp_pos, exp_eq = _run_residual("rust", "OHLC", offset, False, bar4_px=128.0)
    r1, _, _, _ = _run_residual("rust", "OHLC", offset, False, bar4_px=150.0)
    assert int(r0.positions.iloc[2, 0]) == int(r1.positions.iloc[2, 0]) == exp_pos
    assert float(r0.equity.iloc[2]) == float(r1.equity.iloc[2]) == exp_eq
    sample = {"pos": float(r0.positions.iloc[-1, 0])}
    mut = deepcopy(sample)
    mut["pos"] = 1.0 - mut["pos"]
    assert _first_diff(mut, sample) == "root.pos"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"offset": offset},
        "clock": {"guard": "future_invariance_bar4"},
        "got": sample,
        "exp": {"pos": float(exp_pos)},
        "branch_evidence": {"mut_check": "root.pos"},
    })
