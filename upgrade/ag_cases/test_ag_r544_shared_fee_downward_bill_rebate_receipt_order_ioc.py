"""AG544. Distinguish economic fee cover from the order of client reports."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills

from tests.q12116.test_fee_inventory_rights import sale
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261544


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
            "round": "AG544",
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


def _build_raw(receipt_order: str, tokens: int, *, future_late: int | None = None):
    raw = books(
        "depth",
        tokens=tokens,
        eth=(-1,),
        btc=(3,),
        lots=(3, 1),
        arrival=9,
        credit="correct",
        charges=((3, 2, 901),),
        delta=((3, -1, 904),),
        zero=True,
    )
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, 9, 1, price=99, tif="ioc")
    # Invert ONLY receipt clocks while keeping ALL economic/available clocks strictly identical!
    fix, pay, delta = raw.carry_bundle.events
    if receipt_order == "rebate_first":
        feedback_lat = 4  # rebate fill receipt at 5+4=9
        pay = replace(pay, received_at=12)
        delta = replace(delta, received_at=14)
    else:
        feedback_lat = 8  # rebate fill receipt at 5+8=13
        pay = replace(pay, received_at=8)
        delta = replace(delta, received_at=9)
    depth = b.liquidity_bundle
    if future_late is not None:
        ev = list(depth.events)
        ev[-1] = replace(ev[-1], economic_at=future_late, available_at=future_late, received_at=future_late)
        depth = replace(depth, events=tuple(ev))
    return replace(
        raw,
        order_bundle=replace(
            b,
            profile=replace(b.profile, feedback_latency_ns=feedback_lat),
            scheduled_commands=(first, take),
            liquidity_bundle=depth,
        ),
        carry_bundle=CarryBundle((fix, pay, delta)),
    )


def _economic_clocks(raw):
    return {
        "carry": [(int(e.event_id), int(e.economic_at), int(e.available_at)) for e in raw.carry_bundle.events],
        "cmds": [(int(c.command.order_id), int(c.economic_at), int(c.available_at)) for c in raw.order_bundle.scheduled_commands],
    }


def _oracle(tokens: int):
    # Rebate +1 @ t=5, bill -2 @ t=7, downward revision +1 @ t=8 -> spendable at t=9 is `tokens`
    # IOC needs 3 fee tokens.
    ioc_filled = tokens >= 3
    fls = [{"order_id": 10, "px": 3, "lots": 1, "fee_c3": -1}]
    if ioc_filled:
        fls.append({"order_id": 11, "px": 99, "lots": 1, "fee_c3": 3})
    fls.append({"order_id": 10, "px": 3, "lots": 2, "fee_c3": -2})
    final_c3 = tokens + 1 - 2 + 1 - (3 if ioc_filled else 0) + 2
    return {
        "raw_row_count": len(fls),
        "raw_total_lots": sum(r["lots"] for r in fls),
        "ioc_filled": ioc_filled,
        "final_c3_avail": int(final_c3),
        "final_c3_res": 0,
        "fills": fls,
    }


def _measure(out):
    raw_fills = fills(out)
    fee_list = out.native.order_execution.report_fee_counts.tolist()
    fls = [
        {"order_id": int(o), "px": int(p), "lots": int(l), "fee_c3": int(fc)}
        for (o, p, l), fc in zip(raw_fills, fee_list, strict=True)
    ]
    bal3 = balances(out)[0, 3]
    return {
        "raw_row_count": len(fls),
        "raw_total_lots": sum(r["lots"] for r in fls),
        "ioc_filled": any(r["order_id"] == 11 for r in fls),
        "final_c3_avail": int(bal3[0]),
        "final_c3_res": int(bal3[1]),
        "fills": fls,
    }


@pytest.mark.parametrize("receipt_order", ["rebate_first", "bill_first"])
@pytest.mark.parametrize("tokens", [2, 3, 4])
@pytest.mark.parametrize("cut", [6, 8, 10])
def test_ag544_h1a_downward_bill_rebate_receipt_order_boundary(
    request, receipt_order: str, tokens: int, cut: int
):
    raw = _build_raw(receipt_order, tokens)
    alt = _build_raw("bill_first" if receipt_order == "rebate_first" else "rebate_first", tokens)
    # Prove economic & available clocks are STRICTLY identical!
    assert _economic_clocks(raw) == _economic_clocks(alt)
    assert raw.carry_bundle.events[1].received_at != alt.carry_bundle.events[1].received_at
    assert raw.order_bundle.profile.feedback_latency_ns != alt.order_bundle.profile.feedback_latency_ns

    out = replay(raw, cut)
    got = _measure(out)
    exp = _oracle(tokens)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    # Client-known report receipt clock reflects the inverted receipt order!
    clocks = out.native.order_execution.account_report_times.reshape(-1, 3).tolist()
    exp_pay_recv = 12 if receipt_order == "rebate_first" else 8
    exp_delta_recv = 14 if receipt_order == "rebate_first" else 9
    assert [7, 7, exp_pay_recv] in clocks
    assert [8, 8, exp_delta_recv] in clocks
    fill_lat = 4 if receipt_order == "rebate_first" else 8
    assert all(r["received_at"] == r["available_at"] + fill_lat for r in reports(out))

    mut = deepcopy(got)
    mut["final_c3_avail"] += 1
    assert _first_diff(mut, exp) == "root.final_c3_avail"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"receipt_order": receipt_order, "tokens": tokens, "cut": cut},
        "clock": {"rebate_econ": 5, "bill_econ": 7, "rev_econ": 8, "ioc_at": 9, "pay_recv": exp_pay_recv, "rev_recv": exp_delta_recv, "fill_lat": fill_lat},
        "currency_unit": "fee_token_c3",
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": [],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {"economic_clocks_identical": True, "mut_check": "root.final_c3_avail"},
    })


@pytest.mark.parametrize("receipt_order", ["rebate_first", "bill_first"])
@pytest.mark.parametrize("tokens", [2, 3])
def test_ag544_h1b_future_print_divergence_invariance(request, receipt_order: str, tokens: int):
    r_base = _build_raw(receipt_order, tokens, future_late=15)
    r_mut = _build_raw(receipt_order, tokens, future_late=17)
    assert r_base.order_bundle.liquidity_bundle.events[-1].economic_at != r_mut.order_bundle.liquidity_bundle.events[-1].economic_at

    got_base = _measure(replay(r_base, 8))
    got_mut = _measure(replay(r_mut, 8))
    pref_base = _measure(_simulate(view(r_base, 10)))
    pref_mut = _measure(_simulate(view(r_mut, 10)))
    assert _first_diff(pref_base, pref_mut) is None
    assert _first_diff(got_base, got_mut) is None
    mut = deepcopy(got_base)
    mut["fills"][0]["fee_c3"] += 1
    assert _first_diff(mut, got_mut) == "root.fills[0].fee_c3"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"receipt_order": receipt_order, "tokens": tokens},
        "clock": {"future_print_base": 15, "future_print_mut": 17},
        "currency_unit": "fee_token_c3",
        "got": got_base,
        "exp": got_mut,
        "fills": got_base["fills"],
        "exits": [],
        "raw_row_count": got_base["raw_row_count"],
        "raw_total_lots": got_base["raw_total_lots"],
        "branch_evidence": {"mut_check": "root.fills[0].fee_c3"},
    })


@pytest.mark.parametrize("arrival", [3, 6])
def test_ag544_h2_regression_taker_future_rebate(request, arrival: int):
    raw = books("depth", tokens=1, eth=(-1,), btc=(2,), arrival=arrival)
    b = raw.order_bundle
    first, _ = b.scheduled_commands
    take = sale(11, arrival, 1, price=99, tif="ioc")
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(first, take)))
    executions = [(10, 3, 1, (-1,)), (10, 3, 2, (-2,))]
    if 1 + int(arrival > 5) >= 2:
        executions.insert(int(arrival > 5), (11, 99, 1, (2,)))
    check(replay(raw, 5), 1, executions)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"arrival": arrival, "tokens": 1},
        "clock": {"rebate": 5, "arrival": arrival, "cut": 5},
        "currency_unit": "fee_token_c3",
        "got": {"execution_count": len(executions)},
        "exp": {"execution_count": len(executions)},
        "fills": [{"order_id": o, "px": p, "lots": l} for o, p, l, _ in executions],
        "exits": [],
        "raw_row_count": len(executions),
        "raw_total_lots": sum(l for _, _, l, _ in executions),
        "branch_evidence": {"regression": "test_taker_cannot_use_a_future_maker_rebate"},
    })


@pytest.mark.parametrize("charge_tokens", [40, 50])
def test_ag544_h3_unfunded_bill_atomic_rollback_guard(request, charge_tokens: int):
    raw = books("depth", tokens=30, lots=(20, 20), credit="correct", charges=(), delta=((2, 2, 801), (3, charge_tokens, 802)))
    prefix = _simulate(view(raw, 7)).native
    with pytest.raises(ValueError, match="InsufficientSpendable") as exc:
        _simulate(view(raw, 20))
    failed = exc.value.quantbt_financial_partial
    assert failed.balance_counts.tolist() == prefix.balance_counts.tolist()
    assert failed.order_execution.original_fill_count == 1
    valid_raw = _build_raw("rebate_first", 3)
    valid_out = replay(valid_raw, 8)
    assert _measure(valid_out)["ioc_filled"] is True
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"charge_tokens": charge_tokens},
        "clock": {"guard": "InsufficientSpendable_atomic_rollback"},
        "currency_unit": "fee_token_c3",
        "got": {"error": f"{type(exc.value).__name__}", "rollback_matches_prefix": True},
        "exp": {"rejected": True, "rollback_matches_prefix": True},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "InsufficientSpendable", "nearest_valid_ioc_filled": True},
    })
