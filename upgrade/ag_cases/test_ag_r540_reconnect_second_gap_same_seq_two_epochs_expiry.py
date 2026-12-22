"""AG540. Reject a stale epoch while keeping the fresh levels after two disconnects."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import (
    AlgorithmBbo,
    balances,
    reference,
    request as algorithm,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    request as depth_request,
    run,
)

from tests.q12116.test_algorithm_depth_age import references
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_reconnect_receipt_depth import Watch, buy, recovery
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261540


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
        rows_out = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows_out.append({
            "round": "AG540",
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
        wpath.write_text(json.dumps(rows_out, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


class _MultiLevelWatch:
    def __init__(self):
        self.levels: dict[int, list[list]] = {}

    def on_order_event(self, context):
        o = context.observations
        rows = []
        for k, v, ok in zip(
            o.known_liquidity_keys.reshape(-1, 3),
            o.known_liquidity_values.reshape(-1, 3),
            o.known_liquidity_valid,
            strict=True,
        ):
            if int(k[0]) == 0:
                rows.append([int(k[1]), int(k[2]), int(v[0]), int(v[1]), int(v[2]), bool(ok)])
        rows.sort(key=lambda r: (r[0], r[1], r[2]))
        self.levels[int(context.received_at)] = rows


def _second_gap_events(
    *,
    late_avail: int = 6,
    late_recv: int = 9,
    future_ask: int | None = None,
):
    if late_avail <= 7:
        events = (
            book_event(1, 1, epoch=1, levels=((-1, 102, 3),)),
            book_event(2, 2, kind="gap", previous=1, epoch=1, received=2),
            book_event(3, 3, kind="snapshot", previous=None, epoch=2, reset=True, levels=((-1, 101, 3),), received=3),
            book_event(4, 5, kind="gap", previous=3, epoch=2, received=5),
            replace(
                book_event(5, late_avail, kind="absolute", previous=4, epoch=2, received=late_recv, levels=((-1, 105, 5),)),
                sequence=10,
            ),
            replace(
                book_event(6, 7, kind="snapshot", previous=None, epoch=3, reset=True, received=7, levels=((-1, 100, 4),)),
                sequence=9,
            ),
            replace(
                book_event(7, 8, kind="absolute", previous=9, epoch=3, received=8, levels=((-1, 99, 2),)),
                sequence=10,
            ),
        )
    else:
        events = (
            book_event(1, 1, epoch=1, levels=((-1, 102, 3),)),
            book_event(2, 2, kind="gap", previous=1, epoch=1, received=2),
            book_event(3, 3, kind="snapshot", previous=None, epoch=2, reset=True, levels=((-1, 101, 3),), received=3),
            book_event(4, 5, kind="gap", previous=3, epoch=2, received=5),
            replace(
                book_event(5, 7, kind="snapshot", previous=None, epoch=3, reset=True, received=7, levels=((-1, 100, 4),)),
                sequence=9,
            ),
            replace(
                book_event(6, 8, kind="absolute", previous=9, epoch=3, received=8, levels=((-1, 99, 2),)),
                sequence=10,
            ),
            replace(
                book_event(7, late_avail, kind="absolute", previous=4, epoch=2, received=late_recv, levels=((-1, 105, 5),)),
                sequence=10,
            ),
        )
    if future_ask is not None:
        events = (
            *events,
            replace(
                book_event(8, 15, kind="snapshot", previous=None, epoch=4, reset=True, received=15, levels=((-1, future_ask, 2),)),
                sequence=1,
            ),
        )
    return events


def _algo_req(events, *, age: int, submit_at: int = 10):
    spec = task(
        AlgorithmBbo(reference=reference(maximum_age_ns=age, resolve="refresh")),
        locus="client",
        starts_at=2,
        submit_at=submit_at,
        deadline_at=17,
        place=template(side=1, demand_count=1),
    )
    return charged(algorithm(spec, books=events, base=1, feedback_latency=2), 1)


@pytest.mark.parametrize("late_recv", [8, 9, 10])
@pytest.mark.parametrize("age", [1, 2])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_ag540_h1a_second_gap_same_seq_two_epochs_expiry(
    request, late_recv: int, age: int, cut: int
):
    events = _second_gap_events(late_avail=6, late_recv=late_recv)
    raw = _algo_req(events, age=age)
    out = replay(raw, cut)
    watch = _MultiLevelWatch()
    run(depth_request(events, [], decisions=(4, 6, 10)), watch)

    # At t=10, epoch-3 seq=10 has best ask (99, 2, known_at=8) alongside preserved snapshot (100, 4, known_at=7).
    # age=2 -> fresh (fills 1 @ 99, fee=1, cash=19900, base=2, nav=20100); age=1 -> stale (0 fills, cash=20000, base=1, nav=20100).
    fresh = age >= 2
    lv4 = watch.levels[4]
    lv6 = watch.levels[6]
    lv10 = watch.levels[10]
    got = {
        "valid_at_4": bool(lv4 and all(r[5] for r in lv4)),
        "valid_at_6": bool(lv6 and any(r[5] for r in lv6)),
        "valid_at_10": bool(lv10 and all(r[5] for r in lv10)),
        "levels_at_10": lv10,
        "ref_count": len(references(out)),
        "fill_count": len(fills(out)),
        "fill_px": int(fills(out)[0][1]) if fills(out) else 0,
        "cash": int(balances(out)[0, 0][0]),
        "base_lots": int(balances(out)[0, 1][0]),
        "nav": int(out.nav),
    }
    exp = {
        "valid_at_4": True,
        "valid_at_6": False,
        "valid_at_10": True,
        "levels_at_10": [
            [3, 10, 99, 2, 8, True],
            [3, 10, 100, 4, 7, True],
        ],
        "ref_count": 1 if fresh else 0,
        "fill_count": 1 if fresh else 0,
        "fill_px": 99 if fresh else 0,
        "cash": (20000 - 99 - 1) if fresh else 20000,
        "base_lots": 2 if fresh else 1,
        "nav": 20100,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["levels_at_10"][0][2] += 1
    assert _first_diff(mut, exp) == "root.levels_at_10[0][2]"

    fills_list = [{"order_id": int(o), "px": int(p), "lots": int(l)} for o, p, l in fills(out)]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"late_recv": late_recv, "age": age, "cut": cut, "variant": "late_pre_reset"},
        "clock": {"gap1": 2, "reset1": 3, "gap2": 5, "late_ep2_avail": 6, "late_ep2_recv": late_recv, "ep3_reset": 7, "ep3_seq10": 8, "submit": 10},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": fills_list,
        "exits": [],
        "raw_row_count": len(fills_list),
        "raw_total_lots": sum(r["lots"] for r in fills_list),
        "branch_evidence": {"fresh": fresh, "mut_check": "root.levels_at_10[0][2]"},
    })


@pytest.mark.parametrize("cut", [5, 9])
def test_ag540_h1a_regression_after_reset_invalidates_book(request, cut: int):
    # epoch=2 seq=10 with available_at=9 > reset_avail=7 is a source regression -> invalid!
    events = _second_gap_events(late_avail=9, late_recv=9)
    raw = _algo_req(events, age=5)
    out = replay(raw, cut)
    watch = Watch()
    run(depth_request(events, [], decisions=(8, 10)), watch)
    got = {
        "valid_at_8": bool(watch.snapshots[8][0][-1]),
        "valid_at_10": bool(watch.snapshots[10][0][-1]),
        "fill_count": len(fills(out)),
        "nav": int(out.nav),
    }
    exp = {
        "valid_at_8": True,
        "valid_at_10": False,
        "fill_count": 0,
        "nav": 20100,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"cut": cut, "variant": "regression_after_reset"},
        "clock": {"ep3_reset": 7, "ep2_reg_avail": 9, "submit": 10},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression_after_reset": True},
    })


@pytest.mark.parametrize("age", [1, 2])
@pytest.mark.parametrize("late_recv", [8, 10])
def test_ag540_h1b_future_epoch4_divergence_invariance(request, age: int, late_recv: int):
    e_base = _second_gap_events(late_recv=late_recv, future_ask=95)
    e_mut = _second_gap_events(late_recv=late_recv, future_ask=105)
    assert e_base[-1].levels != e_mut[-1].levels

    r_base = replay(_algo_req(e_base, age=age), 7)
    r_mut = replay(_algo_req(e_mut, age=age), 7)
    got_base = {"fills": [list(x) for x in fills(r_base)], "nav": int(r_base.nav)}
    got_mut = {"fills": [list(x) for x in fills(r_mut)], "nav": int(r_mut.nav)}
    assert _first_diff(got_base, got_mut) is None
    mut = deepcopy(got_base)
    mut["nav"] += 1
    assert _first_diff(mut, got_mut) == "root.nav"

    fills_list = [{"order_id": int(o), "px": int(p), "lots": int(l)} for o, p, l in fills(r_base)]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"age": age, "late_recv": late_recv},
        "clock": {"future_ep4_at": 15, "submit": 10},
        "currency_unit": "native_ticks",
        "got": got_base,
        "exp": got_mut,
        "fills": fills_list,
        "exits": [],
        "raw_row_count": len(fills_list),
        "raw_total_lots": sum(r["lots"] for r in fills_list),
        "branch_evidence": {"future_ask_base": 95, "future_ask_mut": 105, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("kind", ["gap", "trade"])
def test_ag540_h2_regression_new_gap_invalid_until_reset(request, kind: str):
    events = (
        *recovery(kind),
        book_event(4, 7, kind="gap", previous=3, epoch=3),
        book_event(5, 8, previous=4, epoch=3, levels=((-1, 100, 7),)),
        book_event(6, 11, reset=True, epoch=4, levels=((-1, 99, 1),)),
    )
    watch = Watch()
    run(depth_request(events, [], decisions=(6, 8, 9, 10, 12)), watch)
    valid = [bool(watch.snapshots[at][0][-1]) for at in (6, 8, 9, 10, 12)]
    assert valid == [True, False, False, False, True]
    out = run(depth_request(events, [buy(10, 10, 0), buy(11, 12, 0)]))
    assert fills(out) == [(11, 99, 1)]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"kind": kind},
        "clock": {"gap": 7, "reset": 11},
        "currency_unit": "native_ticks",
        "got": {"valid": valid, "fill_px": 99},
        "exp": {"valid": [True, False, False, False, True], "fill_px": 99},
        "fills": [{"order_id": 11, "px": 99, "lots": 1}],
        "exits": [],
        "raw_row_count": 1,
        "raw_total_lots": 1,
        "branch_evidence": {"regression": "test_new_gap_stays_invalid_until_next_explicit_reset"},
    })


@pytest.mark.parametrize("bad", ["predecessor", "same_epoch"])
def test_ag540_h3_failed_reset_after_second_gap_guard(request, bad: str):
    events = [
        book_event(1, 1, epoch=1, levels=((-1, 102, 3),)),
        book_event(2, 2, kind="gap", previous=1, epoch=1, received=2),
        book_event(3, 4, kind="snapshot", previous=None, epoch=2, reset=True, levels=((-1, 101, 3),), received=4),
        book_event(4, 5, kind="gap", previous=3, epoch=2, received=5),
    ]
    if bad == "predecessor":
        events.append(book_event(5, 7, reset=True, previous=3, epoch=3, levels=((-1, 100, 2),)))
    else:
        events.append(book_event(5, 7, reset=True, previous=None, epoch=2, levels=((-1, 100, 2),)))
    events.append(book_event(6, 11, reset=True, epoch=4, levels=((-1, 98, 2),)))
    out = replay(depth_request(tuple(events), [buy(10, 10, 0), buy(11, 12, 0)]), 8)
    assert fills(out) == [(11, 98, 1)]
    watch = Watch()
    run(depth_request(tuple(events), [], decisions=(10, 12)), watch)
    assert not watch.snapshots[10][0][-1]
    assert watch.snapshots[12][0][-1]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"bad": bad},
        "clock": {"bad_reset": 7, "valid_reset": 11},
        "currency_unit": "native_ticks",
        "got": {"valid_at_10": False, "valid_at_12": True, "fill_px": 98},
        "exp": {"valid_at_10": False, "valid_at_12": True, "fill_px": 98},
        "fills": [{"order_id": 11, "px": 98, "lots": 1}],
        "exits": [],
        "raw_row_count": 1,
        "raw_total_lots": 1,
        "branch_evidence": {"guard": bad},
    })
