"""AG445. Split maintenance depth over two minutes around a placement.
Check ledger and receipt ordering, record callback history and compare restored postings."""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MExecutableQuoteV1
from quantbt.core.order_maintenance import maintenance_check
from tests.q12116 import test_oma_bar1m_active_maintenance as m
from tests.q12116.test_bar1m_later_placement import at_cursor
from tests.q12116.test_bar1m_pooled_composition import cold_result

SEED = 20261445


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


def _split_inputs(split: str):
    if split == "all_2_retry":
        return m.repeated_inputs(minute_offset=0, depth=2, future_mark="65")
    # Split total retry depth=2 into 1 lot at retry (min 0) + 1 lot at minute +1 (mandate 302)
    base = m.repeated_inputs(minute_offset=0, depth=1, future_mark="65")
    active = base.active_maintenance
    q2_at = m.QUOTE_AT + m.MINUTE
    q2 = m._quote(3, q2_at, -1, 1, 67)
    q2 = replace(q2, available_at=q2_at + 2, received_at=q2_at + 3, maximum_age_ns=2 * m.SECOND)
    q2_wrap = Bar1MExecutableQuoteV1(event=q2, known_at=q2_at + 1, source_record_id="quote-3-at-67")
    retry2 = maintenance_check(
        event_id=m.RETRY_MANDATE + 1,
        source_id=active.maintenance.source_id,
        source_sequence=2,
        at=q2_at + m.SECOND,
        account=0, symbol=0, order_id=302, task_id=302, command_id=302,
        maximum_lots=10, limit_ticks=67,
        causes=(m.MARK_ID + 1, m.FX_ID + 1, q2.event_id),
    )
    return replace(
        base,
        active_maintenance=replace(
            active,
            additional_checks=(*active.additional_checks, retry2),
            executable_quotes=(*active.executable_quotes, q2_wrap),
        ),
    )


def _trace_actor(at: int):
    class TraceActor(m.RiskActor):
        def __init__(self, views=None):
            super().__init__()
            self.views = [] if views is None else views
            self.cb_trace = []

        def on_order_event(self, context):
            pos = context.known_position_count(0, 0) or 0
            cash = sum(context.known_balance_count(0, 1, b) or 0 for b in range(3))
            obs = context.observations
            fresh = [
                int(ids[0])
                for ids, code in zip(
                    obs.received_report_ids.reshape(-1, 6),
                    obs.received_report_codes.reshape(-1, 2),
                    strict=True,
                )
                if int(code[0]) == 3 and int(ids[0]) not in self.seen
            ]
            self.cb_trace.append([int(context.received_at), int(pos), int(cash), fresh])
            self.views.append([context.received_at, context.known_position_count(0, 0)])
            if context.received_at == at:
                context.submit(m.place(30, 0, price=59, lots=1).command)
            else:
                super().on_order_event(context)

    return TraceActor


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta", [10 * m.SECOND - 1, 10 * m.SECOND, 10 * m.SECOND + 1], ids=["m1ns", "eq0ns", "p1ns"])
@pytest.mark.parametrize("split", ["all_2_retry", "split_1_1"])
@pytest.mark.parametrize("cut", [m.C3 - 1, m.PRE_RECEIPT], ids=["pre_c3", "pre_receipt"])
def test_ag445_h1_retry_1ns_shift_and_depth_split(
    request, feedback: str, delta: int, split: str, cut: int
):
    at = m.MANDATE_AT + delta
    base_req = m.active_request()
    orders = replace(base_req.financial.order_bundle, decision_times=(at, m.PRE_RECEIPT))
    req = replace(base_req, financial=replace(base_req.financial, order_bundle=orders))
    actor_type = _trace_actor(at)
    inputs = _split_inputs(split)

    prepared = m.prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    actor_warm = actor_type()
    out = m.endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor_warm, feedback_policy=feedback
    )
    cold = cold_result(prepared, actor_type, cut, m.END)
    assert m.reports(out) == m.reports(cold)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert m._rows(out, page) == m._rows(cold, page)

    if split == "all_2_retry":
        exp_fills = [[100, 100, 10], [300, 66, 4], [301, 67, 2]]
        exp_fees = [2, 2, 2]
    else:
        exp_fills = [[100, 100, 10], [300, 66, 4], [301, 67, 1], [302, 67, 1]]
        exp_fees = [2, 2, 2, 2]
    exp_pnl = -34 * 4 - 33 * 2
    exp_avail = 300 + exp_pnl - sum(exp_fees)

    reply, = [r for r in m.reports(out) if r["order_id"] == 30]
    first_red = m.fills(out)[1]
    pos, = m._rows(out, "account.terminal_positions")
    cash, = [r for r in m._rows(out, "account.terminal_balances") if r["currency"] == 1]

    got = {
        "fills": [[int(r["order_id"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"])] for r in m.fills(out)],
        "fees": [int(r["count"]) for r in m._rows(out, "account.fees")],
        "pos": [int(pos["lots"]), int(pos["realized_native_count"])],
        "cash": [int(cash["available"]), int(cash["reserved"])],
        "reply_status": [int(reply["report_kind"]), int(reply["working_count"])],
        "reply_clock": list(m._clock(reply)),
        "first_before_reply": bool(first_red["report_id"] < reply["report_id"]),
    }
    exp = {
        "fills": exp_fills,
        "fees": exp_fees,
        "pos": [4, exp_pnl],
        "cash": [exp_avail, 0],
        "reply_status": [2, 0],
        "reply_clock": [m.C3, m.C3, m.RECEIPT],
        "first_before_reply": True,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG445", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"feedback": feedback, "delta": delta, "split": split, "cut": cut},
        "callbacks": actor_warm.cb_trace,
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_ag445_h2_reg_mandate_at_1ns_baseline(request, feedback: str, delta: int):
    req, actor_type = at_cursor(delta)
    inputs = m.repeated_inputs(minute_offset=0, future_mark="65")
    out = m.endpoint().simulate(
        financial_request=req, market_inputs=inputs, strategy=actor_type(), feedback_policy=feedback
    )
    assert [(r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in m.fills(out)] == [
        (100, 100, 10), (300, 66, 4), (301, 67, 2),
    ]
    reply, = [r for r in m.reports(out) if r["order_id"] == 30]
    first = m.fills(out)[1]
    assert (first["report_id"] < reply["report_id"]) == (delta > 0)
    _record({
        "round": "AG445", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"feedback": feedback, "delta": delta},
    })


@pytest.mark.parametrize("guard", ["unbound_quote", "bogus_cause_id"])
def test_ag445_h3_agenda_disallowed_guards(request, guard: str):
    req, _ = at_cursor(0)
    inputs = m.repeated_inputs(minute_offset=0, depth=2, future_mark="65")
    active = inputs.active_maintenance
    (retry,) = active.additional_checks
    if guard == "unbound_quote":
        # Remove quote cause from retry check so executable_quote is unbound -> BAR1M_RISK_CAUSAL_ORDER!
        bad_retry = replace(retry, causes=retry.causes[:-1])
    else:
        # Reference nonexistent cause ID 999999 -> BAR1M_RISK_CAUSAL_ORDER!
        bad_retry = replace(retry, causes=(*retry.causes, 999_999))
    bad_inputs = replace(inputs, active_maintenance=replace(active, additional_checks=(bad_retry,)))
    with pytest.raises(ContractError, match="BAR1M_RISK_CAUSAL_ORDER") as exc_info:
        m.prepare_bar1m_close(req, bad_inputs, feedback_policy=m.FEEDBACK_POLICIES[0])
    assert exc_info.value.code == "BAR1M_RISK_CAUSAL_ORDER"
    _record({
        "round": "AG445", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"guard": guard},
        "rejected_layer": f"ContractError:{exc_info.value.code}",
    })
