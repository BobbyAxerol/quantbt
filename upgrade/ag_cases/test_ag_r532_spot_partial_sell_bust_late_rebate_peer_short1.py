"""AG532. Check partially reserved spot inventory after a buy correction and late peer charge."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import orders
from tests.orders_q12108.test_public_recorded_reports import scheduled
from tests.q12116.test_recorded_spot_reduce_integrity import _native_rows
from tests.q12116.test_recorded_working_quantity_native import simulate
from tests.q12116.test_spot_sell_rights_after_bust import known, path, stream, wallet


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
            "round": "AG532",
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


# (name, lots, fee, change, extra, q_crit)
_CONFIGS = [
    ("partial_fee0_late_rebate", 2, 0, None, -1, 7),
    ("partial_fee1_late_rebate", 2, 1, None, -1, 7),
    ("partial_fee0_peer_fee1_no_edit", 2, 0, None, 1, 8),
    ("partial_fee0_peer_fee1_amend2", 2, 0, 2, 1, 7),
]


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("cfg", _CONFIGS, ids=[c[0] for c in _CONFIGS])
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_ag532_h1a_partial_sell_bust_late_rebate_peer_frontier(request, mode: str, cfg, delta: int):
    name, lots, fee, change, extra, q_crit = cfg
    q = q_crit + delta
    raw = path(q, fee=fee, lots=lots, change=change, peer=3, extra=extra, mode=mode, retry=True)

    # Independent check of the two causal thresholds:
    # (1) Buy correction at t=12 needs: q >= 3 (peer #12) + 4 (#11 hold) = 7 (late rebate at t=15 NOT yet available!)
    corr_ok = q >= 7
    # (2) After t=12 correction and optional t=13 amend, #11 hold remaining is:
    rem11_after = (change - lots if change is not None else 4 - lots - max(0, fee))
    peer_need = 3 + max(0, extra)
    free_before_peer = q - lots - fee - rem11_after
    peer_ok = corr_ok and (free_before_peer >= peer_need)

    if not corr_ok:
        with pytest.raises(ValueError, match="invalidate an owned spot reduce-only execution") as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        stage = "corr_rolled_back"
        rem11 = max(0, 4 - lots - max(0, fee))
        exp = {
            "stage": stage,
            "correction_count": 0,
            "original_fill_count": 2,
            "quote_available": 990 + 105 * lots,
            "base_available": 10 - lots - fee - rem11 - 3,
            "base_reserved": rem11 + 3,
        }
    elif not peer_ok:
        with pytest.raises(ValueError, match="exceeds owned base and its reservation") as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        stage = "peer_rejected"
        exp = {
            "stage": stage,
            "correction_count": 1,
            "original_fill_count": 2,
            "quote_available": 2000 - 98 * q + 105 * lots,
            "base_available": q - lots - fee - rem11_after - 3,
            "base_reserved": rem11_after + 3,
        }
    else:
        out = simulate(raw)
        n = out.native
        stage = "all_committed"
        exp = {
            "stage": stage,
            "correction_count": 1,
            "original_fill_count": 3,
            "quote_available": 2000 - 98 * q + 105 * lots + 303,
            "base_available": q - lots - fee - 3 - extra - rem11_after,
            "base_reserved": rem11_after,
        }
        # Cold restore parity on fully committed runs
        views, cold = stream(q=q, fee=fee, lots=lots, change=change, peer=3, extra=extra, mode=mode, retry=True)
        assert views == {t: known(t, q, lots, fee, change, extra) for t in range(4, 26)}
        assert wallet(cold.native) == wallet(n)

    w = dict((c, (a, r)) for c, a, r in wallet(n))
    got = {
        "stage": stage,
        "correction_count": int(n.order_execution.correction_count),
        "original_fill_count": int(n.order_execution.original_fill_count),
        "quote_available": int(w[0][0]),
        "base_available": int(w[1][0]),
        "base_reserved": int(w[1][1]),
    }
    diff = _first_diff(got, exp)
    assert diff is None, f"{name} delta={delta} mismatch {diff}\ngot={got}\nexp={exp}"

    mut1 = deepcopy(got)
    mut1["base_reserved"] += 1
    assert _first_diff(mut1, exp) == "root.base_reserved"
    mut2 = deepcopy(got)
    mut2["correction_count"] += 1
    assert _first_diff(mut2, exp) == "root.correction_count"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"mode": mode, "config": name, "q": q, "delta": delta, "lots": lots, "fee": fee, "change": change, "extra": extra},
        "got": got,
        "exp": exp,
        "clock": {"buy_fill": 5, "sell11_partial": 8, "buy_corr": 12, "edit11": 13 if change is not None else None, "peer12": 15},
        "currency_unit": "native_int_counts",
        "fills": [{"order_id": 10, "lots": q if corr_ok else 10}, {"order_id": 11, "lots": lots}] + ([{"order_id": 12, "lots": 3}] if peer_ok else []),
        "exits": [{"order_id": 11, "lots": lots}] + ([{"order_id": 12, "lots": 3}] if peer_ok else []),
        "raw_row_count": got["original_fill_count"],
        "raw_total_lots": (q if corr_ok else 10) + lots + (3 if peer_ok else 0),
        "branch_evidence": {"stage": stage, "partial_sell_before_bust": True, "late_rebate": extra < 0},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("extra", [-1, 1])
def test_ag532_h1b_future_peer_price_invariance(request, mode: str, extra: int):
    q = 8
    raw_b = path(q, fee=0, lots=2, peer=3, extra=extra, mode=mode, cut=30)
    rows_m = list(raw_b.order_bundle.recorded_reports)
    op_m = replace(rows_m[-1].operation, price="109", payload=(0, 1, 0, -3))
    rows_m[-1] = replace(rows_m[-1], price_ticks=109, operation=op_m) if mode == "incremental" else replace(rows_m[-1], operation=op_m)
    raw_m = replace(raw_b, order_bundle=replace(raw_b.order_bundle, recorded_reports=tuple(rows_m)))
    assert raw_b.order_bundle.recorded_reports[-1].operation.price != raw_m.order_bundle.recorded_reports[-1].operation.price

    pref_b = path(q, fee=0, lots=2, peer=3, extra=extra, mode=mode, cut=13)
    # Verify prefix cut=13 has ZERO peer #12 report
    assert all(r.order_id != 12 for r in pref_b.order_bundle.recorded_reports)
    out_b = simulate(raw_b)
    out_m = simulate(raw_m)
    w_b = wallet(out_b.native)
    w_m = wallet(out_m.native)
    # Future peer price changes quote cash by 3*(109-101)=24, leaves base wallet IDENTICAL!
    assert w_b[1] == w_m[1]
    assert w_b[0][2] == w_m[0][2] == 0
    assert w_b[0][1] != w_m[0][1]
    exp_base = (1, q - 2 - 3 - extra - 2, 2)
    assert _first_diff(w_b[1], exp_base) is None
    # Strict list check on base wallet
    wb_list = list(w_b[1])
    eb_list = list(exp_base)
    mut_l = deepcopy(wb_list)
    mut_l[2] += 1
    assert _first_diff(mut_l, eb_list) == "root[2]"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"mode": mode, "extra": extra, "peer_price_mut": 109},
        "got": {"base_wallet": wb_list},
        "exp": {"base_wallet": eb_list},
        "clock": {"prefix_cut": 13, "peer_at": 15},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": int(out_b.native.order_execution.original_fill_count),
        "raw_total_lots": 0,
        "branch_evidence": {"future_inputs_differ": True, "base_wallet_invariant": True},
    })


@pytest.mark.parametrize("q,change,backed", [(6, 3, True), (5, 3, False)])
def test_ag532_h2_regression_next_seller(request, q: int, change: int, backed: bool):
    raw = path(q, lots=0, change=change, peer=3, extra=-1, mode="cumulative", retry=True)
    if backed:
        n = simulate(raw).native
        assert wallet(n) == [(0, 2000 - 98 * q + 303, 0), (1, q - 3 - 3 + 1, 3)]
    else:
        with pytest.raises(ValueError, match="exceeds owned base and its reservation") as err:
            simulate(raw)
        n = err.value.quantbt_financial_partial
        assert wallet(n) == [(0, 2000 - 98 * q, 0), (1, q - 4 - 3, 7)]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"q": q, "change": change, "backed": backed},
        "got": {"correction_count": int(n.order_execution.correction_count)},
        "exp": {"correction_count": 1},
        "clock": {"mode": "regression"},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": int(n.order_execution.original_fill_count),
        "raw_total_lots": 0,
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
def test_ag532_h3_guard_simultaneous_fee_and_rebate_no_netting(request, mode: str):
    raw = path(7, lots=4, mode=mode)
    b = raw.order_bundle
    buy, sell, change = b.recorded_reports
    sell = replace(sell, operation=replace(sell.operation, fees=((1, -1, 705), (1, 1, 706))))
    cancel = scheduled(OrderExecutionCommand(action="cancel", command_id=14, order_id=12), 405, 13)
    bad = replace(
        raw,
        order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, cancel), recorded_reports=(buy, sell, change)),
    )
    with pytest.raises(ValueError, match="invalidate an owned spot reduce-only execution") as err:
        simulate(bad)
    n = err.value.quantbt_financial_partial
    assert int(n.order_execution.correction_count) == 0
    assert wallet(n) == [(0, 1410, 0), (1, 3, 3)]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"mode": mode, "q": 7},
        "got": {"correction_count": 0, "wallet": wallet(n)},
        "exp": {"correction_count": 0, "wallet": [(0, 1410, 0), (1, 3, 3)]},
        "clock": {"cancel_at": 13},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": int(n.order_execution.original_fill_count),
        "raw_total_lots": 0,
        "branch_evidence": {"no_same_tick_netting": True},
    })
