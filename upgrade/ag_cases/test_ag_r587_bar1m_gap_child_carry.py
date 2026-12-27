"""AG587. bar1m gap child carry."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import ARRIVAL, protection_request

SEED = 20261587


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
            "round": "AG587",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_carry(feedback, path: str, second: int, depth: int, cut: int):
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    bars[1]["payload"].update(open=str(second), high=str(second), low=str(second), close=str(second), volume=str(depth))
    market = replace(market, execution_minutes=m.bundle("improved-entry-stop", (bars,), assets=m.ASSETS))
    req = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        snap = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"stop")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        direct = warm.result(finalize=True)
    packet = m.Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold, state = m.Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=snap.fingerprint, caller_schema=m.CALLER)
    with cold:
        assert state == b"stop"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        resumed = cold.result(finalize=True)
        assert m.facts(resumed) == m.facts(direct)
        assert resumed.native.modeled_bar_path_fills_v1() == direct.native.modeled_bar_path_fills_v1()
    return market, direct


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("second", [84, 85, 101])
def test_ag587_h1a_better_entry_stop_gap(request, feedback, path: str, second: int):
    _, direct = _run_carry(feedback, path, second, 3, m.C3 + 19)
    sold = 3 if second >= 85 else 0
    actual_fills = [
        [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
        for r in m.fills(direct)
    ]
    exp_fills = [[100, 88, 3, int(m.C3)]]
    if sold:
        exp_fills.append([101, second, -sold, int(m.C4)])
    cash = 20000 - 3 * 88 + sold * second
    got = {
        "fills": actual_fills,
        "cash": int(sum(m.balances(direct)[0, 0][:3])),
        "base": int(sum(m.balances(direct)[0, 1][:3])),
        "nav": int(direct.nav),
    }
    exp = {"fills": exp_fills, "cash": cash, "base": 3 - sold, "nav": cash + 100 * (3 - sold)}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    assert [(r["order_id"], r["economic_at"]) for r in m.reports(direct) if r["report_kind"] == 1] == [(100, ARRIVAL - 1), (101, m.C3)]
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "path": path, "second": second},
        "clock": {"cut": int(m.C3) + 19, "stop_limit": 85},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[2]) for r in actual_fills),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("second", [85, 101])
def test_ag587_h1b_excess_depth_invariance(request, path: str, second: int):
    m3, d3 = _run_carry(m.FEEDBACK_POLICIES[0], path, second, 3, m.C3 + 19)
    m5, d5 = _run_carry(m.FEEDBACK_POLICIES[0], path, second, 5, m.C3 + 19)
    assert m3.execution_minutes.rows[1].to_dict()["payload"]["volume"] != m5.execution_minutes.rows[1].to_dict()["payload"]["volume"]
    g3 = {"fills": [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in m.fills(d3)], "nav": int(d3.nav)}
    g5 = {"fills": [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in m.fills(d5)], "nav": int(d5.nav)}
    assert _first_diff(g3, g5) is None
    mut = deepcopy(g3)
    mut["nav"] += 1
    assert _first_diff(mut, g5) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"path": path, "second": second},
        "clock": {"depths": [3, 5]},
        "got": g3,
        "exp": g5,
        "fills": g3["fills"],
        "raw_row_count": len(g3["fills"]),
        "raw_total_lots": sum(abs(r[2]) for r in g3["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag587_h2_regression_partial_depth1(request, path: str):
    _, direct = _run_carry(m.FEEDBACK_POLICIES[0], path, 101, 1, m.C3)
    actual_fills = [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in m.fills(direct)]
    assert actual_fills == [[100, 88, 3], [101, 101, -1]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"path": path},
        "clock": {"regression": "depth1_second101"},
        "got": {"fills": actual_fills, "nav": int(direct.nav)},
        "exp": {"fills": [[100, 88, 3], [101, 101, -1]], "nav": 20000 - 264 + 101 + 200},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[2]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("depth", [1, 3])
def test_ag587_h3_below_stop_limit_guard(request, depth: int):
    _, direct = _run_carry(m.FEEDBACK_POLICIES[0], "OHLC", 84, depth, m.C3)
    actual_fills = [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in m.fills(direct)]
    assert actual_fills == [[100, 88, 3]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"depth": depth},
        "clock": {"guard": "below_stop_limit_85"},
        "got": {"stop_fills": len(actual_fills) - 1, "base": int(sum(m.balances(direct)[0, 1][:3]))},
        "exp": {"stop_fills": 0, "base": 3},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[2]) for r in actual_fills),
        "branch_evidence": {"guard": "below_stop_limit_85"},
    })
