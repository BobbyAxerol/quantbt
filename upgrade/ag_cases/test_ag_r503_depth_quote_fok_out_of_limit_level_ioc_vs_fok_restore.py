"""AG503. Eligible quote depth and residual budget for IOC and FOK."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as depth_req
from tests.q12116.test_depth_quote_fok_residual import _assert_book, _audited, _request, _run
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance

SEED = 20261503


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _limit101_req(unit: str, budget_base: int, book_kind: str, tif: str, *, fee: int = 1, include_peer: bool = True):
    levels = ((100, 1), (101, 2), (102, 2)) if book_kind == "out_of_limit" else ((100, 1), (101, 4))
    budget = budget_base + (2 * fee if unit == "quote_fee_inclusive" else 0)
    sched = place(10, 2, tif=tif, price=101)
    first = replace(sched, command=replace(sched.command, demand_unit=unit, demand_count=budget))
    cmds = [first]
    if include_peer:
        cmds.append(place(11, 3, tif="ioc", price=100, lots=1))
    raw = depth_req([book_event(1, 1, levels=tuple((-1, p, q) for p, q in levels))], cmds)
    orders = raw.order_bundle
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee),)
    inst = replace(orders.instruments[0], maximum_lots=1000, maker_fees=fees, taker_fees=fees)
    return replace(raw, order_bundle=replace(orders, instruments=(inst,))), budget


def _oracle(book_kind: str, tif: str, unit: str, budget_base: int):
    # Per a535935 depth_fills.rs:297-305 & quantities.rs:26-47, quote_residual_affordable
    # tests affordability across ALL eligible book level prices ([100, 101]) independently
    # of consumed depth. At budget_base=301:
    # - quote_notional (budget=301): after 1@100 + 1@101 = 201, residual=100 >= 100
    #   (affordable at filled level 100), so FOK rejects while IOC keeps partial fills.
    # - quote_fee_inclusive (budget=303, fee=1): after 101 + 102 = 203, residual=100 < 101
    #   (unspendable dust even at level 100), so both FOK and IOC fill 1@100 + 1@101.
    if budget_base == 301:
        if unit == "quote_notional" and tif == "fok":
            return [(11, 100, 1)], True
        return [(10, 100, 1), (10, 101, 1)], False
    if budget_base == 302:
        return [(10, 100, 1), (10, 101, 2)], False
    if book_kind == "all_in_limit":
        return [(10, 100, 1), (10, 101, 3)], False
    if tif == "fok":
        return [(11, 100, 1)], True
    return [(10, 100, 1), (10, 101, 2)], False


@pytest.mark.parametrize("book_kind", ["out_of_limit", "all_in_limit"])
@pytest.mark.parametrize("tif", ["fok", "ioc"])
@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
@pytest.mark.parametrize("budget_base", [301, 302, 403])
def test_ag503_h1a_out_of_limit_level_fok_vs_ioc(
    request, book_kind: str, tif: str, unit: str, budget_base: int
):
    raw, budget = _limit101_req(unit, budget_base, book_kind, tif, fee=1)
    res = _run(raw)
    exp_fills, exp_fok_fail = _oracle(book_kind, tif, unit, budget_base)
    _assert_book(res, exp_fills, 1)
    reasons = [r["reason"] for r in reports(res) if r["order_id"] == 10 and r["reason"]]
    if exp_fok_fail:
        assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in reasons
    else:
        assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" not in reasons
    got_fills = [list(x) for x in fills(res)]
    got_fees = [int(r["count"]) for r in res.financial_audit_page("account.fees", 0)["rows"]]
    _record(
        {
            "round": "AG503",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"book_kind": book_kind, "tif": tif, "unit": unit, "budget_base": budget_base, "budget": budget},
            "clock": {"book_at": 1, "order10_at": 2, "peer11_at": 3},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills, "fees": got_fees, "reasons": reasons},
            "exp": {"fills": [list(x) for x in exp_fills], "fok_fail": exp_fok_fail},
        }
    )


@pytest.mark.parametrize("tif", ["fok", "ioc"])
@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
def test_ag503_h1b_restore_between_order10_and_peer11_and_mutation(
    request, tif: str, unit: str
):
    raw, _ = _limit101_req(unit, 403, "out_of_limit", tif, fee=1, include_peer=True)
    raw_no_peer, _ = _limit101_req(unit, 403, "out_of_limit", tif, fee=1, include_peer=False)
    assert raw.order_bundle.scheduled_commands != raw_no_peer.order_bundle.scheduled_commands
    root = _audited(raw, 2)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        f_at2 = list(fills(owner.result()))
        with NativeFinancialStreamSessionV2(_audited(raw_no_peer, 2)) as ctrl:
            _advance(ctrl)
            assert list(fills(ctrl.result())) == f_at2
        owner.append(_audited(raw, 3), expected_generation=0)
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    cold, st = NativeFinancialStreamSessionV2.restore(
        root, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=CALLER_SCHEMA
    )
    with cold:
        assert st == CALLER_BYTES
        _advance(cold)
        final = cold.result(finalize=True)
    exp_fills, _ = _oracle("out_of_limit", tif, unit, 403)
    _assert_book(final, exp_fills, 1)
    final_no_peer = _run(raw_no_peer)
    if tif == "fok":
        assert list(fills(final)) == [(11, 100, 1)]
        assert list(fills(final_no_peer)) == []
        assert list(fills(final)) != list(fills(final_no_peer))
    got_fills = [list(x) for x in fills(final)]
    mutated = deepcopy(got_fills)
    mutated[0][2] += 1
    diff = _first_diff(mutated, [list(x) for x in exp_fills])
    assert diff
    _record(
        {
            "round": "AG503",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"tif": tif, "unit": unit, "cut": 2},
            "clock": {"order10_at": 2, "cut": 2, "peer11_at": 3},
            "currency": "quote_ticks_int",
            "got": {
                "fills_at_cut2": [list(x) for x in f_at2],
                "final_fills": got_fills,
                "final_no_peer_fills": [list(x) for x in fills(final_no_peer)],
                "post_cut_inputs_differ": True,
                "mutation_diff": diff,
            },
            "exp": {"final_fills": [list(x) for x in exp_fills]},
        }
    )


@pytest.mark.parametrize("unit,fee", [("quote_notional", 0), ("quote_fee_inclusive", 1)])
def test_ag503_h2_regression_depth_shortage(request, unit: str, fee: int):
    raw = _request(unit, 200 + 2 * fee, ((100, 1), (101, 4)), fee=fee)
    res = _run(raw)
    _assert_book(res, [(11, 100, 1)], fee)
    assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in res.native.order_execution.report_reasons
    _record(
        {
            "round": "AG503",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"unit": unit, "fee": fee},
            "clock": {"order10_at": 2, "peer11_at": 3},
            "currency": "quote_ticks_int",
            "got": {"fills": [list(x) for x in fills(res)]},
            "exp": {"fills": [[11, 100, 1]]},
        }
    )


@pytest.mark.parametrize("guard", ["zero_budget", "order_lot_cap"])
def test_ag503_h3_guard_zero_budget_and_lot_cap(request, guard: str):
    if guard == "zero_budget":
        with pytest.raises((ValueError, TypeError)) as exc:
            _run(_request("quote_notional", 0, ((100, 1), (101, 4)), fee=0))
        got = {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)}
        exp = {"error_type": "ValueError/TypeError"}
    else:
        res = _run(_request("quote_fee_inclusive", 352, ((100, 4),), cap=2, fee=1))
        _assert_book(res, [(11, 100, 1)], 1)
        reasons = [r["reason"] for r in reports(res) if r["order_id"] == 10 and r["reason"]]
        assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in reasons
        got = {"fills": [list(x) for x in fills(res)], "reasons": reasons}
        exp = {"reason": "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"}
    _record(
        {
            "round": "AG503",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_ticks_int",
            "got": got,
            "exp": exp,
        }
    )
