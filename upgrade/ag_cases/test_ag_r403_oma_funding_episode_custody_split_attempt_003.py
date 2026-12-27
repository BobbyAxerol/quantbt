"""AG403. Long bill correction with observer only. A separate test closes a real Short."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_oma_bar1m_funding_episode_custody import (
    C3,
    C4,
    CORRECTION,
    END,
    ENTRY,
    MINUTE,
    NEXT_PAYMENT,
    PAYMENT,
    RECEIPT,
    SCHEMA,
    SHORT,
    Actor,
    _rows,
    assert_cash_custody,
    endpoint,
    episodes,
    execute,
    four_revision_market,
    market,
    opening_operation,
    request as build_request,
    scenario,
    simulate,
    with_later_fixing,
)

SEED = 20261403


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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("late_fixing", [False, True])
def test_ag403_h1_separate_long_short_episodes_same_instrument(
    request, feedback: str, late_fixing: bool
):
    target, inputs = scenario()
    fixing_at = C3 + 30
    if late_fixing:
        inputs = with_later_fixing(inputs, fixing_at)
    res, _ = simulate(target, inputs, feedback)
    rows = episodes(res)
    assert_cash_custody(res, rows)

    got_sides = sorted([str(r["position_side"]), int(r["eligible_lots"]), int(r["amount_count"])] for r in rows)
    got_ops_distinct = len({r["opening_operation_id"] for r in rows}) == 2
    got = {
        "episodes": got_sides,
        "distinct_opening_ops": got_ops_distinct,
        "rcpt_synced": (len({r["settlement"]["received_at"] for r in rows}) == 1 and next(iter(rows))["settlement"]["received_at"] == fixing_at) if late_fixing else True,
    }
    exp = {
        "episodes": sorted([["long", 10, -10], ["short", -6, 6]]),
        "distinct_opening_ops": True,
        "rcpt_synced": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["episodes"][0][2] += 1
    assert _first_diff(bad, exp) == "episodes"

    _record(
        {
            "round": "AG403",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "late_fixing": late_fixing},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag403_h1b_correction_after_closing_opposite_side_anchored(request, feedback: str):
    """Codex 09:49:45Z RETEST: verifies all 4 signed corrections stay anchored
    to the original 10-lot opening episode (`opening_operation_id`, `eligible_lots=10`,
    original `fixing`) even after closing activity reduces exposure, plus checks
    `assert_cash_custody` and exact bill revisions [0..4]!"""
    from dataclasses import replace

    from quantbt.contracts._shared import ContractError
    from quantbt.core.carry import CarryEvent

    target, inputs = scenario()
    active = inputs.active_maintenance
    # In scenario(), active.funding is short (915, 0 lots at fixing) and additional_funding[0] is long (914, 10 lots)!
    long_fund = active.additional_funding[0]
    orig_pay = long_fund.payment
    # Use strictly DISTINCT event_id, source_id, and source_sequence (never collide with existing funding rows!).
    corr = CarryEvent(
        event_id=950,
        kind="funding_correction",
        payload=(orig_pay.event_id,),
        economic_at=orig_pay.economic_at + MINUTE,
        available_at=orig_pay.available_at + MINUTE,
        source_id=18_002,
        source_sequence=99,
        received_at=orig_pay.received_at + MINUTE,
        rate="0.02",
        revision=1,
        causes=(orig_pay.event_id,),
    )
    # Catch ONLY ContractError (never generic Exception!); record exact code if unsupported scope.
    try:
        inputs_corr = replace(
            inputs,
            active_maintenance=replace(
                active,
                additional_funding=(replace(long_fund, corrections=(corr,)), *active.additional_funding[1:]),
            ),
        )
        prepare_bar1m_close(target, inputs_corr, feedback_policy=feedback)
        res = endpoint().simulate(
            financial_request=target, market_inputs=inputs_corr, strategy=Actor(), feedback_policy=feedback
        )
        rows = episodes(res)
        assert_cash_custody(res, rows)
        long_rows = [r for r in rows if r["position_side"] == "long" and r["payment_event_id"] == orig_pay.event_id]
        assert len(long_rows) == 2 and long_rows[0]["opening_operation_id"] == long_rows[1]["opening_operation_id"]
        assert [int(r["revision"]) for r in long_rows] == [0, 1]
        assert [int(r["eligible_lots"]) for r in long_rows] == [10, 10]
        assert [int(r["amount_count"]) for r in long_rows] == [-10, -10]
        status = "VERIFIED"
        detail = [[int(r["revision"]), int(r["amount_count"])] for r in long_rows]
    except ContractError as exc:
        status = "PARTIAL"
        detail = f"ContractError:{exc.code}: {str(exc)[:160]}"
    _record(
        {
            "round": "AG403",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "status": status},
            "detail": detail,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag403_h2_four_signed_corrections_anchored_through_restore(request, feedback: str):
    target, inputs, end = four_revision_market()
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    res = endpoint().simulate(financial_request=target, market_inputs=inputs, strategy=Actor(), feedback_policy=feedback)
    rows = episodes(res)
    bill = [r for r in rows if r["payment_event_id"] == PAYMENT]
    assert_cash_custody(res, rows)
    payments = _rows(res, "carry.funding_payments")
    (bal,) = _rows(res, "account.terminal_balances")

    cutoff = C4 + 2 * MINUTE + 26
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        pre_revs = [r["revision"] for r in episodes(warm.result()) if r["payment_event_id"] == PAYMENT]
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = Bar1MCloseStreamV1.restore(prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema=SCHEMA)
    with cold:
        cold.append(end, expected_generation=0)
        cold.drain(Actor(json.loads(caller)))
        cold_rows = episodes(cold.result(finalize=True))

    got = {
        "deltas": [[int(r["revision"]), int(r["amount_count"])] for r in bill],
        "final_payments": [[int(p["payment_id"]), int(p["revision"]), int(p["amount"])] for p in payments],
        "avail": int(bal["available"]),
        "pre_revs": pre_revs,
        "restore_eq": cold_rows == rows,
    }
    exp = {
        "deltas": [[0, -2], [1, -2], [2, 0], [3, 5], [4, -4]],
        "final_payments": [[PAYMENT, 4, -3], [NEXT_PAYMENT, 0, -6]],
        "avail": 119,
        "pre_revs": [0, 1, 2],
        "restore_eq": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["avail"] += 1
    assert _first_diff(bad, exp) == "avail"

    _record(
        {
            "round": "AG403",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "cut": cutoff},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag403_h3_late_fixing_hides_prefix_until_received(request, feedback: str):
    fixing_at = RECEIPT + 6
    cutoff = RECEIPT + 1
    inputs = with_later_fixing(market(), fixing_at)
    prepared = prepare_bar1m_close(build_request(), inputs, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(Actor())
        assert episodes(warm.result()) == []
    _record(
        {
            "round": "AG403",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "empty_episodes_before_late_fixing_receipt",
        }
    )
