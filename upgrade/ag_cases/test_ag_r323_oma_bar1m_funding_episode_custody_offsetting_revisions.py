"""AG323 independent audit: OMA BAR1M funding episode custody — offsetting
corrections (`-0.001` credit then `+0.003` debit returning to net bill) anchored
to the ORIGINAL episode across multiple checkpoints and cold restore, checking
episode attribution, cash custody, and receipt frontier parity.

Hypotheses:
  - H1 [ENGINE] (new, 12 cases): feedback in FEEDBACK_POLICIES,
    cut_stage in (1, 2, 3) (between revisions 0->1, 1->2, 2->3),
    swap_sign in (False, True) (reversing rev 2/3 correction sign pairs).
    Verifies every episode stays bound to original `opening_operation_id`,
    `fixing`, exact net payment, terminal balance, cash custody, and cold restore.
  - H2 [ENGINE] (regression, 4 cases): late fixing holds reports (2 feedbacks)
    + same-seal actual episode at fixing (2 feedbacks, opens-first).
  - H3 [GUARD] (new, 1 case): corrupted Bar1MCloseCheckpointV1 SHA-256 rejected.

Seed: 20261323.
Route: native Q121 Bar1MCloseStreamV1 funding episodes (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.contracts.test_oma_minute_resolution import MINUTE
from tests.q12116.test_oma_bar1m_funding_episode_custody import (
    Actor,
    C4,
    CORRECTION,
    END,
    ENTRY,
    NEXT_PAYMENT,
    PAYMENT,
    RECEIPT,
    SCHEMA,
    assert_cash_custody,
    endpoint,
    episodes,
    execute,
    four_revision_market,
    market,
    opening_operation,
    request,
    with_later_fixing,
)
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261323


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("revisions", "deltas", "final_payment", "final_balance"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cut_stage", [1, 2, 3])
@pytest.mark.parametrize("swap_sign", [False, True])
def test_ag323_h1_offsetting_corrections_anchored_to_original_episode(
    request, feedback: str, cut_stage: int, swap_sign: bool
):
    target, inputs, end = four_revision_market()
    if swap_sign:
        # Swap rev 2 and rev 3 rates so intermediate episode swings debit->credit->debit
        # while final net payment stays identical (-3)!
        active = inputs.active_maintenance
        corrs = list(active.funding.corrections)
        # Base rev 0: rate=0.002 (-2), rev 1: 0.004 (-2), rev 2: 0.004 (0), rev 3: -0.001 (+5), rev 4: 0.003 (-4)
        # Swapped: rev 2 -> +0.006 (-2 delta), rev 3 -> -0.001 (+7 delta), rev 4 -> 0.003 (-4 delta) => net still -3!
        corrs[1] = replace(corrs[1], rate="0.006")
        corrs[2] = replace(corrs[2], rate="-0.001")
        inputs = replace(
            inputs,
            active_maintenance=replace(
                active, funding=replace(active.funding, corrections=tuple(corrs))
            ),
        )
        exp_deltas = [-2, -2, -2, 7, -4]
    else:
        exp_deltas = [-2, -2, 0, 5, -4]

    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    result = endpoint().simulate(
        financial_request=target, market_inputs=inputs, strategy=Actor(), feedback_policy=feedback
    )
    rows = episodes(result)
    bill = [r for r in rows if r["payment_event_id"] == PAYMENT]
    opening = opening_operation(result, ENTRY)
    assert all(r["opening_operation_id"] == opening for r in bill)
    assert_cash_custody(result, rows)

    payments = _rows(result, "carry.funding_payments")
    final_pay = next(p["amount"] for p in payments if p["payment_id"] == PAYMENT)
    balance, = _rows(result, "account.terminal_balances")

    cutoff = C4 + (cut_stage - 1) * MINUTE + 26
    expected_prefix = [r for r in rows if r["settlement"]["received_at"] <= cutoff]
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert episodes(warm.result()) == expected_prefix
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
        warm.append(end, expected_generation=0)
        warm.drain(actor)
        assert episodes(warm.result(finalize=True)) == rows

    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema=SCHEMA
    )
    with cold:
        assert episodes(cold.result()) == expected_prefix
        cold.append(end, expected_generation=0)
        cold.drain(Actor(json.loads(caller)))
        assert episodes(cold.result(finalize=True)) == rows

    got = {
        "revisions": [int(r["revision"]) for r in bill],
        "deltas": [int(r["amount_count"]) for r in bill],
        "final_payment": int(final_pay),
        "final_balance": int(balance["available"]),
    }
    exp = {
        "revisions": [0, 1, 2, 3, 4],
        "deltas": exp_deltas,
        "final_payment": -3,
        "final_balance": 119,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["final_payment"] += 1
    assert _first_diff(bad, exp) == "final_payment"

    _record(
        {
            "round": "AG323",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "cut_stage": cut_stage, "swap_sign": swap_sign},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("late", [False, True])
def test_ag323_h2_reg_episode_fixing_receipt(request, feedback: str, late: bool):
    if late:
        fixing_at = RECEIPT + 6
        inputs = with_later_fixing(market(), fixing_at)
        result, _ = execute(inputs, feedback)
        funded, = episodes(result)
        assert funded["fixing"]["source_received_at"] == fixing_at
        assert_cash_custody(result, [funded])
    else:
        result, _ = execute(market(entry_after_entitlement=False), feedback)
        funded, = episodes(result)
        assert (funded["eligible_lots"], funded["amount_count"]) == (10, -2)
        assert_cash_custody(result, [funded])
    _record(
        {
            "round": "AG323",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "late": late},
        }
    )


def test_ag323_h3_corrupted_checkpoint_sha_rejected(request):
    target, inputs, _ = four_revision_market()
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=FEEDBACK_POLICIES[0])
    with Bar1MCloseStreamV1(prepared, horizon=C4 + 26) as warm:
        actor = Actor()
        warm.drain(actor)
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
    pkt = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    with pytest.raises(ValueError, match="sha256|checksum|digest|mismatch"):
        Bar1MCloseStreamV1.restore(
            prepared, pkt, expected_sha256="c" * 64, caller_schema=SCHEMA
        )
    _record(
        {
            "round": "AG323",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "expected": "ValueError",
        }
    )
