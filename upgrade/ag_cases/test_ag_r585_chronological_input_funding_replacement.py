"""AG585. chronological input funding replacement."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import pickle

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.event import REJECT_FOK_INSUFFICIENT_QUANTITY
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.orders import OrderAction
from quantbt.core.schema import OrderSide, OrderType, TimeInForce
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics

from tests.q12116.test_chronological_input_funding_replacement import (
    IDX,
    SYMBOL,
    endpoint,
    frame,
    place,
    prepared_result,
    reversal,
)

SEED = 20261585
CLOCKS = [(ChronologicalOHLCV1, "V4"), (CloseIngressOHLCV1, "V5")]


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
            "round": "AG585",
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


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock,cid", CLOCKS)
@pytest.mark.parametrize("embedded", [None, 0.01])
def test_ag585_h1a_prepared_funding_same_clock(
    request, runtime: str, clock, cid: str, embedded: float | None
):
    market = endpoint(runtime, clock, multiplier=10.0, use_funding=True, funding_rate=FundingEventRates(pd.Series(0.01, index=IDX[2:3])))
    data = frame([100.0, 100.0, 110.0, 90.0, 90.0])
    raw = market.simulate(data=data, order_commands=reversal(), symbols=[SYMBOL])
    if embedded is not None:
        data["funding_rate"] = embedded
        data["funding_event_mask"] = data.index == IDX[2]
    prepared = prepared_result(market, data, reversal(), multiplier=10.0)
    exp_funding = -11.0 if clock is ChronologicalOHLCV1 else 22.0
    pd.testing.assert_series_equal(raw.funding, prepared.funding, check_freq=False)
    pd.testing.assert_series_equal(raw.equity, prepared.equity, check_freq=False)
    pkl = pickle.loads(pickle.dumps(prepared))
    grp = completed_outcome_metrics(pkl)
    assert grp["status"] == "available"
    got = {"funding_sum": round(float(prepared.funding.sum()), 6), "fees_sum": round(float(prepared.fees.sum()), 6), "pickle_ok": True}
    exp = {"funding_sum": exp_funding, "fees_sum": 6.2, "pickle_ok": True}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["funding_sum"] += 1.0
    assert _first_diff(mut, exp) == "root.funding_sum"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"runtime": runtime, "clock": cid, "embedded": embedded},
        "clock": {"profile": cid},
        "got": got,
        "exp": exp,
        "fills": [[f.symbol, float(f.qty), float(f.price)] for f in prepared.fills],
        "raw_row_count": len(prepared.fills),
        "raw_total_lots": float(sum(f.qty for f in prepared.fills)),
        "branch_evidence": {"mut_check": "root.funding_sum"},
    })


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock,cid", CLOCKS)
@pytest.mark.parametrize("cause", ["position", "capacity"])
def test_ag585_h1a_fok_replace_retains_protection(
    request, runtime: str, clock, cid: str, cause: str
):
    data = frame([100.0, 100.0, 100.0, 100.0, 90.0])
    data.loc[IDX[3], "high"] = 130.0
    held = 2.0 if cause == "capacity" else 1.0
    at_replace = 1.0 if cause == "capacity" else 2.0
    capacity = CandleFillCapacityV1(((0.0,), (2.0,), (at_replace,), (2.0,), (2.0,)))
    working = place(1, "tp", OrderSide.SELL, held, order_type=OrderType.LIMIT, price=130.0, reduce_only=True)
    replacement = replace(working, timestamp=IDX[2], action=OrderAction.REPLACE, order_id="new", target_order_id="tp", order_type=OrderType.MARKET, price=None, qty=2.0, tif=TimeInForce.FOK)
    result = endpoint(runtime, clock, capacity=capacity, use_funding=False).simulate(data=data, symbols=[SYMBOL], order_commands=(place(1, "entry", qty=held), working, replacement))
    events = result.metadata["chronology_lifecycle_v1"]
    refusals = events.loc[(events["event_name"] == "reject") & (events["order_id"] == "new")]
    got = {
        "fills": [[f.order_id, float(f.qty), float(f.price)] for f in result.fills],
        "reject_codes": [int(x) for x in refusals["reject_code"].tolist()],
        "end_pos": float(result.positions.iloc[-1, 0]),
    }
    exp = {
        "fills": [["entry", held, 100.0], ["tp", held, 130.0]],
        "reject_codes": [int(REJECT_FOK_INSUFFICIENT_QUANTITY)],
        "end_pos": 0.0,
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["end_pos"] += 1.0
    assert _first_diff(mut, exp) == "root.end_pos"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"runtime": runtime, "clock": cid, "cause": cause},
        "clock": {"profile": cid},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": float(sum(x[1] for x in got["fills"])),
        "branch_evidence": {"mut_check": "root.end_pos"},
    })


@pytest.mark.parametrize("runtime", ["python", "rust"])
@pytest.mark.parametrize("clock,cid", CLOCKS)
def test_ag585_h1b_future_bar_invariance(request, runtime: str, clock, cid: str):
    d1 = frame([100.0, 90.0, 120.0, 115.0, 110.0])
    d2 = frame([100.0, 90.0, 120.0, 115.0, 125.0])
    assert float(d1.iloc[4]["close"]) != float(d2.iloc[4]["close"])
    mkt = endpoint(runtime, clock, use_funding=False)
    tape = (place(1, "e"),)
    r1 = mkt.simulate(data=d1, symbols=[SYMBOL], order_commands=tape)
    r2 = mkt.simulate(data=d2, symbols=[SYMBOL], order_commands=tape)
    g1 = {"fill_px": float(r1.fills[0].price), "eq_3": round(float(r1.equity.iloc[3]), 6)}
    g2 = {"fill_px": float(r2.fills[0].price), "eq_3": round(float(r2.equity.iloc[3]), 6)}
    assert _first_diff(g1, g2) is None
    mut = deepcopy(g1)
    mut["eq_3"] += 1.0
    assert _first_diff(mut, g2) == "root.eq_3"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"runtime": runtime, "clock": cid},
        "clock": {"future_bar": 4},
        "got": g1,
        "exp": g2,
        "fills": [[SYMBOL, 1.0, g1["fill_px"]]],
        "raw_row_count": 1,
        "raw_total_lots": 1.0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.eq_3"},
    })


@pytest.mark.parametrize("runtime", ["python", "rust"])
def test_ag585_h2_regression_row_permutation(request, runtime: str):
    data = {SYMBOL: frame([100.0, 90.0, 120.0, 115.0, 110.0]), "F": frame([210.0, 230.0, 220.0, 225.0, 240.0])}
    mkt = endpoint(runtime, ChronologicalOHLCV1, use_funding=False)
    tape = (place(1, "e"), place(1, "f", symbol="F"))
    expected = mkt.simulate(data=data, order_commands=tape)
    permuted = {SYMBOL: data[SYMBOL].iloc[[0, 2, 1, 3, 4]], "F": data["F"].iloc[[1, 0, 2, 4, 3]]}
    res = mkt.simulate(data=permuted, order_commands=tape)
    assert [(f.symbol, f.price) for f in res.fills] == [(SYMBOL, 90.0), ("F", 230.0)]
    pd.testing.assert_series_equal(res.equity, expected.equity, check_freq=False)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"runtime": runtime},
        "clock": {"regression": "row_permutation"},
        "got": {"fills": [[f.symbol, float(f.price)] for f in res.fills]},
        "exp": {"fills": [[SYMBOL, 90.0], ["F", 230.0]]},
        "fills": [[f.symbol, float(f.qty), float(f.price)] for f in res.fills],
        "raw_row_count": 2,
        "raw_total_lots": 2.0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("conflict", [0.0, 0.01])
def test_ag585_h3_disagreeing_funding_sources_guard(request, conflict: float):
    data = frame([100.0, 100.0, 110.0, 90.0, 90.0]).assign(funding_rate=0.015, funding_event_mask=IDX == IDX[2])
    mkt = endpoint("rust", CloseIngressOHLCV1, use_funding=True, funding_rate=conflict)
    with pytest.raises(ValueError, match="conflicts with prepared funding") as e1:
        prepared_result(mkt, data, reversal())
    with pytest.raises(ValueError, match="conflicts with frame funding") as e2:
        mkt.simulate(data=data, order_commands=reversal(), symbols=[SYMBOL])
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"conflict": conflict},
        "clock": {"guard": "disagreeing_funding_sources"},
        "got": {"errors": [type(e1.value).__name__, type(e2.value).__name__]},
        "exp": {"errors": ["ValueError", "ValueError"]},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "conflicts_with_funding"},
    })
