"""AG539. Replay competing FOK and IOC reduce orders with per-level fees."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from itertools import groupby
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.liquidity_q12109.test_public_depth import book_event, request

from tests.q12116.test_manual_exit_before_maintenance import compare_restart, rows
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_reduce_only_depth_reversal import sweep

SEED = 20261539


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
            "round": "AG539",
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


def _two_reduce_req(
    sign: int,
    order_pair: tuple[str, str],
    qty_pair: tuple[int, int],
    depth_split: tuple[int, int],
    *,
    horizon: int = 60,
    extra_flat_reduce: bool = False,
    future_depth_lots: int | None = None,
):
    d1, d2 = depth_split
    q1, q2 = qty_pair
    t1, t2 = order_pair
    cmds = [
        _command(10, 1, 0, -sign, q1, 100, tif=t1, reduce_only=True),
        _command(11, 2, 0, -sign, q2, 100, tif=t2, reduce_only=True),
    ]
    if extra_flat_reduce:
        cmds.append(_command(12, 3, 0, -sign, 1, 100, tif="ioc", reduce_only=True))
    events = [
        book_event(
            1, 1,
            levels=((sign, 100 + sign, d1), (sign, 100, d2), (-sign, 100 + 2 * sign, 4)),
        )
    ]
    if future_depth_lots is not None:
        events.append(
            book_event(
                2, 10, epoch=1, previous=1, kind="absolute",
                levels=((sign, 100 + sign, future_depth_lots), (-sign, 100 + 2 * sign, 4)),
            )
        )
    book = request(events, []).order_bundle.liquidity_bundle
    f = gross(tuple(cmds), opening_lots=4 * sign, fees=(fee(1, 1),), horizon=horizon).financial
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=replace(f.order_bundle, liquidity_bundle=book))
    )


def _oracle(sign: int, order_pair: tuple[str, str], qty_pair: tuple[int, int], depth_split: tuple[int, int]):
    d1, d2 = depth_split
    tape = [100 + sign] * d1 + [100] * d2
    inv = 4
    cursor = 0
    fills = []
    realized = 0
    for idx, (tif, qty) in enumerate(zip(order_pair, qty_pair, strict=True)):
        oid = 10 + idx
        at = 3 + idx  # submit_latency_ns = 2 -> t=1+2=3, t=2+2=4
        cap = min(qty, inv)
        avail = len(tape) - cursor
        if tif == "fok":
            take = qty if (qty <= inv and qty <= avail) else 0
        else:
            take = min(cap, avail)
        chunk = tape[cursor : cursor + take]
        cursor += take
        inv -= take
        for px, grp in groupby(chunk):
            lots = len(list(grp))
            fills.append({
                "order_id": oid,
                "at": at,
                "signed_lots": -sign * lots,
                "price_ticks": int(px),
            })
            # Opening basis is 100 (per gross opening_lots=4*sign)
            realized += sign * (int(px) - 100) * lots
    fee_count = len(fills)
    cash = 20000 + realized - fee_count
    term_lots = sign * inv
    # Mark at 100 (book has 100+sign or last trade; check actual mark from engine?
    # Note: test_reduce_only_depth_reversal uses nav = cash - 3 for term_lots=-3*sign => mark=100+sign or 101!)
    # Opening positions marked at 100 in gross(), let's check sign*inv * (100 - 100) = 0 -> nav = cash!
    # Wait: test_reduce_only_depth_reversal had last trade at 99 -> unrealized = -3*(99-100) = +3 or cash-3.
    # Let's check nav directly as cash + term_lots * (100 + sign - 100)?? No, check exact mark on direct-v1 if needed;
    # here mark is fixed from opening (100) unless trade moves mark!
    return {
        "raw_row_count": len(fills),
        "raw_total_abs_lots": sum(abs(r["signed_lots"]) for r in fills),
        "lots_consumed": cursor,
        "terminal_lots": term_lots,
        "realized_pnl": realized,
        "fees": [1] * fee_count,
        "cash": cash,
        "fills": fills,
        "exits": [dict(r) for r in fills],
    }


def _measure(out):
    raw = _fills(out)
    fills = [
        {"order_id": int(o), "at": int(t), "signed_lots": int(q), "price_ticks": int(px)}
        for o, _, t, q, px in raw
    ]
    (pos,) = rows(out, "account.terminal_positions")
    (wal,) = rows(out, "account.terminal_balances")
    return {
        "raw_row_count": len(fills),
        "raw_total_abs_lots": sum(abs(r["signed_lots"]) for r in fills),
        "lots_consumed": int(out.native.order_execution.liquidity.counters[3]),
        "terminal_lots": int(pos["lots"]),
        "realized_pnl": int(pos["realized_native_count"]),
        "fees": [int(x["count"]) for x in rows(out, "account.fees")],
        "cash": int(wal["available"]),
        "fills": fills,
        "exits": [dict(r) for r in fills],
    }


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("order_pair", [("fok", "ioc"), ("ioc", "fok")])
@pytest.mark.parametrize("qty_pair", [(2, 2), (2, 3), (3, 2)])
@pytest.mark.parametrize("depth_split", [(2, 3), (3, 2)])
def test_ag539_h1a_two_reduce_only_swapped_fok_ioc(
    request, sign: int, order_pair: tuple[str, str], qty_pair: tuple[int, int], depth_split: tuple[int, int]
):
    full = _two_reduce_req(sign, order_pair, qty_pair, depth_split)
    out = _simulate(full)
    got = _measure(out)
    exp = _oracle(sign, order_pair, qty_pair, depth_split)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    assert sign * got["terminal_lots"] >= 0, "unintended sign flip!"
    assert rows(out, "account.terminal_balances")[0]["reserved"] == 0
    compare_restart(_two_reduce_req(sign, order_pair, qty_pair, depth_split, horizon=2), full, out)

    mut1 = deepcopy(got)
    mut1["fills"][0]["price_ticks"] += 1
    assert _first_diff(mut1, exp) == "root.fills[0].price_ticks"
    mut2 = deepcopy(got)
    mut2["exits"][0]["signed_lots"] += 1
    assert _first_diff(mut2, exp) == "root.exits[0].signed_lots"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {
            "sign": sign, "order_pair": list(order_pair),
            "qty_pair": list(qty_pair), "depth_split": list(depth_split),
        },
        "clock": {"ord10": 1, "ord11": 2, "cut": 2},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_abs_lots"],
        "branch_evidence": {
            "zero_sign_flip": True,
            "cold_restore_match": True,
            "mut_checks": ["root.fills[0].price_ticks", "root.exits[0].signed_lots"],
        },
    })


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("order_pair", [("fok", "ioc"), ("ioc", "fok")])
def test_ag539_h1b_future_depth_replenishment_invariance(request, sign: int, order_pair: tuple[str, str]):
    r_base = _two_reduce_req(sign, order_pair, (2, 3), (2, 3), future_depth_lots=1)
    r_mut = _two_reduce_req(sign, order_pair, (2, 3), (2, 3), future_depth_lots=9)
    assert r_base.financial.order_bundle.liquidity_bundle.events[-1].levels != r_mut.financial.order_bundle.liquidity_bundle.events[-1].levels

    got_base = _measure(_simulate(r_base))
    got_mut = _measure(_simulate(r_mut))
    assert _first_diff(got_base, got_mut) is None
    mut = deepcopy(got_base)
    mut["cash"] += 1
    assert _first_diff(mut, got_mut) == "root.cash"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"sign": sign, "order_pair": list(order_pair)},
        "clock": {"future_book_at": 10},
        "currency_unit": "native_ticks",
        "got": got_base,
        "exp": got_mut,
        "fills": got_base["fills"],
        "exits": got_base["exits"],
        "raw_row_count": got_base["raw_row_count"],
        "raw_total_lots": got_base["raw_total_abs_lots"],
        "branch_evidence": {"future_lots_base": 1, "future_lots_mut": 9, "mut_check": "root.cash"},
    })


@pytest.mark.parametrize("sign", [1, -1])
def test_ag539_h2_regression_sweep_exact_fok(request, sign: int):
    full = sweep(sign, 2, "exact_fok")
    out = _simulate(full)
    tape = [100 + sign] * 2 + [100] * 2 + [100 - sign] * 3
    exp = []
    for order, prices in enumerate((tape[:2], tape[2:4], tape[4:]), 10):
        for px, grp in groupby(prices):
            exp.append((order, 0, order - 7, -sign * len(list(grp)), str(px)))
    got_fills = _fills(out)
    assert got_fills == exp
    assert int(out.native.order_execution.liquidity.counters[3]) == 7
    compare_restart(sweep(sign, 2, "exact_fok", 4), full, out)
    fills = [{"order_id": int(o), "at": int(t), "signed_lots": int(q), "price_ticks": int(px)} for o, _, t, q, px in got_fills]
    exp_fills_dict = [{"order_id": int(o), "at": int(t), "signed_lots": int(q), "price_ticks": int(px)} for o, _, t, q, px in exp]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"sign": sign, "first": 2, "tif": "exact_fok", "cut": 4},
        "clock": {"cut": 4},
        "currency_unit": "native_ticks",
        "got": {"fills": fills, "lots_consumed": int(out.native.order_execution.liquidity.counters[3])},
        "exp": {"fills": exp_fills_dict, "lots_consumed": 7},
        "fills": fills,
        "exits": [dict(r) for r in fills],
        "raw_row_count": len(fills),
        "raw_total_lots": sum(abs(r["signed_lots"]) for r in fills),
        "branch_evidence": {"regression": "sweep_exact_fok"},
    })


@pytest.mark.parametrize("sign", [1, -1])
def test_ag539_h3_flat_reduce_only_guard_zero_flip(request, sign: int):
    req = _two_reduce_req(sign, ("fok", "ioc"), (2, 2), (2, 3), extra_flat_reduce=True)
    out = _simulate(req)
    got = _measure(out)
    assert got["terminal_lots"] == 0
    assert all(r["order_id"] != 12 for r in got["fills"])
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"sign": sign, "extra_flat_reduce_order": 12},
        "clock": {"ord10": 1, "ord11": 2, "ord12_flat": 3},
        "currency_unit": "native_ticks",
        "got": {"terminal_lots": got["terminal_lots"], "ord12_filled": False},
        "exp": {"terminal_lots": 0, "ord12_filled": False},
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_abs_lots"],
        "branch_evidence": {"separated_from_AG506_F1": True, "route": "rust_FinancialExecutionRequestV1"},
    })
