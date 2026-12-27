"""AG457. Reconstruct FOK depth after two updates and distinguish unspendable quote dust."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance

SEED = 20261457


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _split_depth_request(unit: str, demand: int, t_fok: int, fee: int):
    events = [
        book_event(1, 1, levels=((-1, 100, 1), (-1, 101, 1))),
        book_event(2, 5, levels=((-1, 100, 1), (-1, 101, 2)), previous=1),
    ]
    sched = place(10, t_fok, tif="fok", price=200)
    first = replace(sched, command=replace(sched.command, demand_unit=unit, demand_count=demand))
    second = place(11, t_fok + 1, tif="ioc", price=100, lots=1)
    raw = request(events, [first, second])
    orders = raw.order_bundle
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee),) if fee else ()
    inst = replace(orders.instruments[0], maximum_lots=1000, maker_fees=fees, taker_fees=fees)
    return replace(raw, order_bundle=replace(orders, instruments=(inst,)))


def _audited(raw, at: int):
    plan = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=96, maximum_cash_postings=512,
        maximum_position_postings=256, maximum_state_cells=128, maximum_auxiliary_rows=4096,
    )
    b = raw.order_bundle
    orders = replace(b, scheduled_commands=tuple(r for r in b.scheduled_commands if r.available_at <= at))
    depth = replace(b.liquidity_bundle, events=tuple(e for e in b.liquidity_bundle.events if e.available_at <= at))
    req_at = replace(raw, order_bundle=replace(orders, liquidity_bundle=depth), as_of=at, carry_bundle=CarryBundle(()))
    return FinancialExecutionRequestV1(financial=FinancialAuditedReplayRequestV2.from_financial(req_at, audit_plan=plan))


def _run(raw):
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    return ep.simulate(financial_request=_audited(raw, 10))


def _book_dict(res):
    rows = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    fees = [int(r["count"]) for r in res.financial_audit_page("account.fees", 0)["rows"]]
    liq = res.native.order_execution.liquidity
    return {
        "fills": [list(x) for x in fills(res)],
        "balances": [[int(r["available"]), int(r["reserved"])] for r in rows],
        "fees": fees,
        "lots_consumed": int(dict(zip(liq.counter_names, liq.counters, strict=True))["lots_consumed"]),
    }


@pytest.mark.parametrize("fee", [0, 1])
@pytest.mark.parametrize("t_fok", [2, 6], ids=["between_updates", "after_update2"])
def test_ag457_h1a_lots3_fok_between_vs_after_update(request, fee: int, t_fok: int):
    raw = _split_depth_request("lots", 3, t_fok, fee)
    res = _run(raw)
    if t_fok == 2:
        exp_fills = [[11, 100, 1]]
        assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in res.native.order_execution.report_reasons
    else:
        exp_fills = [[10, 100, 1], [10, 101, 2]]
    cost = sum(p * q + fee for _, p, q in exp_fills)
    qty = sum(q for _, _, q in exp_fills)
    got = _book_dict(res)
    exp = {
        "fills": exp_fills,
        "balances": [[20_000 - cost, 0], [qty, 0]],
        "fees": [fee] * len(exp_fills) if fee else [],
        "lots_consumed": qty,
    }
    assert _first_diff(got, exp) is None
    _record({
        "round": "AG457", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"unit": "lots", "fee": fee, "t_fok": t_fok}, "got": got, "exp": exp,
    })


@pytest.mark.parametrize("t_fok", [2, 6], ids=["between_updates", "after_update2"])
@pytest.mark.parametrize("budget", [303, 304, 305])
def test_ag457_h1b_quote_fok_dust_and_exact_fee_frontier(request, t_fok: int, budget: int):
    fee = 1
    raw = _split_depth_request("quote_fee_inclusive", budget, t_fok, fee)
    res = _run(raw)
    # 1@100 + fee(1) = 101; 2@101 + fee(1) = 203 -> total for 3 lots = 304.
    # At budget=303: remaining 202 < 203 for 2 lots @ 101, so affordable is 2 lots (1@100 + 1@101 = 203, dust 100)!
    # Both t_fok=2 (2 lots available) and t_fok=6 (3 lots available) fill 2 lots at budget=303!
    # At budget >= 304: affordable is 3 lots -> t_fok=2 fails (only 2 available -> peer takes 1@100), t_fok=6 fills 3 lots!
    if budget == 303:
        exp_fills = [[10, 100, 1], [10, 101, 1]]
    elif t_fok == 2:
        exp_fills = [[11, 100, 1]]
        assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in res.native.order_execution.report_reasons
    else:
        exp_fills = [[10, 100, 1], [10, 101, 2]]
    cost = sum(p * q + fee for _, p, q in exp_fills)
    qty = sum(q for _, _, q in exp_fills)
    got = _book_dict(res)
    exp = {
        "fills": exp_fills,
        "balances": [[20_000 - cost, 0], [qty, 0]],
        "fees": [fee] * len(exp_fills),
        "lots_consumed": qty,
    }
    assert _first_diff(got, exp) is None
    _record({
        "round": "AG457", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"unit": "quote_fee_inclusive", "budget": budget, "t_fok": t_fok},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("fee", [0, 1])
def test_ag457_h1c_cold_restore_between_updates(request, fee: int):
    raw = _split_depth_request("lots", 3, 2, fee)
    root = _audited(raw, 1)
    with NativeFinancialStreamSessionV2(root) as owner:
        _advance(owner)
        owner.append(_audited(raw, 10), expected_generation=0)
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    owner, state = NativeFinancialStreamSessionV2.restore(
        root, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=CALLER_SCHEMA
    )
    with owner:
        assert state == CALLER_BYTES
        _advance(owner)
        res = owner.result(finalize=True)
        got = _book_dict(res)
        exp = _book_dict(_run(raw))
        assert got == exp
        assert got["fills"] == [[11, 100, 1]]
    _record({
        "round": "AG457", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"fee": fee, "restore": True}, "got": got, "exp": exp,
    })


@pytest.mark.parametrize("unit", ["quote_notional", "quote_fee_inclusive"])
def test_ag457_h2_reg_depth_shortage_baseline(request, unit: str):
    fee = 1 if unit == "quote_fee_inclusive" else 0
    raw = request_reg = None
    from tests.q12116.test_depth_quote_fok_residual import _request as reg_req, _run as reg_run, _assert_book
    raw = reg_req(unit, 200 + 2 * fee, ((100, 1), (101, 4)), fee=fee)
    _assert_book(reg_run(raw), [(11, 100, 1)], fee)
    _record({
        "round": "AG457", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"unit": unit},
    })


@pytest.mark.parametrize("mutation", ["failed_fok_steals_depth", "dust_counts_as_lot"])
def test_ag457_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fills": [[11, 100, 1]], "lots_consumed": 1}
    bad = deepcopy(exp)
    if mutation == "failed_fok_steals_depth":
        bad["fills"] = []
        assert _first_diff(bad, exp) == "fills"
    else:
        bad["lots_consumed"] = 3
        assert _first_diff(bad, exp) == "lots_consumed"
    _record({
        "round": "AG457", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
