"""AG574b. late print receipt inversion and profile guard."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.liquidity_execution import LiquidityExecutionEvent
from quantbt.core.order_execution import OrderExecutionProfile
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills

from tests.q12116.test_late_print_reserve_frontier import check, frontier
from tests.q12116.test_same_tick_reserve_competition import replay

SEED = 2026157402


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
            "round": "AG574-B",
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


def _expected_edit(style: str, edit: str) -> list[tuple[int, int, int]]:
    expected = [(8, 12, 6)]
    if style == "ioc":
        expected.append((8, 15, 1))
    if edit == "amend":
        expected.extend([(12, 12, 1), (13, 14, 2)])
    else:
        expected.extend([(12, 14, 1), (13, 14, 1)])
    return expected


def _shift_print1_recv(raw, recv1: int):
    b = raw.order_bundle
    evs = list(b.liquidity_bundle.events)
    assert evs[2].event_id == 2 and evs[2].available_at == 8
    evs[2] = replace(evs[2], received_at=recv1)
    return replace(
        raw,
        order_bundle=replace(
            b,
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(evs)),
        ),
    )


def _with_feedback_latency(raw, lat: int):
    b = raw.order_bundle
    return replace(
        raw,
        order_bundle=replace(
            b,
            profile=replace(b.profile, feedback_latency_ns=lat),
        ),
    )


def _check_with_latency(out, expected: list[tuple[int, int, int]], fee: int, lat: int) -> None:
    cash = [20000, 0]
    stock = [8, 2]
    assert fills(out) == [(oid, 99 if oid == 15 else 101, n) for _, oid, n in expected]
    fill_reports = [r for r in reports(out) if r["report_kind"] == 3]
    assert [r["economic_at"] for r in fill_reports] == [t for t, _, _ in expected]
    assert all(r["received_at"] == r["economic_at"] + lat for r in reports(out))
    assert out.native.order_execution.report_fee_counts.tolist() == [fee] * len(expected)
    for _, oid, n in expected:
        owner = int(oid == 14)
        stock[owner] -= n
        cash[owner] += n * (99 if oid == 15 else 101) - fee
    assert out.nav == sum(cash) + 100 * sum(stock)


def _check_inverted(out, expected: list[tuple[int, int, int]], fee: int, recv1: int) -> list[int]:
    cash = [20000, 0]
    stock = [8, 2]
    assert fills(out) == [(oid, 99 if oid == 15 else 101, n) for _, oid, n in expected]
    fill_reports = [r for r in reports(out) if r["report_kind"] == 3]
    assert [r["economic_at"] for r in fill_reports] == [t for t, _, _ in expected]
    assert out.native.order_execution.report_fee_counts.tolist() == [fee] * len(expected)
    exp_recvs = [
        max(t + 4, recv1) if (t == 8 and oid == 12) else (t + 4)
        for t, oid, _ in expected
    ]
    got_recvs = [int(r["received_at"]) for r in fill_reports]
    assert got_recvs == exp_recvs, f"got_recvs={got_recvs} exp_recvs={exp_recvs}"
    for _, oid, n in expected:
        owner = int(oid == 14)
        stock[owner] -= n
        cash[owner] += n * (99 if oid == 15 else 101) - fee
    assert balances(out).get((0, 1), (0, 0))[1] == 0
    assert out.nav == sum(cash) + 100 * sum(stock)
    if recv1 == 17:
        assert got_recvs[0] == 17 and any(r < 17 for r in got_recvs[1:]), got_recvs
    return got_recvs


@pytest.mark.parametrize("style", ["fok", "ioc"])
@pytest.mark.parametrize("edit", ["amend", "cancel"])
@pytest.mark.parametrize("recv1", [8, 11, 15, 17])
def test_ag574b_h1a_print1_received_at_inversion_around_edit(
    request, style: str, edit: str, recv1: int
):
    raw = _shift_print1_recv(frontier(style, 7, edit=edit, fee=1), recv1)
    assert raw.order_bundle.liquidity_bundle.events[2].received_at == recv1
    out = replay(raw, 10)
    expected = _expected_edit(style, edit)
    fill_recvs = _check_inverted(out, expected, 1, recv1)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    exp_recvs = [
        max(t + 4, recv1) if (t == 8 and oid == 12) else (t + 4)
        for t, oid, _ in expected
    ]
    got = {
        "fills": actual_fills,
        "fill_recvs": fill_recvs,
        "nav": int(out.nav),
        "held0": int(balances(out).get((0, 1), (0, 0))[1]),
    }
    exp = {
        "fills": [[int(o), 99 if o == 15 else 101, int(n)] for _, o, n in expected],
        "fill_recvs": exp_recvs,
        "nav": 20000 + sum(n * (99 if o == 15 else 101) - 1 for _, o, n in expected) + 100 * (10 - sum(n for _, _, n in expected)),
        "held0": 0,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["fill_recvs"][0] += 1
    assert _first_diff(mut, exp) == "root.fill_recvs[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"style": style, "edit": edit, "recv1": recv1},
        "clock": {"print1_econ": 7, "print1_avail": 8, "print1_recv": recv1, "edit_at": 10, "print2_at": 12, "cut": 10},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"recv1_after_print2": recv1 > 12, "mut_check": "root.fill_recvs[0]"},
    })


@pytest.mark.parametrize("style", ["fok", "ioc"])
@pytest.mark.parametrize("lat", [0, 2, 4, 8])
def test_ag574b_h1b_feedback_latency_shifts_fill1_receipt_across_amend(
    request, style: str, lat: int
):
    raw = _with_feedback_latency(frontier(style, 7, edit="amend", fee=1), lat)
    out = replay(raw, 10)
    expected = _expected_edit(style, "amend")
    _check_with_latency(out, expected, 1, lat)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    fill_recvs = [int(r["received_at"]) for r in reports(out) if r["report_kind"] == 3]
    got = {"fills": actual_fills, "fill_recvs": fill_recvs, "nav": int(out.nav)}
    exp = {
        "fills": [[int(o), 99 if o == 15 else 101, int(n)] for _, o, n in expected],
        "fill_recvs": [t + lat for t, _, _ in expected],
        "nav": 20000 + sum(n * (99 if o == 15 else 101) - 1 for _, o, n in expected) + 100 * (10 - sum(n for _, _, n in expected)),
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"style": style, "feedback_latency_ns": lat},
        "clock": {"fill1_recv": 8 + lat, "amend_at": 10},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"fill1_after_amend": (8 + lat) > 10, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("edit", ["amend", "cancel"])
def test_ag574b_h2_regression_baseline_lat4(request, edit: str):
    out = replay(frontier("fok", 7, edit=edit, fee=1), 10)
    expected = _expected_edit("fok", edit)
    check(out, expected, 1)
    actual_fills = [[int(o), int(px), int(n)] for o, px, n in fills(out)]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"edit": edit, "feedback_latency_ns": 4},
        "clock": {"regression": edit},
        "got": {"fills": actual_fills, "nav": int(out.nav)},
        "exp": {
            "fills": [[int(o), 99 if o == 15 else 101, int(n)] for _, o, n in expected],
            "nav": 20000 + sum(n * (99 if o == 15 else 101) - 1 for _, o, n in expected) + 100 * (10 - sum(n for _, _, n in expected)),
        },
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize(
    "case,bad_val,exc_type",
    [
        ("neg_lat", -1, ValueError),
        ("bool_lat", True, TypeError),
        ("float_lat", 1.5, TypeError),
        ("dict_lat", {1: 4}, TypeError),
        ("recv_lt_avail", 7, ValueError),
    ],
)
def test_ag574b_h3_fixed_scalar_profile_and_clock_guard(request, case: str, bad_val, exc_type):
    if case == "recv_lt_avail":
        ev = frontier("fok", 7, edit="amend", fee=1).order_bundle.liquidity_bundle.events[2]
        with pytest.raises(exc_type, match="economic_at <= available_at <= received_at") as ei:
            replace(ev, received_at=bad_val)
    else:
        prof = frontier("fok", 7, edit="amend", fee=1).order_bundle.profile
        with pytest.raises(exc_type) as ei:
            replace(prof, feedback_latency_ns=bad_val)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"case": case, "bad_val": str(bad_val)},
        "clock": {"guard": "scalar_feedback_latency_route_gap"},
        "got": {"error_type": type(ei.value).__name__},
        "exp": {"error_type": exc_type.__name__},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": case, "error_msg": str(ei.value)},
    })
