"""AG588. minute protection gap competition."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports

from tests.q12116.test_minute_protection_gap_competition import case
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_request

SEED = 20261588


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
            "round": "AG588",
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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize("depth", [6, 12])
def test_ag588_h1a_partial_profit_gap_competition(
    request, feedback, path: str, clip: int, depth: int
):
    req = cor12_request()
    mkt = case(path, clip, 92, depth)
    out = endpoint().simulate(financial_request=req, market_inputs=mkt, strategy=TimedActor(), feedback_policy=feedback)
    stop = min(6, depth)
    second = min(4 - clip, max(0, depth - stop))
    exp_fills = [[95, 10, int(C3)], [106, -clip, int(C3)], [91, -stop, int(C4)]]
    if second:
        exp_fills.append([92, -second, int(C4)])
    actual_fills = [[int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])] for r in fills(out)]
    exp_cash = 20000 - sum(p * n for p, n, _ in exp_fills)
    exp_base = 10 - clip - stop - second
    got = {
        "fills": actual_fills,
        "cash": int(sum(balances(out)[0, 0][:3])),
        "base": int(balances(out)[0, 1][1]),
        "nav": int(out.nav),
    }
    exp = {"fills": exp_fills, "cash": exp_cash, "base": exp_base, "nav": exp_cash + 100 * exp_base}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    seq = [(r["order_id"], r["report_kind"]) for r in reports(out) if r["economic_at"] == C4]
    assert seq == [(102, 1), (102, 3), (101, 7), (103, 1)] + ([(103, 3)] if second else [])
    prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=(C3 if depth == 6 else C4) + 19) as stream:
        stream.drain(TimedActor())
        ckpt = stream.checkpoint(caller_schema=CALLER, caller_state=b"gap")
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, _ = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=ckpt.fingerprint, caller_schema=CALLER)
    with cold:
        cold.append(END, expected_generation=0)
        cold.drain(TimedActor())
        assert facts(cold.result(finalize=True)) == facts(out)
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": str(feedback), "path": path, "clip": clip, "depth": depth},
        "clock": {"c3": int(C3), "c4": int(C4)},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("clip", [1, 3])
def test_ag588_h1b_excess_depth_invariance(request, path: str, clip: int):
    req = cor12_request()
    m12, m15 = case(path, clip, 92, 12), case(path, clip, 92, 15)
    assert m12.execution_minutes.rows[1].to_dict()["payload"]["volume"] != m15.execution_minutes.rows[1].to_dict()["payload"]["volume"]
    o12 = endpoint().simulate(financial_request=req, market_inputs=m12, strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0])
    o15 = endpoint().simulate(financial_request=req, market_inputs=m15, strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0])
    g12 = {"fills": [[int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in fills(o12)], "nav": int(o12.nav)}
    g15 = {"fills": [[int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in fills(o15)], "nav": int(o15.nav)}
    assert _first_diff(g12, g15) is None
    mut = deepcopy(g12)
    mut["nav"] += 1
    assert _first_diff(mut, g15) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"path": path, "clip": clip},
        "clock": {"depths": [12, 15]},
        "got": g12,
        "exp": g15,
        "fills": g12["fills"],
        "raw_row_count": len(g12["fills"]),
        "raw_total_lots": sum(abs(r[1]) for r in g12["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag588_h2_regression_high90_no_stop(request, path: str):
    out = endpoint().simulate(financial_request=cor12_request(), market_inputs=case(path, 3, 90, 6), strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0])
    actual_fills = [[int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in fills(out)]
    assert actual_fills == [[95, 10], [106, -3]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"path": path},
        "clock": {"regression": "high90_no_stop"},
        "got": {"fills": actual_fills},
        "exp": {"fills": [[95, 10], [106, -3]]},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("clip", [1, 4])
def test_ag588_h3_high91_no_second_rebound(request, clip: int):
    out = endpoint().simulate(financial_request=cor12_request(), market_inputs=case("OHLC", clip, 91, 6), strategy=TimedActor(), feedback_policy=FEEDBACK_POLICIES[0])
    actual_fills = [[int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"])] for r in fills(out)]
    exp_n = 3
    assert len(actual_fills) == exp_n
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"clip": clip},
        "clock": {"guard": "high91_no_rebound"},
        "got": {"fill_count": len(actual_fills)},
        "exp": {"fill_count": exp_n},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[1]) for r in actual_fills),
        "branch_evidence": {"guard": "no_second_rebound"},
    })
