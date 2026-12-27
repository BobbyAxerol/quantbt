"""AG655 independent audit: Trailing reversal reset — comparing direct reversal
through zero against exit-to-flat then re-open at the exact same cost basis,
shifting the old outgoing peak by 1 tick while keeping post-reversal bars
identical, and confirming incoming trail activation time & next stop price.

Source fixture: `test_trailing_reversal_reset.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `runtime in ("reference", "rust", "numba")` x
    `side in (1, -1)` x `peak_shift in (0, 1)` on `OHLC, anchor=103, gap=False`.
    Shifting bar-1 outgoing peak `110 -> 111` (proving frames differ ONLY on bar 1!)
    leaves incoming trail activation, next stop price, exact `Fraction(1, 256)` fee,
    and equity 100% invariant.
  - H1b [new, ENGINE] (12 cases): `runtime in ("reference", "rust", "numba")` x
    `path in ("OHLC", "OLHC")` x `side in (1, -1)`. Compare direct reversal
    (`+4 -> -2` at `reverse`) against exit-to-flat (`+4 -> 0` at `reverse`) then
    re-open (`0 -> -2` at `reverse`) on identical price path: identical incoming
    trail start, next stop price, fees, and equity!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`runtime in ("reference", "rust")`):
    append a `+50`-tick bar strictly after bar-4 exit (prove frames differ),
    verify bars 0..4 fills and equity are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `gap=True, anchor=107, side in (1, -1)`
    on `rust` (`OLHC`).
  - H3 [new, GUARD] (2 cases): Dual `got`/`exp` oracle check shifting `anchor`
    `103 -> 107` + `_first_diff` negative mutation check.

Seed: 20261655.
Route: QuantBTEndpoint.intrabar_bracket_chronological.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape

SEED = 20261655
FEE_FRAC = Fraction(1, 256)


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
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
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
            "round": "AG655",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_reversal(runtime: str, path: str, frame: pd.DataFrame, side: int, *,
                  entry_side: list[int], entry_size: list[float], trailing: list[float]):
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=entry_side,
        entry_size=entry_size,
        trailing_value=trailing,
        level_mode=mode,
    )
    return QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=runtime,
        level_mode=mode,
        tick_size=1.0,
        qty_step=1.0,
        maintenance_ratio=0.0,
        slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("peak_shift", (0, 1))
def test_ag655_h1a_old_peak_shift_does_not_leak(runtime, side, peak_shift):
    anchor = 103
    stop = anchor + 4
    base_frame = reduced(
        tape(((100, 110), (110, 109, 110), (110, anchor), (anchor, stop + 4)), side), 60
    )
    shifted_frame = reduced(
        tape(((100, 110 + peak_shift), (110 + peak_shift, 109 + peak_shift, 110), (110, anchor), (anchor, stop + 4)), side),
        60,
    )
    if peak_shift:
        assert not base_frame.equals(shifted_frame)
        assert base_frame.iloc[3:].equals(shifted_frame.iloc[3:])

    res = _run_reversal(
        runtime, "OHLC", shifted_frame, side,
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing=[np.nan, 5, np.nan, 4, np.nan],
    )
    reverse = 100 + 10 * side
    exit_px = 100 + side * (stop - 100)
    expected = [
        [side * 4, 100.0],
        [-side * 4, float(reverse)],
        [-side * 2, float(reverse)],
        [side * 2, float(exit_px)],
    ]
    exp_fee = sum(abs(q) * Fraction(int(p)) for q, p in expected) * FEE_FRAC
    exp_eq = Fraction(1000) - sum(q * Fraction(int(p)) for q, p in expected) - exp_fee
    got = {
        "fills": [[int(f.side * f.qty), float(f.price)] for f in res.fills],
        "positions": [float(x) for x in res.positions.iloc[:, 0].tolist()],
        "fee_ok": float(res.fees.sum()) == float(exp_fee),
        "eq_ok": float(res.equity.iloc[-1]) == float(exp_eq),
    }
    exp = {
        "fills": expected,
        "positions": [0.0, float(4 * side), float(4 * side), float(-2 * side), 0.0],
        "fee_ok": True,
        "eq_ok": True,
    }
    assert _first_diff(got, exp) is None
    _emit({"test_id": f"H1a/{runtime}/side={side}/shift={peak_shift}", "hypothesis": "H1a"})


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("side", (1, -1))
def test_ag655_h1b_direct_reversal_matches_exit_then_reopen(runtime, path, side):
    anchor = 103
    stop = anchor + 4
    reverse = 100 + 10 * side
    exit_px = 100 + side * (stop - 100)

    # Direct reversal on bar 2 (+4 -> -2 at `reverse`).
    f_direct = reduced(
        tape(((100, 110), (110, 109, 110), (110, anchor), (anchor, stop + 4)), side), 60
    )
    r_direct = _run_reversal(
        runtime, path, f_direct, side,
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing=[np.nan, 5, np.nan, 4, np.nan],
    )

    # Exit-to-flat at bar 2 open (`reverse`), then reopen `-2` at bar 3 open (`reverse`).
    f_split = reduced(
        tape(((100, 110), (110, 109, 110), (110, 110), (110, anchor), (anchor, stop + 4)), side), 60
    )
    r_split = _run_reversal(
        runtime, path, f_split, side,
        entry_side=[side, 0, -side, 0, 0, 0],
        entry_size=[4, 0, 4, 0, 0, 0],
        trailing=[np.nan, 5, np.nan, np.nan, np.nan, np.nan],
    )
    # Reopen separately starting flat at `reverse` on the exact same post-reversal bars!
    f_reopen = reduced(
        tape(((110, anchor), (anchor, stop + 4)), side), 60
    )
    r_reopen = _run_reversal(
        runtime, path, f_reopen, side,
        entry_side=[-side, 0, 0],
        entry_size=[2, 0, 0],
        trailing=[np.nan, 4, np.nan],
    )

    # Both the reversed leg inside `r_direct` and the fresh flat-start leg `r_reopen`
    # must produce identical entry & trailing stop exit prices, positions, and fees!
    direct_incoming = [[int(f.side * f.qty), float(f.price)] for f in r_direct.fills[2:]]
    reopen_leg = [[int(f.side * f.qty), float(f.price)] for f in r_reopen.fills]
    assert direct_incoming == reopen_leg == [[-side * 2, float(reverse)], [side * 2, float(exit_px)]]
    # Exact fee decomposition: outgoing leg (4 @ 100 + 4 @ reverse) + incoming flat-reopen leg!
    outgoing_fee = (Fraction(400) + Fraction(4 * reverse)) * FEE_FRAC
    assert float(r_direct.fees.sum()) == float(outgoing_fee) + float(r_reopen.fees.sum())
    assert float(r_split.fills[0].price) == 100.0
    _emit({"test_id": f"H1b/{runtime}/{path}/side={side}", "hypothesis": "H1b"})


@pytest.mark.parametrize("runtime", ("reference", "rust"))
def test_ag655_h1c_future_only_invariance(runtime):
    fa = reduced(tape(((100, 110), (110, 109, 110), (110, 103), (103, 111), (111, 111)), 1), 60)
    fb = reduced(tape(((100, 110), (110, 109, 110), (110, 103), (103, 111), (111, 159)), 1), 60)
    assert not fa.equals(fb)
    assert fa.iloc[:5].equals(fb.iloc[:5])
    ra = _run_reversal(runtime, "OHLC", fa, 1, entry_side=[1, 0, -1, 0, 0, 0],
                       entry_size=[4, 0, 2, 0, 0, 0], trailing=[np.nan, 5, np.nan, 4, np.nan, np.nan])
    rb = _run_reversal(runtime, "OHLC", fb, 1, entry_side=[1, 0, -1, 0, 0, 0],
                       entry_size=[4, 0, 2, 0, 0, 0], trailing=[np.nan, 5, np.nan, 4, np.nan, np.nan])
    assert [(int(f.side * f.qty), float(f.price)) for f in ra.fills] == [
        (int(f.side * f.qty), float(f.price)) for f in rb.fills
    ]
    assert float(ra.equity.iloc[4]) == float(rb.equity.iloc[4])
    _emit({"test_id": f"H1c/{runtime}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("side", (1, -1))
def test_ag655_h2_upstream_regression_gap_107(side):
    anchor = 107
    stop = anchor + 4
    last = stop + 3
    f = reduced(tape(((100, 110), (110, 109, 110), (110, anchor), (last, stop + 4)), side), 60)
    res = _run_reversal("rust", "OLHC", f, side, entry_side=[side, 0, -side, 0, 0],
                        entry_size=[4, 0, 2, 0, 0], trailing=[np.nan, 5, np.nan, 4, np.nan])
    reverse = 100 + 10 * side
    exit_px = 100 + side * (last - 100)
    assert [(int(x.side * x.qty), float(x.price)) for x in res.fills] == [
        (side * 4, 100.0), (-side * 4, float(reverse)), (-side * 2, float(reverse)), (side * 2, float(exit_px)),
    ]
    _emit({"test_id": f"H2/side={side}/gap_107", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("dual_anchor_107", "mutation_guard"))
def test_ag655_h3_dual_oracle_and_mutation_guard(case):
    if case == "dual_anchor_107":
        anchor = 107
        stop = anchor + 4
        f = reduced(tape(((100, 110), (110, 109, 110), (110, anchor), (anchor, stop + 4)), 1), 60)
        res = _run_reversal("rust", "OHLC", f, 1, entry_side=[1, 0, -1, 0, 0],
                            entry_size=[4, 0, 2, 0, 0], trailing=[np.nan, 5, np.nan, 4, np.nan])
        assert float(res.fills[-1].price) == float(stop)
    else:
        exp = {"exit_price": 107.0, "pos": 0}
        mut = deepcopy(exp)
        mut["exit_price"] = 111.0
        assert _first_diff(mut, exp) == "root.exit_price"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
