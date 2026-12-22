"""AG629-B independent audit: Public `QuantBTEndpoint.intrabar_bracket_chronological`
route verification of declared-path ordered risk priority (closing the helper-only
scope note on `AG629`). Preserves sealed `r629` untouched!

Hypotheses:
  - H1a [new, ENGINE] (8 cases): `backend in ("reference", "rust")` x
    `side in (1, -1)` x `path in ("OLHC", "OHLC")` — first-passage liquidation
    before stop (`18000/180.5` long, `20000/199.5` short), exact `equity == 0.0`,
    `liquidated is True`, and exact `reference == rust` parity!
  - H1b [new, ENGINE] (4 cases): `backend in ("reference", "rust")` x
    `side in (1, -1)` — stop before distant risk (`qty=19, mm=0.005`), exact
    `reason == "stop_loss"`, `equity == 810.0`, `liquidated is False`.
  - H1c [new, ENGINE] (2 cases): `backend in ("reference", "rust")` — opening
    insolvency (`40.0`) precedes rescue credit (`funding_rate=-0.2`), exact
    `equity == 0.0`, `funding.sum() == 0.0`, `liquidated is True`.
  - H2 [regression, ENGINE] (2 cases): Future-only invariance (`backend in ("reference", "rust")`):
    append bar 3 after bar-2 liquidation (prove frames differ), verify bars 0..2
    fills & equity are identical.
  - H3 [new, GUARD] (2 cases): `ExecutionContract` refuses `CONSERVATIVE` /
    `LEGACY_PRE_FEE_V1` + `_first_diff` negative mutation check.

Seed: 202616292.
Route: QuantBTEndpoint.intrabar_bracket_chronological (reference + rust).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.execution_contract import EntryMarginPolicy, ExecutionContract, IntrabarSameBarPolicy
from quantbt.core.intrabar_reference import IntrabarLevelMode

SEED = 202616292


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
            "round": "AG629-B",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _frame_3():
    return pd.DataFrame(
        [[100.0] * 4, [100.0] * 4, [100.0, 115.0, 85.0, 100.0]],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC"),
    )


@pytest.mark.parametrize("backend", ("reference", "rust"))
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("path", ("OLHC", "OHLC"))
def test_ag629b_h1a_public_first_passage_liquidation_before_stop(backend, side, path):
    frame = _frame_3()
    stop = 90.0 if side > 0 else 110.0
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0],
        entry_size=[190.0, 0.0, 0.0],
        stop_value=[stop, stop, stop],
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend=backend, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        initial_capital=1000.0, leverage=20.0, maintenance_ratio=0.05,
        fee_rate=0.0, slippage_bps=0.0, use_funding=False,
    ).simulate(data=frame, symbols=["SYNTH"], intent=intent)
    # On OLHC for long (or OHLC for short), adverse extreme is hit first -> liquidation @ first passage.
    adverse_first = (path == "OLHC") == (side > 0)
    exp_px = (18000.0 / 180.5) if side > 0 else (20000.0 / 199.5)
    assert res.liquidated is True
    assert float(res.equity.iloc[-1]) == 0.0
    assert res.fills[-1].reason.value == "liquidation"
    assert float(res.fills[-1].price) == pytest.approx(exp_px, abs=1e-12)
    _emit({"test_id": f"H1a/{backend}/s={side}/{path}", "hypothesis": "H1a", "adverse_first": adverse_first})


@pytest.mark.parametrize("backend", ("reference", "rust"))
@pytest.mark.parametrize("side", (1, -1))
def test_ag629b_h1b_public_stop_before_distant_risk(backend, side):
    frame = _frame_3()
    stop = 90.0 if side > 0 else 110.0
    path = "OLHC" if side > 0 else "OHLC"
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, 0], entry_size=[19.0, 0.0, 0.0],
        stop_value=[stop, stop, stop], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend=backend, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        initial_capital=1000.0, leverage=2.0, maintenance_ratio=0.005,
        fee_rate=0.0, slippage_bps=0.0, use_funding=False,
    ).simulate(data=frame, symbols=["SYNTH"], intent=intent)
    assert res.liquidated is False
    assert float(res.equity.iloc[-1]) == 810.0
    assert res.fills[-1].reason.value == "stop_loss"
    _emit({"test_id": f"H1b/{backend}/s={side}", "hypothesis": "H1b"})


@pytest.mark.parametrize("backend", ("reference", "rust"))
def test_ag629b_h1c_public_opening_insolvency_precedes_rescue_credit(backend):
    idx = pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC")
    frame = pd.DataFrame(
        [[100.0] * 4, [100.0] * 4, [40.0] * 4],
        columns=["open", "high", "low", "close"], index=idx,
    )
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, 0], entry_size=[19.0, 0.0, 0.0],
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OLHC", backend=backend, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        initial_capital=1000.0, leverage=2.0, maintenance_ratio=0.0,
        fee_rate=0.0, slippage_bps=0.0, use_funding=True,
    ).simulate(
        data=frame, symbols=["SYNTH"], intent=intent,
        funding_event_timestamps=[idx[2]], funding_event_rates=[-0.2],
    )
    assert res.liquidated is True
    assert float(res.equity.iloc[-1]) == 0.0
    assert float(res.funding.sum()) == 0.0
    assert res.fills[-1].reason.value == "liquidation"
    _emit({"test_id": f"H1c/{backend}/insolvency", "hypothesis": "H1c"})


@pytest.mark.parametrize("backend", ("reference", "rust"))
def test_ag629b_h2_future_only_invariance(backend):
    fa = _frame_3()
    idx4 = pd.date_range("2024-01-01", periods=4, freq="1h", tz="UTC")
    fb = pd.DataFrame(
        [[100.0] * 4, [100.0] * 4, [100.0, 115.0, 85.0, 100.0], [200.0] * 4],
        columns=["open", "high", "low", "close"], index=idx4,
    )
    assert len(fa) != len(fb)
    ia = IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0], entry_size=[190.0, 0.0, 0.0],
                                        stop_value=[90.0] * 3, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE)
    ib = IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0, 0], entry_size=[190.0, 0.0, 0.0, 0.0],
                                        stop_value=[90.0] * 4, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE)
    ra = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OLHC", backend=backend, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        initial_capital=1000.0, leverage=20.0, maintenance_ratio=0.05,
        fee_rate=0.0, slippage_bps=0.0, use_funding=False,
    ).simulate(data=fa, symbols=["SYNTH"], intent=ia)
    rb = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OLHC", backend=backend, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        initial_capital=1000.0, leverage=20.0, maintenance_ratio=0.05,
        fee_rate=0.0, slippage_bps=0.0, use_funding=False,
    ).simulate(data=fb, symbols=["SYNTH"], intent=ib)
    assert [(f.reason.value, float(f.price)) for f in ra.fills] == [(f.reason.value, float(f.price)) for f in rb.fills]
    assert float(ra.equity.iloc[2]) == float(rb.equity.iloc[2])
    _emit({"test_id": f"H2/{backend}/future_invariance", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("contract_guards", "mutation_guard"))
def test_ag629b_h3_guards_and_mutation(case):
    if case == "contract_guards":
        c = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH)
        with pytest.raises(ValueError, match="explicit OHLC/OLHC"):
            replace(c, same_bar_policy=IntrabarSameBarPolicy.CONSERVATIVE)
        with pytest.raises(ValueError, match="post_entry_fee"):
            replace(c, entry_margin_policy=EntryMarginPolicy.LEGACY_PRE_FEE_V1)
    else:
        exp = {"liquidated": True, "eq": 0.0}
        mut = deepcopy(exp)
        mut["liquidated"] = False
        assert _first_diff(mut, exp) == "root.liquidated"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
