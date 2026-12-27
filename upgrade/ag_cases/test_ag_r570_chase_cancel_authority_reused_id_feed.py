"""AG570. chase cancel authority reused id feed."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports, run
from tests.q12116.test_algorithm_feedback_budget import replay

from tests.q12116.test_chase_cancel_authority import check_ledger, race, schedule

SEED = 20261570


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
            "round": "AG570",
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


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("at", [8, 9, 12, 14])
def test_ag570_h1a_competing_cancel_single_release(
    request, s: int, mode: str, at: int
):
    release, winner = schedule(at, None)
    raw = race(s, at, ack=None, qty=2, mode=mode, arrivals=(release - 1, release, release + 1))
    (out,) = list(replay(raw, release))[:1]
    check_ledger(out, s, 2, release, 21)
    history = reports(out)
    cancels = [
        [int(r["command_id"]), int(r["revision_id"]), int(r["available_at"]), int(r["terminal_unfilled_count"])]
        for r in history if r["report_kind"] == 7
    ]
    got = {"cancels": cancels, "nav": int(out.nav)}
    # nav0 = 504 + 5*100 = 1004; fill 1 @ (100-s) gains +1 vs mark 100; 3 fills pay 1 fee each -> 1004 + 1 - 3 = 1002.
    exp = {"cancels": [[winner, 3, release, 3]], "nav": 1004 + 1 - 3}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in history if r["fill_delta_lots"]]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"s": s, "mode": mode, "at": at},
        "clock": {"release": release, "winner": winner},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"single_release": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("locus", ["native", "client"])
def test_ag570_h1b_feedback_delay_economic_invariance(request, s: int, locus: str):
    def build(feed: int):
        raw = race(s, 10, ack=None, qty=2, feed=feed)
        b = raw.order_bundle
        alg = b.algorithm_bundle
        spec = replace(alg.tasks[0], locus=locus)
        return replace(raw, order_bundle=replace(b, algorithm_bundle=replace(alg, tasks=(spec,))))

    r0, r3 = build(0), build(3)
    assert r0.order_bundle.profile.feedback_latency_ns != r3.order_bundle.profile.feedback_latency_ns
    o0 = run(r0)
    o3 = run(r3)
    g0 = {"nav": int(o0.nav)}
    g3 = {"nav": int(o3.nav)}
    assert _first_diff(g0, g3) is None
    mut = deepcopy(g0)
    mut["nav"] += 1
    assert _first_diff(mut, g3) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"s": s, "locus": locus},
        "clock": {"feed": [0, 3]},
        "got": g0,
        "exp": g3,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("s", [1, -1])
def test_ag570_h2_regression_unbound_cancel_reused_id(request, s: int):
    release = 12
    raw = race(s, 1, delay=3, mode="incremental", arrivals=(release - 1, release + 1, release + 2))
    b = raw.order_bundle
    alg = b.algorithm_bundle
    raw = replace(raw, order_bundle=replace(b, algorithm_bundle=replace(alg, tasks=(replace(alg.tasks[0], locus="native"),))))
    out = run(raw)
    check_ledger(out, s, 2, release, 21)
    (rej,) = [r for r in reports(out) if r["command_id"] == 30]
    assert rej["reason"] == "UNKNOWN_ORDER"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"s": s},
        "clock": {"regression": "unbound_cancel_UNKNOWN_ORDER"},
        "got": {"reason": rej["reason"]},
        "exp": {"reason": "UNKNOWN_ORDER"},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("owner", [1000, 1002])
def test_ag570_h3_algorithm_command_range_guard(request, owner: int):
    with pytest.raises(ValueError, match="overlaps algorithm command range") as exc:
        run(race(1, 11, owner=owner))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"owner": owner},
        "clock": {"guard": "algorithm_command_range"},
        "got": {"error": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": True},
    })
