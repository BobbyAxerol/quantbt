"""AG351 independent audit: Protection maintenance race — GTC cancel/amend
competes with an empty first maintenance mandate (`depth=0`, zero quote causes)
followed by a genuine retry IOC (`RETRY_MANDATE=601`, `RETRY=301`,
`quote_at = QUOTE_AT + 10*SECOND`, `limit_ticks=67`) across `offset in (-1, 0,
1)`, `retry_depth in (0, 2, 4)`, BOTH `FEEDBACK_POLICIES`, and independent cold
restore via `Bar1MCloseStreamV1.restore` at `cut in (C3 - 1, PRE_RECEIPT)`.
Verifies `NO_TRADABLE_REMAINDER` on first mandate, retry IOC outcome
(`NO_TRADABLE_REMAINDER` vs `IMMEDIATE_REMAINDER_CANCELED`), exact terminal
cash/reserved/pos/realized, `forced` cancel count, `report_id` ordering,
`ORDER_ALREADY_TERMINAL` on late amend, warm/cold `facts`/`reports`/`caller`
parity, changed/frozen request fields, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (72 cases): feedback in FEEDBACK_POLICIES, action in ("amend", "cancel"),
    offset in (-1, 0, 1), retry_depth in (0, 2, 4), cut in (C3 - 1, PRE_RECEIPT).
    Zero overlap with `test_maintenance_and_gtc_edit` (uses genuine retry via empty first mandate + fresh IOC).
  - H2 [regression, ENGINE] (4 cases): `test_maintenance_and_gtc_edit` subset
    (feedback in FEEDBACK_POLICIES, action in ("amend", "cancel"), offset=0, depth=4, cut=PRE_RECEIPT).
  - H3 [new, GUARD] (2 cases): late amend (`offset=1, action="amend", depth=4`)
    yields `"ORDER_ALREADY_TERMINAL"` (feedback in FEEDBACK_POLICIES).

Seed: 20261351.
Route: oma_bar1m_active_maintenance + Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts.bar1m import Bar1MExecutableQuoteV1
from quantbt.core.order_maintenance import maintenance_check
from tests.q12116 import test_oma_bar1m_active_maintenance as m
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_protection_maintenance_race import scenario

SEED = 20261351


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _retry_after_empty_inputs(retry_depth: int):
    inputs = m.maintenance_inputs(depth=0, future_mark="65", future_high="120")
    active = inputs.active_maintenance
    quote_at = m.QUOTE_AT + 10 * m.SECOND
    quotes = active.executable_quotes
    causes = (m.MARK_ID, m.FX_ID)
    if retry_depth:
        quote = _quote(2, quote_at, -1, retry_depth, 67)
        quote = replace(quote, available_at=quote_at + 2, received_at=quote_at + 3, maximum_age_ns=2 * m.SECOND)
        causes += (quote.event_id,)
        quotes += (Bar1MExecutableQuoteV1(event=quote, known_at=quote_at + 1, source_record_id=f"quote-{retry_depth}-at-67"),)
    retry = maintenance_check(
        event_id=m.RETRY_MANDATE, source_id=active.maintenance.source_id, source_sequence=1,
        at=quote_at + m.SECOND, account=0, symbol=0, order_id=m.RETRY, task_id=m.RETRY, command_id=m.RETRY,
        maximum_lots=10, limit_ticks=67, causes=causes,
    )
    return replace(inputs, active_maintenance=replace(active, additional_checks=(retry,), executable_quotes=quotes))


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("action", ["amend", "cancel"])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("retry_depth", [0, 2, 4])
@pytest.mark.parametrize("cut", [m.C3 - 1, m.PRE_RECEIPT])
def test_ag351_h1_maintenance_race_zero_depth_and_restore(
    request, feedback: str, action: str, offset: int, retry_depth: int, cut: int
):
    req, actor_type = scenario(action, offset)
    inputs = _retry_after_empty_inputs(retry_depth)
    expected_latency = m.MANDATE_AT - m.CANCEL_AT + offset
    assert req.financial.order_bundle.profile.cancel_latency_ns == expected_latency
    assert req.financial.order_bundle.profile.amend_latency_ns == expected_latency
    assert inputs.active_maintenance.maintenance.event_id == m.MANDATE_ID
    assert len(inputs.active_maintenance.maintenance.causes) == 2
    assert inputs.active_maintenance.additional_checks[0].event_id == m.RETRY_MANDATE
    assert sum(q.event.lots for q in inputs.active_maintenance.executable_quotes) == retry_depth

    actor = actor_type()
    out = m.endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback
    )
    first_mandate_reports = [r for r in m.reports(out) if r["order_id"] == m.REDUCTION]
    retry_reports = [r for r in m.reports(out) if r["order_id"] == m.RETRY]
    assert any(r["reason"] == "NO_TRADABLE_REMAINDER" for r in first_mandate_reports)
    exp_retry_reason = "NO_TRADABLE_REMAINDER" if retry_depth == 0 else "IMMEDIATE_REMAINDER_CANCELED"
    assert retry_reports[-1]["reason"] == exp_retry_reason
    assert retry_reports[-1]["fill_delta_lots"] == retry_depth

    cash, = [r for r in m._rows(out, "account.terminal_balances") if r["currency"] == 1]
    pos, = m._rows(out, "account.terminal_positions")
    exp_cash = (298 - (33 * retry_depth + 2)) if retry_depth else 298
    exp_pos = 10 - retry_depth
    exp_realized = -33 * retry_depth

    ordinary = [r for r in m.reports(out) if r["order_id"] == m.ORDINARY]
    reply, = [r for r in ordinary if r["command_id"] == m.CANCEL]
    forced = [r for r in ordinary if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]

    exp_forced = int(action == "amend" or offset > 0)
    exp_kind = 7 if action == "cancel" else 2
    if action == "amend":
        exp_reason = (
            "ORDER_ALREADY_TERMINAL"
            if offset > 0
            else "pending SELL risk repricing requires deficit-free baselines"
        )
    else:
        exp_reason = None
    exp_after = bool(offset > 0) if exp_forced else None

    prepared = m.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    warm_actor = actor_type()
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(warm_actor)
        assert not warm_actor.fill_views
        cp = warm.checkpoint(caller_schema=m.CALLER, caller_state=warm_actor.caller())
    packet = m.Bar1MCloseCheckpointV1.from_manifest(cp.manifest(), cp.packet)
    cold, caller = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        restored = actor_type.restore(caller)
        cold.append(m.END, expected_generation=0)
        cold.drain(restored)
        result = cold.result(finalize=True)
        assert m.facts(result) == m.facts(out)
        assert m.reports(result) == m.reports(out)
        assert restored.caller() == actor.caller()

    got = {
        "forced_count": len(forced),
        "reply_kind": int(reply["report_kind"]),
        "reply_reason": reply["reason"],
        "reply_after_forced": bool(reply["report_id"] > forced[0]["report_id"]) if forced else None,
        "retry_reason": retry_reports[-1]["reason"],
        "retry_fill_lots": int(retry_reports[-1]["fill_delta_lots"]),
        "cash": int(cash["available"]),
        "cash_reserved": int(cash["reserved"]),
        "pos": int(pos["lots"]),
        "realized": int(pos["realized_native_count"]),
    }
    exp = {
        "forced_count": exp_forced,
        "reply_kind": exp_kind,
        "reply_reason": exp_reason,
        "reply_after_forced": exp_after,
        "retry_reason": exp_retry_reason,
        "retry_fill_lots": retry_depth,
        "cash": exp_cash,
        "cash_reserved": 0,
        "pos": exp_pos,
        "realized": exp_realized,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["forced_count"] += 1
    assert _first_diff(bad, exp) == "forced_count"

    _record(
        {
            "round": "AG351",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback,
                "action": action,
                "offset": offset,
                "retry_depth": retry_depth,
                "cut": cut,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("action", ["amend", "cancel"])
def test_ag351_h2_reg_maintenance_tie_depth4(request, feedback: str, action: str):
    req, actor_type = scenario(action, 0)
    inputs = m.maintenance_inputs(depth=4)
    actor = actor_type()
    out = m.endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor, feedback_policy=feedback
    )
    m.assert_literal_reduction(out, actor, feedback, depth=4)
    _record(
        {
            "round": "AG351",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "action": action},
        }
    )


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
def test_ag351_h3_late_amend_reports_already_terminal(request, feedback: str):
    req, actor_type = scenario("amend", 1)
    inputs = m.maintenance_inputs(depth=4)
    out = m.endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor_type(), feedback_policy=feedback
    )
    ordinary = [r for r in m.reports(out) if r["order_id"] == m.ORDINARY]
    reply, = [r for r in ordinary if r["command_id"] == m.CANCEL]
    assert reply["reason"] == "ORDER_ALREADY_TERMINAL"
    assert reply["working_count"] == 0
    _record(
        {
            "round": "AG351",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )
