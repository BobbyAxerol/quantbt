"""AG451. Historical capture only on a535935 and e2d27fc. H2 reproduces
lost calendar dates and must not be used to validate the repaired runtime.
Use tests/q12116/test_portfolio_sparse_daily_exits.py for correct economics."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tests.test_mac_p07_portfolio_market_authority import _market, _run

SEED = 20261451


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


def _cal5(tz: str) -> pd.DatetimeIndex:
    return pd.date_range("2025-01-01", periods=5, freq="1D", tz=tz)


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("bc_last", [60.0, 120.0])
@pytest.mark.parametrize("order", [("A", "B", "C"), ("C", "B", "A")])
@pytest.mark.parametrize("tz", ["UTC", "Asia/Ho_Chi_Minh"])
def test_ag451_h1_3sym_explicit_full_calendar_exact_nav_and_turnover(
    request, route: str, bc_last: float, order, tz: str
):
    idx = _cal5(tz)
    base_data = {
        "A": _market(idx, [100., 100., np.nan, np.nan, 100.]),
        "B": _market(idx, [100., 100., 100., np.nan, bc_last]),
        "C": _market(idx, [100., 100., np.nan, 100., bc_last]),
    }
    data = {k: base_data[k] for k in order}
    # At t1 buy 1 lot each (0.1 weight of 1000); t2 exit B; t3 exit C; t4 exit A.
    targets = pd.DataFrame(
        {
            "A": [0., 0.1, 0.1, 0.1, 0.],
            "B": [0., 0.1, 0., 0., 0.],
            "C": [0., 0.1, 0.1, 0., 0.],
        },
        index=idx,
    )[list(order)]
    res = _run(data, targets, route, hedge_type="target_weight", initial_capital=1000., qty_step=1.0)
    got = {
        "pos_a": [float(x) for x in res.positions["Position_A"].tolist()],
        "pos_b": [float(x) for x in res.positions["Position_B"].tolist()],
        "pos_c": [float(x) for x in res.positions["Position_C"].tolist()],
        "equity": [float(x) for x in res.equity.tolist()],
        "turnover": [float(x) for x in res.metadata["turnover_series"].tolist()],
    }
    exp = {
        "pos_a": [0., 1., 1., 1., 0.],
        "pos_b": [0., 1., 0., 0., 0.],
        "pos_c": [0., 1., 1., 0., 0.],
        "equity": [1000., 1000., 1000., 1000., 1000.],
        "turnover": [0., 300., 100., 100., 100.],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["turnover"][2] = 0.0
    assert _first_diff(bad, exp) == "turnover"

    _record({
        "round": "AG451", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"route": route, "bc_last": bc_last, "order": list(order), "tz": tz},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("route", ["direct", "prepared"])
@pytest.mark.parametrize("bc_last", [60.0, 120.0])
def test_ag451_h2_inferred_dropped_rows_vs_explicit_calendar(
    request, route: str, bc_last: float
):
    idx = _cal5("UTC")
    data_drop = {
        "A": _market(idx, [100., 100., 100., 100., 100.]).drop([idx[2], idx[3]]),
        "B": _market(idx, [100., 100., 100., 100., bc_last]).drop([idx[3]]),
        "C": _market(idx, [100., 100., 100., 100., bc_last]).drop([idx[2]]),
    }
    targets = pd.DataFrame(
        {"A": [0., 0.1, 0.1, 0.1, 0.], "B": [0., 0.1, 0., 0., 0.], "C": [0., 0.1, 0.1, 0., 0.]},
        index=idx,
    )
    res = _run(data_drop, targets, route, hedge_type="target_weight", initial_capital=1000., qty_step=1.0)
    # Known AG438 behavior on a535935: inferred calendar inner-joins on common timestamps (t0, t1, t4).
    got_len = len(res.positions)
    assert got_len == 3
    assert res.positions["Position_A"].tolist() == [0., 1., 0.]
    assert res.positions["Position_B"].tolist() == [0., 1., 0.]
    assert res.positions["Position_C"].tolist() == [0., 1., 0.]
    _record({
        "round": "AG451", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"route": route, "bc_last": bc_last, "mode": "inferred_drop"},
        "got": {"len": got_len, "final_eq": float(res.equity.iloc[-1])},
        "note": "known_ag438_inner_join_on_inferred_calendar",
    })


@pytest.mark.parametrize("route", ["direct", "prepared"])
def test_ag451_h3_empty_rows_handled_cleanly(request, route: str):
    idx = _cal5("UTC")[:0]
    data = {"A": _market(idx, [])}
    targets = pd.DataFrame({"A": pd.Series([], dtype=float)}, index=idx)
    res = _run(data, targets, route, hedge_type="target_weight", initial_capital=1000.)
    assert len(res.positions) == 0 and len(res.equity) == 0
    _record({
        "round": "AG451", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"route": route},
        "outcome": "empty_result_len_0",
    })
