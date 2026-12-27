"""AG438. Historical calendar diagnostic and lot threshold under explicit missing prices."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt.core.schema import AccountConfig
from tests.test_mac_p07_portfolio_market_authority import _calendar, _market, _run

SEED = 20261438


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


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("stale_weight", [0.1, 0.2])
@pytest.mark.parametrize("last_b_px", [60.0, 120.0])
@pytest.mark.parametrize("col_order", [("A", "B"), ("B", "A")])
def test_ag438_h1_stale_weight_last_b_prefix_and_col_order(
    request, route: str, stale_weight: float, last_b_px: float, col_order
):
    index = _calendar()
    base_data = {
        "A": _market(index, [100., 100., np.nan, 100.]),
        "B": _market(index, [100., 100., 100., last_b_px]),
    }
    data = {k: base_data[k] for k in col_order}
    targets = pd.DataFrame(
        {k: ([0., .1, stale_weight, 0.] if k == "A" else [0., .1, 0., 0.]) for k in col_order},
        index=index,
    )
    res = _run(data, targets, route, hedge_type="target_weight", initial_capital=1000.)
    accepted = 0.0 if stale_weight == 0.1 else 1.0
    exp_eq_last = 1000.0 + accepted * (last_b_px - 100.0)
    got = {
        "pos_a": [float(x) for x in res.positions["Position_A"].tolist()],
        "pos_b": [float(x) for x in res.positions["Position_B"].tolist()],
        "prefix_eq": [float(x) for x in res.equity.iloc[:3].tolist()],
        "final_eq": float(res.equity.iloc[-1]),
        "turnover": [float(x) for x in res.metadata["turnover_series"].tolist()],
    }
    exp = {
        "pos_a": [0., 1., 1., 0.],
        "pos_b": [0., 1., accepted, 0.],
        "prefix_eq": [1000., 1000., 1000.],
        "final_eq": exp_eq_last,
        "turnover": [0., 200., 100. * (1. - accepted), 100. + accepted * last_b_px],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["pos_a"][2] = 2.0
    assert _first_diff(bad, exp) == "pos_a"

    _record(
        {
            "round": "AG438",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": route, "stale_weight": stale_weight, "last_b_px": last_b_px, "col_order": list(col_order)},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("stale_weight", [0.1, 0.2])
def test_ag438_h1b_dropped_row_vs_nan_row(request, route: str, stale_weight: float):
    index = _calendar()
    data_nan = {"A": _market(index, [100., 100., np.nan, 100.]), "B": _market(index, [100., 100., 100., 60.])}
    data_drop = {"A": _market(index, [100., 100., 100., 100.]).drop(index[2]), "B": _market(index, [100., 100., 100., 60.])}
    targets = pd.DataFrame({"A": [0., .1, stale_weight, 0.], "B": [0., .1, 0., 0.]}, index=index)
    r_nan = _run(data_nan, targets, route, hedge_type="target_weight", initial_capital=1000.)
    try:
        r_drop = _run(data_drop, targets, route, hedge_type="target_weight", initial_capital=1000.)
        assert len(r_nan.positions) == 4
        if len(r_drop.positions) == 3:
            # Dropped row triggers 3-bar inner-joined calendar rather than preserving 4-bar NaN calendar.
            assert r_drop.positions["Position_A"].tolist() == [0., 1., 0.]
            assert r_drop.positions["Position_B"].tolist() == [0., 1., 0.]
            outcome = "INNER_JOIN_LEN_3"
        else:
            assert r_drop.positions["Position_A"].tolist() == r_nan.positions["Position_A"].tolist()
            assert r_drop.positions["Position_B"].tolist() == r_nan.positions["Position_B"].tolist()
            assert float(r_drop.equity.iloc[-1]) == float(r_nan.equity.iloc[-1])
            outcome = "MATCHES_NAN"
    except (ValueError, KeyError) as exc:
        outcome = f"REJECTED:{type(exc).__name__}"
    _record({"round": "AG438", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE", "seed": SEED, "params": {"route": route, "stale_weight": stale_weight}, "outcome": outcome})


@pytest.mark.parametrize("route", ["direct", "prepared"])
def test_ag438_h2_reg_metadata_cannot_carry_mark(request, route: str):
    index = _calendar()
    prices = _market(index, [100., 100., np.nan, 120.])
    target = pd.DataFrame({"A": [0., 0., 1., 0.]}, index=index)
    account = AccountConfig(initial_capital=1000., metadata={"portfolio_max_stale_bars": 1})
    res = _run({"A": prices}, target, route, hedge_type="target_units", account=account)
    assert res.positions["Position_A"].tolist() == [0., 0., 0., 0.]
    assert res.equity.tolist() == [1000.] * 4
    _record({"round": "AG438", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE", "seed": SEED, "params": {"route": route}})


@pytest.mark.parametrize("route", ["direct", "prepared"])
def test_ag438_h3_duplicate_target_timestamps_rejected(request, route: str):
    index = _calendar()
    target = pd.DataFrame({"A": [0., 1., -1., 0., 0.]}, index=index.insert(1, index[1]))
    with pytest.raises(ValueError, match="portfolio target timestamps must be unique"):
        _run({"A": _market(index, [100., 100., 110., 120.])}, target, route, hedge_type="signal_notional", alloc_per_trade=100., initial_capital=1000.)
    _record({"round": "AG438", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD", "seed": SEED, "params": {"route": route}, "expected": "duplicate_timestamp_rejected"})


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("w_a,exp_b", [(0.1999, 0.0), (0.2, 1.0), (0.2001, 1.0)])
def test_ag438_h4_lot_quantization_boundary_explicit_qty_step(request, route: str, w_a: float, exp_b: float):
    index = _calendar()
    data = {
        "A": _market(index, [100., 100., np.nan, 100.]),
        "B": _market(index, [100., 100., 100., 120.]),
    }
    targets = pd.DataFrame({"A": [0., 0.1, w_a, 0.], "B": [0., 0.1, 0., 0.]}, index=index)
    res = _run(
        data, targets, route, hedge_type="target_weight", initial_capital=1000., qty_step=1.0,
    )
    got = {
        "pos_a": [float(x) for x in res.positions["Position_A"].tolist()],
        "pos_b": [float(x) for x in res.positions["Position_B"].tolist()],
        "final_eq": float(res.equity.iloc[-1]),
    }
    exp = {
        "pos_a": [0., 1., 1., 0.],
        "pos_b": [0., 1., exp_b, 0.],
        "final_eq": 1000.0 + exp_b * 20.0,
    }
    assert _first_diff(got, exp) is None
    _record({"round": "AG438", "test_id": request.node.nodeid, "kind": "new", "tag": "BOUNDARY", "seed": SEED, "params": {"route": route, "w_a": w_a, "qty_step": 1.0}, "got": got, "exp": exp})
