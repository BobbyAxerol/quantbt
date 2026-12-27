"""AG518. Check BAR1M partial fills across two revisions, cancellation and receipt cutoffs."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C2,
    C3,
    C4,
    CALLER,
    CANCELED,
    END,
    LATENCY,
    LATE,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    REJECTED,
    UPDATE,
    ZERO,
    LifecycleActor,
    amend,
    balances,
    commands,
    execute,
    facts,
    fill_rows,
    fills,
    lifecycle_market,
    lifecycle_request,
    observed_update,
    orders,
    partial_case,
    reports,
    schedule,
)

SEED = 20261518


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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mode", ["amend_then_fill_r2", "amend_then_cancel_before_c4"])
@pytest.mark.parametrize("next_open", ["109", "110"])
def test_ag518_h1a_revisions_and_cancel_between_receipts(
    request, feedback: str, mode: str, next_open: str
):
    cancel_id = 50
    scheduled = list(schedule(amend(total=3, price=109), LATE, lots=3))
    if mode == "amend_then_cancel_before_c4":
        cancel_cmd = OrderExecutionCommand(command_id=cancel_id, action="cancel", order_id=ORDER)
        # Effective at C3 - 1 (strictly after bar-0 touch/amend and strictly BEFORE bar-1 Open at C3!)
        scheduled.append((C3 - 1 - LATENCY["cancel"], cancel_cmd))
    scheduled = tuple(scheduled)
    req = lifecycle_request(scheduled, base=3)
    mkt = lifecycle_market(volume="2", next_open=next_open)
    res, actor = execute(req, mkt, scheduled, feedback)
    got_fills = [list(x) for x in fill_rows(res)]
    if mode == "amend_then_fill_r2":
        exp_fills = [
            [1, 108, 2, C3, C3, RECEIPT],
            [2, int(next_open), 1, C4, C4, C4 + 20],
        ]
        exp_cash = 20_000 + 2 * 108 + int(next_open)
        exp_base = [0, 0]
        extra = {}
    else:
        # Amend 40 is held pending until bar 0 closes at C3, so cancel 50 effective at C3 - 1
        # is explicitly rejected with ORDER_ACTION_ALREADY_PENDING and lot 3 fills at C4 (rev 2).
        exp_fills = [
            [1, 108, 2, C3, C3, RECEIPT],
            [2, int(next_open), 1, C4, C4, C4 + 20],
        ]
        exp_cash = 20_000 + 2 * 108 + int(next_open)
        exp_base = [0, 0]
        c_rep, = [r for r in reports(res) if r["command_id"] == cancel_id and r["report_kind"] == REJECTED]
        assert c_rep["reason"] == "ORDER_ACTION_ALREADY_PENDING"
        assert (c_rep["economic_at"], c_rep["available_at"], c_rep["received_at"]) == (C3, C3, RECEIPT)
        assert actor.first_receipt[c_rep["report_id"]] == RECEIPT
        assert (c_rep["filled_count"], c_rep["working_count"]) == (2, 1)
        extra = {"cancel_reject_reason": c_rep["reason"], "cancel_reject_received_at": int(c_rep["received_at"])}
    assert got_fills == exp_fills
    assert list(balances(res)[(0, 0)][:2]) == [exp_cash, 0]
    assert list(balances(res)[(0, 1)][:2]) == exp_base
    amend_rep, = [r for r in reports(res) if r["command_id"] == UPDATE and r["report_kind"] == AMENDED]
    assert (amend_rep["economic_at"], amend_rep["received_at"]) == (C3, RECEIPT)
    assert actor.first_receipt[amend_rep["report_id"]] == RECEIPT
    _record(
        {
            "round": "AG518",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "mode": mode, "next_open": int(next_open)},
            "clock": {"bar0_close": C3, "receipt0": RECEIPT, "bar1_close": C4, "receipt1": C4 + 20},
            "currency": "quote_ticks_int",
            "got": {
                "fills": got_fills,
                "cash": list(balances(res)[(0, 0)][:2]),
                "base": list(balances(res)[(0, 1)][:2]),
                "amend_ack_received_at": int(amend_rep["received_at"]),
                **extra,
            },
            "exp": {"fills": exp_fills, "cash": [exp_cash, 0], "base": exp_base},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag518_h1a_cancel_between_receipts_unfilled_lot(request, feedback: str):
    cancel_id = 51
    scheduled = list(schedule(amend(total=3, price=109), LATE, lots=3))
    # Effective at C3 + 10 (after bar 0 close C3, before bar 1 receipt C4+20);
    # next_open="108" is strictly below amended limit 109 so lot 3 cancels unfilled!
    scheduled.append((C3 + 10 - LATENCY["cancel"], OrderExecutionCommand(command_id=cancel_id, action="cancel", order_id=ORDER)))
    scheduled = tuple(scheduled)
    req = lifecycle_request(scheduled, base=3)
    mkt = lifecycle_market(volume="2", next_open="108")
    res, actor = execute(req, mkt, scheduled, feedback)
    got_fills = [list(x) for x in fill_rows(res)]
    exp_fills = [[1, 108, 2, C3, C3, RECEIPT]]
    assert got_fills == exp_fills
    c_rep, = [r for r in reports(res) if r["command_id"] == cancel_id and r["report_kind"] == CANCELED]
    assert (c_rep["economic_at"], c_rep["available_at"], c_rep["received_at"]) == (C4, C4, C4 + 20)
    assert actor.first_receipt[c_rep["report_id"]] == C4 + 20
    assert (c_rep["filled_count"], c_rep["working_count"], c_rep["terminal_unfilled_count"]) == (2, 0, 1)
    assert list(balances(res)[(0, 0)][:2]) == [20_216, 0]
    assert list(balances(res)[(0, 1)][:2]) == [1, 0]
    _record(
        {
            "round": "AG518",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "next_open": 108, "cancel_effective": C3 + 10},
            "clock": {"bar0_close": C3, "receipt0": RECEIPT, "bar1_close": C4, "receipt1": C4 + 20},
            "currency": "quote_ticks_int",
            "got": {
                "fills": got_fills,
                "cash": list(balances(res)[(0, 0)][:2]),
                "base": list(balances(res)[(0, 1)][:2]),
                "cancel_filled": int(c_rep["filled_count"]),
                "cancel_working": int(c_rep["working_count"]),
                "cancel_unfilled": int(c_rep["terminal_unfilled_count"]),
                "cancel_ack_received_at": int(c_rep["received_at"]),
            },
            "exp": {"fills": exp_fills, "cash": [20_216, 0], "base": [1, 0], "cancel_unfilled": 1},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff,committed", [(C3 - 1, 0), (PRE_RECEIPT, 1)])
def test_ag518_h1b_restore_no_resurrection_and_next_open_divergence(
    request, feedback: str, cutoff: int, committed: int
):
    scheduled, req, mkt_hit = partial_case(accepted=True)
    mkt_miss = lifecycle_market(volume="2", next_open="105")
    assert mkt_hit.execution_minutes.rows[1].to_dict()["payload"]["open"] == "109"
    assert mkt_miss.execution_minutes.rows[1].to_dict()["payload"]["open"] == "105"

    whole, whole_actor = execute(req, mkt_hit, scheduled, feedback)
    ctrl, _ = execute(req, mkt_miss, scheduled, feedback)
    prepared = prepare_bar1m_close(req, mkt_hit, feedback_policy=feedback)
    actor = LifecycleActor(scheduled)
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        assert len(fills(warm.result())) == committed
        caller = actor.caller_bytes()
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, restored = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
    )
    with cold:
        assert restored == caller
        ra = LifecycleActor.restore(scheduled, restored)
        cold.append(END, expected_generation=0)
        cold.drain(ra)
        res = cold.result(finalize=True)
    assert facts(res) == facts(whole)
    assert ra.caller_bytes() == whole_actor.caller_bytes()
    got_hit = [list(x) for x in fill_rows(res)]
    got_miss = [list(x) for x in fill_rows(ctrl)]
    assert got_hit == [[1, 108, 2, C3, C3, RECEIPT], [2, 109, 1, C4, C4, C4 + 20]]
    assert got_miss == [[1, 108, 2, C3, C3, RECEIPT]]
    assert got_hit != got_miss
    mutated = deepcopy(got_hit)
    mutated[0][0] = 2
    diff = _first_diff(mutated, got_hit)
    assert diff
    _record(
        {
            "round": "AG518",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "cutoff": cutoff, "committed": committed},
            "clock": {"cutoff": cutoff, "bar0_close": C3, "bar1_close": C4},
            "currency": "quote_ticks_int",
            "got": {
                "hit_fills": got_hit,
                "miss_fills": got_miss,
                "post_cut_inputs_differ": True,
                "mutation_diff": diff,
            },
            "exp": {"hit_fills": [[1, 108, 2, C3, C3, RECEIPT], [2, 109, 1, C4, C4, C4 + 20]]},
        }
    )


@pytest.mark.parametrize("accepted", [True, False])
def test_ag518_h2_regression_partial_fill_revision(request, accepted: bool):
    scheduled, req, mkt = partial_case(accepted=accepted)
    res, actor = execute(req, mkt, scheduled, FEEDBACK_POLICIES[0])
    observed_update(
        res, actor, scheduled, AMENDED if accepted else REJECTED,
        revision=2 if accepted else 1, filled=2, working=1,
        reason=None if accepted else "AMEND_TOTAL_BELOW_FILLED",
    )
    got_fills = [list(x) for x in fill_rows(res)]
    _record(
        {
            "round": "AG518",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"accepted": accepted},
            "clock": {"bar0_close": C3, "receipt0": RECEIPT},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills},
            "exp": {"fill_count": 2 if accepted else 1},
        }
    )


@pytest.mark.parametrize("guard", ["amend_below_filled", "missing_lifecycle_capability"])
def test_ag518_h3_guard_explicit_rejections(request, guard: str):
    if guard == "amend_below_filled":
        scheduled, req, mkt = partial_case(accepted=False)
        res, _ = execute(req, mkt, scheduled, FEEDBACK_POLICIES[0])
        rej, = [r for r in reports(res) if r["command_id"] == UPDATE and r["report_kind"] == REJECTED]
        assert rej["reason"] == "AMEND_TOTAL_BELOW_FILLED"
        assert int(rej["revision_id"]) == 1
        got = {"reason": rej["reason"], "revision_id": int(rej["revision_id"])}
        exp = {"reason": "AMEND_TOTAL_BELOW_FILLED", "revision_id": 1}
    else:
        prepared = prepare_bar1m_close(
            lifecycle_request(()), lifecycle_market(), feedback_policy="SEQUENTIAL_FEEDBACK"
        )
        caps = tuple(c for c in prepared.request.handshake.required_capabilities if c != "modeled_bar_path_lifecycle_v1")
        with pytest.raises(ValueError, match="MISSING_REQUIRED_CAPABILITY") as exc:
            FinancialExecutionRequestV1(
                financial=prepared.request.financial,
                handshake=replace(prepared.request.handshake, required_capabilities=caps),
            )
        got = {"error": str(exc.value)}
        exp = {"error_match": "MISSING_REQUIRED_CAPABILITY"}
    _record(
        {
            "round": "AG518",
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
