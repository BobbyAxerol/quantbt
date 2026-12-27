"""AG529. Check funding publication and partial liquidation at the modeled minute boundary."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path
from random import Random

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_bar1m_pooled_composition import cold_result
from tests.q12116.test_oma_bar1m_active_maintenance import RECEIPT, SECOND
from tests.q12116.test_oma_bar1m_delayed_maintenance import ARRIVAL_AT, DETECTION_AT, delayed_inputs
from tests.q12116.test_oma_bar1m_intraminute_funding import Actor, C3, END, PAYMENT_AT, endpoint, market
from tests.q12116.test_owned_bar_funding import owned
from tests.q12116.test_seeded_bar1m_funding_arrival import with_fee
from tests.q12116.test_shared_owned_orders import fills, wallets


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
            "round": "AG529",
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


_REGIMES = {
    "breach_breach": ("80.2", -12),
    "breach_recover": ("80.2", 12),
    "healthy_breach": ("81.2", -12),
}

_SHIFTS = {
    "before_bar_close": PAYMENT_AT + 2,
    "at_ioc_receipt": RECEIPT,
    "after_ioc_receipt": RECEIPT + 35,
}


def _measure(split, actor):
    (bill,) = split.funding
    f_list = [
        {
            "signed_lots": int(f.signed_lots),
            "fee_count": int(f.report.fees[0][1]) if f.report.fees else 0,
            "received_at": int(f.report.received_at),
            "order_id": int(f.order_id),
        }
        for f in fills(split)
    ]
    exits = [dict(r) for r in f_list if r["signed_lots"] < 0]
    w_avail, w_res = wallets(split)[0, 1]
    return {
        "raw_fill_count": int(len(f_list)),
        "raw_total_abs_lots": int(sum(abs(r["signed_lots"]) for r in f_list)),
        "fills": f_list,
        "exits": exits,
        "entitled_lots": int(sum(q for _, q in bill.payment.entitled_lots)),
        "funding_amount": int(bill.payment.amount_counts[0][1]),
        "funding_received_at": int(bill.payment.received_at),
        "wallet_available": int(w_avail),
        "wallet_reserved": int(w_res),
        "pre_pub_views_all_held": all(row[1:] == [0, 202] for row in actor.views if C3 <= row[0] < bill.payment.received_at),
    }


def _expected(mark_str: str, impact: int, published: int):
    depth = 4
    fee = 2
    mark = Decimal(mark_str)
    equity = Decimal(200) + (mark - Decimal(100)) * Decimal(10)
    maint = mark / Decimal(10)
    closed = depth if equity < maint and equity + Decimal(impact) < maint else 0
    f_list = [{"signed_lots": 10, "fee_count": fee, "received_at": published, "order_id": fills_oid}
              for fills_oid in (101,)]
    if closed:
        f_list.append({"signed_lots": -closed, "fee_count": fee, "received_at": published, "order_id": 301})
    return {
        "closed": closed,
        "funding_amount": impact,
        "funding_received_at": published,
        "wallet_available": 200 + impact - 18 * closed - (fee if closed else 0),
        "wallet_reserved": 0,
        "raw_fill_count": 2 if closed else 1,
        "raw_total_abs_lots": 10 + closed,
        "expected_fills_lots": [10, -closed] if closed else [10],
        "expected_received_at": published,
        "expected_remaining_lots": 10 - closed,
    }


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("regime", ["breach_breach", "breach_recover", "healthy_breach"])
@pytest.mark.parametrize("shift_name", ["before_bar_close", "at_ioc_receipt", "after_ioc_receipt"])
def test_ag529_h1a_funding_receipt_shift_over_partial_ioc(
    request, feedback: str, regime: str, shift_name: str
):
    mark_str, impact = _REGIMES[regime]
    pay_recv = _SHIFTS[shift_name]
    # Note: for before_bar_close (PAYMENT_AT+2 < RECEIPT), actual publication is at least RECEIPT (or pay_recv if >= C3)
    data = delayed_inputs(
        market(depth=4, mark=mark_str, rate=str(-Decimal(impact) / 1000), payment_received=pay_recv)
    )
    req = with_fee(2)
    p = prepare_bar1m_close(req, data, feedback_policy=feedback)
    shared = owned(p)
    actor = Actor()
    out = endpoint().simulate(financial_request=req, market_inputs=data, strategy=actor, feedback_policy=feedback)
    split = shared.reconcile(out, expected_plan_identity=shared.identity)
    (bill,) = split.funding
    actual_pub = int(bill.payment.received_at)
    expected_pub = max(RECEIPT, pay_recv)
    assert actual_pub == expected_pub, f"actual_pub={actual_pub} != expected_pub={expected_pub} (pay_recv={pay_recv}, RECEIPT={RECEIPT})"
    assert [row for row in actor.views if C3 <= row[0] < actual_pub]

    exp_meta = _expected(mark_str, impact, expected_pub)
    got_raw = _measure(split, actor)
    got = {
        "raw_fill_count": got_raw["raw_fill_count"],
        "raw_total_abs_lots": got_raw["raw_total_abs_lots"],
        "entitled_lots": got_raw["entitled_lots"],
        "fills_lots": [r["signed_lots"] for r in got_raw["fills"]],
        "fills_fees": [r["fee_count"] for r in got_raw["fills"]],
        "fills_received_at": [r["received_at"] for r in got_raw["fills"]],
        "funding_amount": got_raw["funding_amount"],
        "funding_received_at": got_raw["funding_received_at"],
        "received_lots_before": int(split.received_lots(actual_pub - 1)[0, 0, "net", "a"]),
        "received_lots_at": int(split.received_lots(actual_pub)[0, 0, "net", "a"]),
        "wallet_available": got_raw["wallet_available"],
        "wallet_reserved": got_raw["wallet_reserved"],
        "pre_pub_views_all_held": got_raw["pre_pub_views_all_held"],
    }
    exp = {
        "raw_fill_count": exp_meta["raw_fill_count"],
        "raw_total_abs_lots": exp_meta["raw_total_abs_lots"],
        "entitled_lots": 10,
        "fills_lots": exp_meta["expected_fills_lots"],
        "fills_fees": [2] * exp_meta["raw_fill_count"],
        "fills_received_at": [expected_pub] * exp_meta["raw_fill_count"],
        "funding_amount": exp_meta["funding_amount"],
        "funding_received_at": expected_pub,
        "received_lots_before": 0,
        "received_lots_at": exp_meta["expected_remaining_lots"],
        "wallet_available": exp_meta["wallet_available"],
        "wallet_reserved": 0,
        "pre_pub_views_all_held": True,
    }
    diff = _first_diff(got, exp)
    assert diff is None, f"mismatch {diff}\ngot={got}\nexp={exp}"

    # Cold restore at ARRIVAL_AT + 1
    cold = cold_result(p, Actor, ARRIVAL_AT + 1, END)
    replay = shared.reconcile(cold, expected_plan_identity=shared.identity)
    assert split.receipts == replay.receipts and split.funding == replay.funding
    assert wallets(split) == wallets(replay)

    mut1 = deepcopy(got)
    mut1["fills_lots"][-1] -= 1
    assert _first_diff(mut1, exp) == f"root.fills_lots[{len(got['fills_lots']) - 1}]"
    mut2 = deepcopy(got)
    mut2["wallet_available"] += 1
    assert _first_diff(mut2, exp) == "root.wallet_available"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "regime": regime, "shift": shift_name, "pay_recv": pay_recv, "RECEIPT": RECEIPT},
        "got": got,
        "exp": exp,
        "clock": {"C3": C3, "PAYMENT_AT": PAYMENT_AT, "ARRIVAL_AT": ARRIVAL_AT, "actual_pub": actual_pub},
        "currency_unit": "native_int_counts",
        "fills": got_raw["fills"],
        "exits": got_raw["exits"],
        "raw_row_count": got["raw_fill_count"],
        "raw_total_lots": got["raw_total_abs_lots"],
        "branch_evidence": {
            "partial_liquidation_occurred": exp_meta["closed"] == 4,
            "cold_restore_exact_match": True,
            "receipt_held_until_pub": got["received_lots_before"] == 0,
        },
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("regime", ["breach_breach", "breach_recover"])
def test_ag529_h1b_future_decision_clock_invariance(request, feedback: str, regime: str):
    mark_str, impact = _REGIMES[regime]
    pay_recv = RECEIPT + 35
    data = delayed_inputs(
        market(depth=4, mark=mark_str, rate=str(-Decimal(impact) / 1000), payment_received=pay_recv)
    )
    req_base = with_fee(2)
    b = req_base.financial.order_bundle
    req_mut = replace(
        req_base,
        financial=replace(
            req_base.financial,
            order_bundle=replace(b, decision_times=(*b.decision_times, pay_recv + 10)),
        ),
    )
    assert req_base.financial.order_bundle.decision_times != req_mut.financial.order_bundle.decision_times
    p_b = prepare_bar1m_close(req_base, data, feedback_policy=feedback)
    p_m = prepare_bar1m_close(req_mut, data, feedback_policy=feedback)
    s_b = owned(p_b).reconcile(
        endpoint().simulate(financial_request=req_base, market_inputs=data, strategy=Actor(), feedback_policy=feedback),
        expected_plan_identity=owned(p_b).identity,
    )
    s_m = owned(p_m).reconcile(
        endpoint().simulate(financial_request=req_mut, market_inputs=data, strategy=Actor(), feedback_policy=feedback),
        expected_plan_identity=owned(p_m).identity,
    )
    got_b = [int(f.signed_lots) for f in fills(s_b)]
    got_m = [int(f.signed_lots) for f in fills(s_m)]
    assert _first_diff(got_b, got_m) is None
    assert _first_diff(wallets(s_b)[0, 1], wallets(s_m)[0, 1]) is None

    exp_meta = _expected(mark_str, impact, pay_recv)
    assert _first_diff(got_b, exp_meta["expected_fills_lots"]) is None
    mut_copy = deepcopy(got_b)
    mut_copy[0] += 1
    assert _first_diff(mut_copy, exp_meta["expected_fills_lots"]) == "root[0]"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "regime": regime, "future_decision_added": pay_recv + 10},
        "got": {"fills_lots": got_b},
        "exp": {"fills_lots": exp_meta["expected_fills_lots"]},
        "clock": {"pay_recv": pay_recv, "future_decision": pay_recv + 10},
        "currency_unit": "native_int_counts",
        "fills": got_b,
        "exits": [q for q in got_b if q < 0],
        "raw_row_count": len(got_b),
        "raw_total_lots": sum(abs(q) for q in got_b),
        "branch_evidence": {"future_inputs_differ": True, "prefix_wallets_identical": True},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag529_h2_regression_seed0(request, feedback: str):
    rng = Random(20261212)
    depth = rng.randint(1, 9)
    fee = rng.randint(1, 4)
    mark = Decimal(800 + rng.randrange(9)) / 10
    impact = -rng.randint(10, 15)
    equity = 200 + (mark - 100) * 10
    maint = mark / 10
    closed = depth if equity < maint and equity + impact < maint else 0
    published = C3 + rng.randint(25, 80)
    data = delayed_inputs(
        market(depth=depth, mark=str(mark), rate=str(-Decimal(impact) / 1000), payment_received=published)
    )
    req = with_fee(fee)
    p = prepare_bar1m_close(req, data, feedback_policy=feedback)
    shared = owned(p)
    out = endpoint().simulate(financial_request=req, market_inputs=data, strategy=Actor(), feedback_policy=feedback)
    split = shared.reconcile(out, expected_plan_identity=shared.identity)
    got = [int(f.signed_lots) for f in fills(split)]
    exp = [qty for qty in (10, -closed) if qty]
    assert _first_diff(got, exp) is None
    assert wallets(split)[0, 1] == (200 + impact - 18 * closed - (fee if closed else 0), 0)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"feedback": feedback, "seed": 0, "depth": depth, "fee": fee},
        "got": {"fills_lots": got},
        "exp": {"fills_lots": exp},
        "clock": {"published": published},
        "currency_unit": "native_int_counts",
        "fills": got,
        "exits": [q for q in got if q < 0],
        "raw_row_count": len(got),
        "raw_total_lots": sum(abs(q) for q in got),
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("guard_kind", ["quote_before_detection", "retrograde_payment_receipt"])
def test_ag529_h3_guards(request, guard_kind: str):
    if guard_kind == "quote_before_detection":
        data = delayed_inputs(market(depth=4), quote_at=DETECTION_AT - SECOND)
        with pytest.raises(ValueError, match="BAR1M_RISK_DELAY.*quote must follow detection") as exc:
            prepare_bar1m_close(with_fee(2), data, feedback_policy="SEALED_BATCH_FEEDBACK")
    else:
        with pytest.raises(Exception, match="BAR1M_FUNDING_CLOCK") as exc:
            data = delayed_inputs(market(depth=4, payment_received=PAYMENT_AT - 1))
            prepare_bar1m_close(with_fee(2), data, feedback_policy="SEQUENTIAL_FEEDBACK")
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "got": {"error_class": type(exc.value).__name__, "error_msg": str(exc.value)},
        "exp": {"rejected": True},
        "clock": {"guard": guard_kind},
        "currency_unit": "n/a",
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard_kind": guard_kind},
    })
