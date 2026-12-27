"""AG530. Account for FIFO and minimum maker fees when prints straddle a quantity reduction."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_cross_pool import _pool
from tests.q12116.test_hedge_pool_close_rights import run_hedge
from tests.q12116.test_hedge_pool_maker_transition import balances
from tests.q12116.test_hedge_pool_shared_print import shared
from tests.q12116.test_oma_joint_funding_risk import _rows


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
            "round": "AG530",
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


_PRINTS = {
    "single": ((25, 5),),
    "split_same_tick": ((25, 2), (25, 3)),
    "split_straddle_shrink": ((25, 2), (26, 3)),
}


def _fifo_oracle(first: int, effect: int, prints: tuple[tuple[int, int], ...]):
    # sizes=(3, 3), ahead=1; first fills 1 taker at t=22 -> leaves 2 working (or 1 after shrink to total=2!)
    other = 882 - first
    ahead = 1
    filled_first = 1  # 1 taker fill at t=22
    left = {first: 2, other: 3}
    shrunk = False
    maker_fills: list[tuple[int, int, int]] = []
    for at, vol in prints:
        if not shrunk and effect <= at:
            # shrink sets TOTAL order quantity to 2 -> remaining working = max(0, 2 - filled_first)
            left[first] = max(0, 2 - filled_first)
            shrunk = True
        spend = min(ahead, vol)
        ahead -= spend
        vol -= spend
        for oid in (first, other):
            n = min(left[oid], vol)
            if n:
                maker_fills.append((oid, at, n))
                left[oid] -= n
                if oid == first:
                    filled_first += n
                vol -= n
    return maker_fills


def _expected(first: int, maker: int, maker_fills: list[tuple[int, int, int]]):
    fills = [{"order_id": int(first), "economic_at": 22, "received_at": 26, "lots": 1, "price_ticks": 61, "role": 1}]
    for oid, at, n in maker_fills:
        fills.append({"order_id": int(oid), "economic_at": int(at), "received_at": int(at + 4), "lots": int(n), "price_ticks": 61, "role": 0})
    cash = {0: 12300, 7: 12300}
    sold = {0: 0, 7: 0}
    for row in fills:
        owner = 0 if row["order_id"] == 401 else 7
        sold[owner] += row["lots"]
        cash[owner] -= 3900 * row["lots"] + (100 if row["role"] == 1 else maker)
    fees = [100] * 5 + [maker] * len(maker_fills)
    return {
        "raw_fill_count": len(fills),
        "raw_total_lots": sum(r["lots"] for r in fills),
        "fills": fills,
        "fees": fees,
        "owner_cash": {"0": cash[0], "7": cash[7]},
        "owner_sold": {"0": sold[0], "7": sold[7]},
        "maker_fill_count": len(maker_fills),
    }


def _measure(out):
    rows = reports(out)
    fills = [
        {
            "order_id": int(r["order_id"]),
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "lots": int(r["fill_delta_lots"]),
            "price_ticks": int(r["fill_price_ticks"]),
            "role": int(r["liquidity_role"]),
        }
        for r in rows
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    fees = [int(r["count"]) for r in _rows(out, "account.fees")]
    assert fees == [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    bals = balances(out)
    term_pos = {int(r["account"]): int(r["lots"]) for r in _rows(out, "account.terminal_positions") if r["lots"] > 0 or r["account"] in (0, 7)}
    # Opening long lots: owner 0 -> 10, owner 7 -> 4
    pos_long = {int(r["account"]): int(r["lots"]) for r in _rows(out, "account.terminal_positions") if r["lots"] >= 0}
    sold_0 = 10 - pos_long[0]
    sold_7 = 4 - pos_long[7]
    return {
        "raw_fill_count": int(len(fills)),
        "raw_total_lots": int(sum(r["lots"] for r in fills)),
        "fills": fills,
        "fees": fees,
        "owner_cash": {"0": int(bals[0][0]), "7": int(bals[7][0])},
        "owner_sold": {"0": int(sold_0), "7": int(sold_7)},
        "maker_fill_count": int(sum(1 for r in fills if r["role"] == 0)),
    }


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("effect", [24, 25, 26])
@pytest.mark.parametrize("split_mode", ["single", "split_same_tick", "split_straddle_shrink"])
def test_ag530_h1a_split_print_around_shrink_matrix(request, first: int, effect: int, split_mode: str):
    prints = _PRINTS[split_mode]
    maker = 40
    cut = 25
    full = shared(first=first, maker=maker, sizes=(3, 3), edit="shrink", effect=effect, prints=prints, ahead=1, horizon=40)
    out = run_hedge(full)
    check_restore(out, full, shared(first=first, maker=maker, sizes=(3, 3), edit="shrink", effect=effect, prints=prints, ahead=1, horizon=cut))

    maker_fills = _fifo_oracle(first, effect, prints)
    got = _measure(out)
    exp = _expected(first, maker, maker_fills)
    diff = _first_diff(got, exp)
    assert diff is None, f"mismatch {diff}\ngot={got}\nexp={exp}"

    mut1 = deepcopy(got)
    mut1["fills"][-1]["lots"] += 1
    assert _first_diff(mut1, exp) == f"root.fills[{len(got['fills']) - 1}].lots"
    mut2 = deepcopy(got)
    mut2["owner_cash"]["0"] += 1
    assert _first_diff(mut2, exp) == "root.owner_cash.0"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"first": first, "effect": effect, "split_mode": split_mode, "maker": maker, "prints": list(prints)},
        "got": got,
        "exp": exp,
        "clock": {"fill_econ": [r["economic_at"] for r in got["fills"]], "fill_recv": [r["received_at"] for r in got["fills"]]},
        "currency_unit": "native_cents",
        "fills": got["fills"],
        "exits": [dict(r) for r in got["fills"] if r["role"] == 0],
        "raw_row_count": got["raw_fill_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {
            "restore_cut": cut,
            "shrink_effect": effect,
            "maker_fill_count": got["maker_fill_count"],
        },
    })


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("maker", [25, 40])
def test_ag530_h1a_fee_delta_isolated_from_split_reallocation(request, first: int, maker: int):
    # At effect=26, single vs split_same_tick have IDENTICAL owner_sold;
    # ONLY minimum-fee count increases by exactly `maker` for owner `first`!
    g_single = _measure(run_hedge(shared(first=first, maker=maker, sizes=(3, 3), edit="shrink", effect=26, prints=_PRINTS["single"], ahead=1, horizon=40)))
    g_same = _measure(run_hedge(shared(first=first, maker=maker, sizes=(3, 3), edit="shrink", effect=26, prints=_PRINTS["split_same_tick"], ahead=1, horizon=40)))
    g_straddle = _measure(run_hedge(shared(first=first, maker=maker, sizes=(3, 3), edit="shrink", effect=26, prints=_PRINTS["split_straddle_shrink"], ahead=1, horizon=40)))

    owner_first = "0" if first == 401 else "7"
    owner_other = "7" if first == 401 else "0"
    got_delta = {
        "same_tick_sold_unchanged": g_same["owner_sold"] == g_single["owner_sold"],
        "same_tick_fee_delta_first": g_single["owner_cash"][owner_first] - g_same["owner_cash"][owner_first],
        "same_tick_fee_delta_other": g_single["owner_cash"][owner_other] - g_same["owner_cash"][owner_other],
        "straddle_sold_shift_first": g_straddle["owner_sold"][owner_first] - g_single["owner_sold"][owner_first],
        "straddle_sold_shift_other": g_straddle["owner_sold"][owner_other] - g_single["owner_sold"][owner_other],
    }
    exp_delta = {
        "same_tick_sold_unchanged": True,
        "same_tick_fee_delta_first": maker,
        "same_tick_fee_delta_other": 0,
        "straddle_sold_shift_first": -1,
        "straddle_sold_shift_other": 1,
    }
    assert _first_diff(got_delta, exp_delta) is None, f"got={got_delta} exp={exp_delta}"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"first": first, "maker": maker, "mode": "fee_delta_isolation"},
        "got": got_delta,
        "exp": exp_delta,
        "clock": {"effect": 26},
        "currency_unit": "native_cents",
        "fills": g_straddle["fills"],
        "exits": [],
        "raw_row_count": g_straddle["raw_fill_count"],
        "raw_total_lots": g_straddle["raw_total_lots"],
        "branch_evidence": {"pure_min_fee_delta_isolated": True},
    })


@pytest.mark.parametrize("first", [401, 481])
@pytest.mark.parametrize("split_mode", ["single", "split_straddle_shrink"])
def test_ag530_h1b_future_print_invariance_and_mutation(request, first: int, split_mode: str):
    prints_b = _PRINTS[split_mode]
    prints_m = (*prints_b, (30, 4))
    assert prints_b != prints_m
    req_b = shared(first=first, maker=40, sizes=(3, 3), edit="shrink", effect=26, prints=prints_b, ahead=1, horizon=26)
    req_m = shared(first=first, maker=40, sizes=(3, 3), edit="shrink", effect=26, prints=prints_m, ahead=1, horizon=26)
    # Precondition on full horizon 40: inputs strictly differ after cutoff 26!
    full_b = shared(first=first, maker=40, sizes=(3, 3), edit="shrink", effect=26, prints=prints_b, ahead=1, horizon=40)
    full_m = shared(first=first, maker=40, sizes=(3, 3), edit="shrink", effect=26, prints=prints_m, ahead=1, horizon=40)
    assert len(full_b.financial.order_bundle.liquidity_bundle.events) < len(full_m.financial.order_bundle.liquidity_bundle.events)

    out_b = run_hedge(req_b)
    out_m = run_hedge(req_m)
    pref_b = _measure_prefix(out_b)
    pref_m = _measure_prefix(out_m)
    exp_maker = _fifo_oracle(first, 26, tuple(p for p in prints_b if p[0] <= 26))
    exp_pref = {
        "fills": [
            {"order_id": int(first), "economic_at": 22, "lots": 1},
            *[{"order_id": int(oid), "economic_at": int(at), "lots": int(n)} for oid, at, n in exp_maker],
        ]
    }
    assert _first_diff(pref_b, exp_pref) is None
    assert _first_diff(pref_b, pref_m) is None
    assert balances(out_b) == balances(out_m)

    mut = deepcopy(pref_b)
    mut["fills"][-1]["lots"] += 1
    assert _first_diff(mut, exp_pref) == f"root.fills[{len(pref_b['fills']) - 1}].lots"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"first": first, "split_mode": split_mode, "cutoff": 26},
        "got": pref_b,
        "exp": exp_pref,
        "clock": {"cutoff": 26, "future_print_at": 30},
        "currency_unit": "native_cents",
        "fills": pref_b["fills"],
        "exits": [],
        "raw_row_count": len(pref_b["fills"]),
        "raw_total_lots": sum(r["lots"] for r in pref_b["fills"]),
        "branch_evidence": {"future_inputs_differ": True, "prefix_identical": True},
    })


def _measure_prefix(out):
    rows = reports(out)
    fills = [
        {"order_id": int(r["order_id"]), "economic_at": int(r["economic_at"]), "lots": int(r["fill_delta_lots"])}
        for r in rows
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ]
    return {"fills": fills}


@pytest.mark.parametrize("first", [401, 481])
def test_ag530_h2_regression_shrink_effect25(request, first: int):
    out = run_hedge(shared(first=first, maker=25, sizes=(3, 3), edit="shrink", effect=25, prints=((25, 5),), ahead=1, horizon=40))
    got = _measure(out)
    exp = _expected(first, 25, _fifo_oracle(first, 25, ((25, 5),)))
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"first": first, "effect": 25},
        "got": got,
        "exp": exp,
        "clock": {"mode": "regression"},
        "currency_unit": "native_cents",
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": got["raw_fill_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("first", [401, 481])
def test_ag530_h3_guard_rejected_maker_does_not_burn_split_print(request, first: int):
    other = 882 - first
    out = run_hedge(shared(first=first, maker=125, sizes=(2, 2), prints=((25, 2), (25, 1)), ahead=1, horizon=40))
    rows = reports(out)
    assert any(
        r["order_id"] == first
        and r["economic_at"] == 25
        and r["reason"] == "pending SELL risk repricing requires deficit-free baselines"
        for r in rows
    )
    got_fills = [(int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])) for r in rows if r["order_id"] >= 300 and r["fill_delta_lots"]]
    assert got_fills == [(first, 22, 1), (other, 25, 1), (other, 25, 1)]
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"first": first, "maker": 125},
        "got": {"fills": got_fills},
        "exp": {"fills": [(first, 22, 1), (other, 25, 1), (other, 25, 1)]},
        "clock": {"reject_at": 25},
        "currency_unit": "native_cents",
        "fills": got_fills,
        "exits": [],
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(q for _, _, q in got_fills),
        "branch_evidence": {"first_rejected_without_burning_print": True},
    })
