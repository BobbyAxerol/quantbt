"""AG492. Cross-pool funding before IOC, receipt windows and exact recovery boundary."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts.bar1m import Bar1MFundingInputsV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import BAR1M_CROSS_POOL_FUNDING_CAPABILITY
from quantbt.planning.bar1m import ACTIVE_MAINTENANCE_CONTRACT, prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_oma_bar1m_coherent_cross_market import CrossActor, _execute, _pool_oracle
from tests.q12116.test_oma_bar1m_cross_pool_delayed_maintenance import (
    ARRIVAL_AT,
    ARRIVAL_ORDER,
    C4,
    C5,
    END,
    SECOND,
    _clock_events,
    _terminal_fingerprint,
)
from tests.q12116.test_oma_bar1m_cross_pool_funding import (
    CALLER,
    ENTITLEMENT,
    PAYMENT,
    PAYMENT_AT,
    RECEIPT_AT,
    funded_case,
)
from tests.q12116.test_oma_joint_funding_risk import _clock, _rows

SEED = 20261492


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


def _ref100_case(*, rate: str, fixing_offset: int = 23, payment_received_at: int = RECEIPT_AT):
    request, market = funded_case(rate=rate, fixing_lots=97)
    active = market.active_maintenance
    funding = active.funding
    fixing_at = C4 + fixing_offset * SECOND
    ent = replace(
        funding.entitlement,
        economic_at=fixing_at,
        available_at=fixing_at,
        received_at=fixing_at + 1,
        reference="100",
    )
    pay = replace(funding.payment, received_at=payment_received_at)
    return request, replace(
        market,
        active_maintenance=replace(
            active, funding=Bar1MFundingInputsV1(entitlement=ent, payment=pay)
        ),
    )


def _oracle_ref100(rate: str):
    amount_map = {"0.01": -10, "-0.013": 13, "-0.014": 14}
    amount = amount_map[rate]
    breach = (6 + amount) < 20
    if breach:
        return dict(amount=amount, breach=True, lots=6, realized=-20, cash=174 + amount, nav=24 + amount, mm=16.4)
    return dict(amount=amount, breach=False, lots=10, realized=0, cash=196 + amount, nav=6 + amount, mm=20.0)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate", ["0.01", "-0.013", "-0.014"])
@pytest.mark.parametrize("fixing_offset", [20, 23])
def test_ag492_h1a_entitlement_timing_and_exact_mm_flip_boundary(
    request, feedback: str, rate: str, fixing_offset: int
):
    req, market = _ref100_case(rate=rate, fixing_offset=fixing_offset)
    result, actor = _execute(req, market, feedback)
    exp = _oracle_ref100(rate)
    _pool_oracle(
        result,
        cash=exp["cash"],
        lots=exp["lots"],
        realized=exp["realized"],
        nav=exp["nav"],
        mm=exp["mm"],
        headroom=exp["nav"] - exp["mm"],
    )
    ent, = _rows(result, "carry.entitlements")
    pay, = _rows(result, "carry.funding_payments")
    assert (int(ent["lots"]), int(ent["requested_lots"]), bool(ent["paid"])) == (10, 97, True)
    assert (int(pay["payment_id"]), int(pay["amount"])) == (PAYMENT, exp["amount"])
    reductions = [r for r in fills(result) if r["order_id"] == ARRIVAL_ORDER]
    if exp["breach"]:
        assert len(reductions) == 1
        assert (int(reductions[0]["fill_delta_lots"]), int(reductions[0]["fill_price_ticks"])) == (4, 95)
        assert _clock(reductions[0]) == (C5, C5, RECEIPT_AT)
    else:
        assert reductions == []
        assert all(r["reason"] != "MODELED_BAR_MAINTENANCE_CANCEL" for r in reports(result))
    pre_views = [v for v in actor.views if v[0] == C5 + 19]
    assert pre_views == [[C5 + 19, 10, -10, 196, 10]]
    assert actor.views[-1][1:] == [exp["lots"], -10, exp["cash"], 10]
    booking_clock = result.metadata[ACTIVE_MAINTENANCE_CONTRACT]["funding_booking_clock"]
    assert booking_clock == "SEALED_CLOSE"
    pos_primary = int([r for r in _rows(result, "account.terminal_positions") if r["instrument"] == 0][0]["lots"])
    cash_primary = int([r for r in _rows(result, "account.terminal_balances") if r["account"] == 0][0]["available"])
    _record(
        {
            "round": "AG492",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "rate": rate, "fixing_offset": fixing_offset, "reference": "100"},
            "clock": {"fixing_at": C4 + fixing_offset * SECOND, "payment_at": PAYMENT_AT, "arrival_at": ARRIVAL_AT, "receipt_at": RECEIPT_AT},
            "currency": "quote_unit",
            "got": {
                "ent_lots": int(ent["lots"]),
                "requested_lots": int(ent["requested_lots"]),
                "amount": int(pay["amount"]),
                "lots": pos_primary,
                "cash": cash_primary,
                "last_view": list(actor.views[-1]),
                "booking_clock": booking_clock,
            },
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate", ["-0.013", "-0.014"])
def test_ag492_h1b_restore_between_payment_and_arrival_future_invariance(
    request, feedback: str, rate: str
):
    req, market = _ref100_case(rate=rate, fixing_offset=23, payment_received_at=RECEIPT_AT)
    req_f, market_f = _ref100_case(rate=rate, fixing_offset=23, payment_received_at=C5 + 40)
    expected, expected_actor = _execute(req, market, feedback)
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    assert BAR1M_CROSS_POOL_FUNDING_CAPABILITY in prepared.request.handshake.required_capabilities

    cutoff = C4 + 26 * SECOND
    actor = CrossActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert all(v[0] < RECEIPT_AT for v in actor.views)
        cp = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(actor.views).encode())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        warm_res = warm.result(finalize=True)
        assert _terminal_fingerprint(warm_res) == _terminal_fingerprint(expected)
        assert actor.views == expected_actor.views

    packet = Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller_bytes = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=cp.fingerprint, caller_schema=CALLER
    )
    with cold:
        cold_actor = CrossActor(json.loads(caller_bytes))
        cold.append(END, expected_generation=packet.progress.generation)
        cold.drain(cold_actor)
        cold_res = cold.result(finalize=True)
        assert _terminal_fingerprint(cold_res) == _terminal_fingerprint(expected)
        assert cold_actor.views == expected_actor.views

    # Future receipt shift invariance at horizon=C5+19
    prepared_f = prepare_bar1m_close(req_f, market_f, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C5 + 19) as w1, Bar1MCloseStreamV1(prepared_f, horizon=C5 + 19) as w2:
        a1, a2 = CrossActor(), CrossActor()
        w1.drain(a1)
        w2.drain(a2)
        assert a1.views == a2.views

    got_pay = _rows(cold_res, "carry.funding_payments")
    exp = _oracle_ref100(rate)
    mutated = deepcopy(got_pay)
    mutated[0]["amount"] += 1
    diff = _first_diff(mutated, got_pay)
    assert diff
    _record(
        {
            "round": "AG492",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "rate": rate, "cutoff": cutoff},
            "clock": {"payment_at": PAYMENT_AT, "cutoff": cutoff, "arrival_at": ARRIVAL_AT},
            "currency": "quote_unit",
            "got": {"payments": got_pay, "warm_cold_equal": True, "mutation_diff": diff},
            "exp": {"amount": exp["amount"], "breach": exp["breach"]},
        }
    )


@pytest.mark.parametrize("rate,exp_amt,exp_lots", [("0.01", -9, 6), ("-0.02", 18, 10)])
def test_ag492_h2_regression_baseline_funded_case(request, rate: str, exp_amt: int, exp_lots: int):
    req, market = funded_case(rate=rate, fixing_lots=97)
    result, _ = _execute(req, market, FEEDBACK_POLICIES[0])
    pay, = _rows(result, "carry.funding_payments")
    ent, = _rows(result, "carry.entitlements")
    assert int(ent["lots"]) == 10 and int(ent["requested_lots"]) == 97
    assert int(pay["amount"]) == exp_amt
    pos = [int(r["lots"]) for r in _rows(result, "account.terminal_positions") if r["instrument"] == 0]
    assert pos == [exp_lots]
    _record(
        {
            "round": "AG492",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"feedback": FEEDBACK_POLICIES[0], "rate": rate},
            "clock": {"payment_at": PAYMENT_AT, "receipt_at": RECEIPT_AT},
            "currency": "quote_unit",
            "got": {"amount": int(pay["amount"]), "lots": pos[0]},
            "exp": {"amount": exp_amt, "lots": exp_lots},
        }
    )


@pytest.mark.parametrize(
    "kind,pattern",
    [
        ("fixing_after_payment", "BAR1M_FUNDING_CLOCK|BAR1M_RISK_CAUSAL_ORDER|BAR1M_POOL_FUNDING_CLOCK"),
        ("payment_at_arrival", "BAR1M_POOL_FUNDING_CLOCK"),
        ("instrument_1", "BAR1M_FUNDING_CLOCK"),
        ("account_1", "BAR1M_FUNDING_CLOCK"),
    ],
)
def test_ag492_h3_guard_invalid_funding_clock_or_authority(request, kind: str, pattern: str):
    with pytest.raises(ValueError, match=pattern) as exc:
        if kind == "fixing_after_payment":
            req, market = _ref100_case(rate="0.01", fixing_offset=25)
        elif kind == "payment_at_arrival":
            req, market = funded_case(payment_at=ARRIVAL_AT)
        elif kind == "instrument_1":
            req, market = funded_case(instrument=1)
        else:
            req, market = funded_case(account=1)
        prepare_bar1m_close(req, market, feedback_policy=FEEDBACK_POLICIES[0])
    _record(
        {
            "round": "AG492",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"kind": kind},
            "clock": {"payment_at": PAYMENT_AT, "arrival_at": ARRIVAL_AT},
            "currency": "quote_unit",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"error_pattern": pattern},
        }
    )
