"""AG534. Test late and current prints at the same price across cancellation and reserve release."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_inventory_rights import trade
from tests.q12116.test_late_print_reserve_frontier import check, frontier
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_same_tick_reserve_competition import replay


def _first_diff(a, b, path_s: str = "root"):
    if type(a) is not type(b):
        return f"{path_s}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path_s}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path_s}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path_s}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path_s}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path_s
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path_p = Path(p)
        path_p.parent.mkdir(parents=True, exist_ok=True)
        with path_p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG534",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _build(style: str, print_clock: str, cancel_mode: str, cleanup_lots: int = 15, extra_cmd=None):
    edit = "cancel" if cancel_mode == "canceled_at_10" else None
    raw = frontier(style, 7, edit=edit, fee=1)
    b = raw.order_bundle
    ev = list(b.liquidity_bundle.events)
    # ev[-2] is trade(3, 12, 1, 1); replace with same price=101, lots=2 at economic_at in (9, 12), avail=12!
    # ev[-1] is trade(4, 13, 1, 15)
    econ = 9 if print_clock == "late_pre_cancel_e9" else 12
    ev[-2] = replace(trade(3, 12, 1, 2), economic_at=econ)
    ev[-1] = trade(4, 13, 1, cleanup_lots)
    cmds = list(b.scheduled_commands)
    if extra_cmd is not None:
        cmds.append(extra_cmd)
    return replace(
        raw,
        order_bundle=replace(
            b,
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(ev)),
        ),
    )


def _measure_fills(out):
    rep = reports(out)
    fill_rows_raw = [
        {
            "order_id": int(r["order_id"]),
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "lots": int(r["fill_delta_lots"]),
            "price_ticks": int(r["fill_price_ticks"]),
        }
        for r in rep
        if r["report_kind"] == 3 and r["fill_delta_lots"]
    ]
    o12 = next(r for r in orders(out) if r["order_id"] == 12)
    return {
        "raw_fill_count": int(len(fill_rows_raw)),
        "raw_total_lots": int(sum(r["lots"] for r in fill_rows_raw)),
        "fills": fill_rows_raw,
        "order12_filled": int(o12["filled"]),
        "order12_working": int(o12["working"]),
    }


@pytest.mark.parametrize("style", ["miss", "fok", "ioc"])
@pytest.mark.parametrize("print_clock", ["late_pre_cancel_e9", "fresh_post_cancel_e12"])
@pytest.mark.parametrize("cancel_mode", ["canceled_at_10", "uncanceled_control"])
@pytest.mark.parametrize("cut", [9, 12])
def test_ag534_h1a_same_px_lot_late_vs_fresh_print_no_resurrect(
    request, style: str, print_clock: str, cancel_mode: str, cut: int
):
    raw = _build(style, print_clock, cancel_mode)
    out = replay(raw, cut)
    got = _measure_fills(out)
    econ = 9 if print_clock == "late_pre_cancel_e9" else 12
    # Fill reports are stamped at matching availability clock (`available_at=12`),
    # NOT the trade's earlier source `economic_at=9` (same contract as source fixture line 65/87).
    match_at = 12

    if cancel_mode == "canceled_at_10":
        # #12 filled 6 at t=8 and canceled at t=10 -> must NOT resurrect even for late print econ=9!
        expected_pairs = [(8, 12, 6)]
        if style == "ioc":
            expected_pairs.append((8, 15, 1))
        expected_pairs.append((match_at, 14, 2))
        c10 = [r for r in reports(out) if r["order_id"] == 12 and r["economic_at"] == 10]
        assert [r["report_kind"] for r in c10] == [7]
        exp_o12_filled = 6
    else:
        expected_pairs = [(8, 12, 6)]
        if style == "ioc":
            expected_pairs.append((8, 15, 1))
            expected_pairs.extend([(match_at, 12, 1), (match_at, 14, 1), (13, 14, 1)])
            exp_o12_filled = 7
        else:
            expected_pairs.extend([(match_at, 12, 2), (13, 14, 2)])
            exp_o12_filled = 8

    check(out, expected_pairs, 1)
    exp_fills = [
        {
            "order_id": int(oid),
            "economic_at": int(t),
            "received_at": int(t + 4),
            "lots": int(n),
            "price_ticks": 99 if oid == 15 else 101,
        }
        for t, oid, n in expected_pairs
    ]
    exp = {
        "raw_fill_count": len(exp_fills),
        "raw_total_lots": sum(r["lots"] for r in exp_fills),
        "fills": exp_fills,
        "order12_filled": exp_o12_filled,
        "order12_working": 0,
    }
    diff = _first_diff(got, exp)
    assert diff is None, f"mismatch {diff}\ngot={got}\nexp={exp}"

    mut1 = deepcopy(got)
    mut1["fills"][-1]["lots"] += 1
    assert _first_diff(mut1, exp) == f"root.fills[{len(got['fills']) - 1}].lots"
    mut2 = deepcopy(got)
    mut2["order12_working"] += 1
    assert _first_diff(mut2, exp) == "root.order12_working"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"style": style, "print_clock": print_clock, "cancel_mode": cancel_mode, "cut": cut},
        "got": got,
        "exp": exp,
        "clock": {"cancel_at": 10 if cancel_mode == "canceled_at_10" else None, "print_econ": econ, "print_avail": 12},
        "currency_unit": "native_int_counts",
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": got["raw_fill_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {
            "zero_resurrection_after_cancel": cancel_mode == "canceled_at_10" and got["order12_filled"] == 6,
            "cold_restore_cut": cut,
        },
    })


@pytest.mark.parametrize("style", ["miss", "ioc"])
@pytest.mark.parametrize("cancel_mode", ["canceled_at_10", "uncanceled_control"])
def test_ag534_h1b_future_cleanup_print_invariance(request, style: str, cancel_mode: str):
    req_b = _build(style, "fresh_post_cancel_e12", cancel_mode, cleanup_lots=15)
    req_m = _build(style, "fresh_post_cancel_e12", cancel_mode, cleanup_lots=20)
    assert req_b.order_bundle.liquidity_bundle.events[-1].lots == 15
    assert req_m.order_bundle.liquidity_bundle.events[-1].lots == 20

    out_b = _simulate(_audited(req_b, 12))
    out_m = _simulate(_audited(req_m, 12))
    got_b = _measure_fills(out_b)
    got_m = _measure_fills(out_m)

    exp_pairs = [(8, 12, 6)]
    if style == "ioc":
        exp_pairs.append((8, 15, 1))
    if cancel_mode == "canceled_at_10":
        exp_pairs.append((12, 14, 2))
        exp_o12_filled = 6
        exp_o12_working = 0
    else:
        if style == "ioc":
            exp_pairs.extend([(12, 12, 1), (12, 14, 1)])
            exp_o12_filled = 7
            exp_o12_working = 0
        else:
            exp_pairs.append((12, 12, 2))
            exp_o12_filled = 8
            exp_o12_working = 0
    exp_fills = [
        {"order_id": int(oid), "economic_at": int(t), "received_at": int(t + 4), "lots": int(n), "price_ticks": 99 if oid == 15 else 101}
        for t, oid, n in exp_pairs
    ]
    exp_h12 = {
        "raw_fill_count": len(exp_fills),
        "raw_total_lots": sum(r["lots"] for r in exp_fills),
        "fills": exp_fills,
        "order12_filled": exp_o12_filled,
        "order12_working": exp_o12_working,
    }
    assert _first_diff(got_b, exp_h12) is None
    assert _first_diff(got_b, got_m) is None
    mut = deepcopy(got_b)
    mut["order12_filled"] += 1
    assert _first_diff(mut, exp_h12) == "root.order12_filled"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"style": style, "cancel_mode": cancel_mode, "cleanup_mut": 20},
        "got": got_b,
        "exp": exp_h12,
        "clock": {"cutoff": 12, "future_print_at": 13},
        "currency_unit": "native_int_counts",
        "fills": got_b["fills"],
        "exits": [],
        "raw_row_count": got_b["raw_fill_count"],
        "raw_total_lots": got_b["raw_total_lots"],
        "branch_evidence": {"future_inputs_differ": True, "horizon12_identical": True},
    })


@pytest.mark.parametrize("style", ["miss", "ioc"])
def test_ag534_h2_regression_cancel_before_client_fill(request, style: str):
    out = replay(frontier(style, 7, edit="cancel", fee=1), 10)
    expected = [(8, 12, 6)]
    if style == "ioc":
        expected.append((8, 15, 1))
    expected.extend([(12, 14, 1), (13, 14, 1)])
    check(out, expected, 1)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"style": style, "edit": "cancel", "cut": 10},
        "got": {"fills": fills(out)},
        "exp": {"fills": [(oid, 99 if oid == 15 else 101, n) for _, oid, n in expected]},
        "clock": {"mode": "regression"},
        "currency_unit": "native_int_counts",
        "fills": fills(out),
        "exits": [],
        "raw_row_count": len(expected),
        "raw_total_lots": sum(n for _, _, n in expected),
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("guard_kind", ["retrograde_trade", "post_cancel_amend_no_resurrect"])
def test_ag534_h3_guards(request, guard_kind: str):
    if guard_kind == "retrograde_trade":
        with pytest.raises(ValueError, match="economic_at <= available_at <= received_at") as exc:
            raw = frontier("miss", 7, at=8, clock=9)
            _simulate(_audited(raw, 20))
        info = {"error_class": type(exc.value).__name__, "error_msg": str(exc.value)}
    else:
        amend_cmd = place(22, 11, action="amend", order_id=12, revision_id=2, demand_count=8, demand_unit="lots", price_ticks=101)
        raw = _build("miss", "fresh_post_cancel_e12", "canceled_at_10", extra_cmd=amend_cmd)
        out = _simulate(_audited(raw, 20))
        o12 = next(r for r in orders(out) if r["order_id"] == 12)
        assert int(o12["filled"]) == 6 and int(o12["working"]) == 0
        info = {"order12_filled": int(o12["filled"]), "order12_working": int(o12["working"])}
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "got": info,
        "exp": {"guard_passed": True},
        "clock": {"guard": guard_kind},
        "currency_unit": "n/a",
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard_kind": guard_kind},
    })
