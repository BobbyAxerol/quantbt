"""AG354 independent audit: OMA BAR1M funding episode custody — fixing arrives
after fill (`fixing_delay in (3, 7)` past `RECEIPT`), with independent payment
report receipt (`pay_offset in (-1, 5, 9)` past `RECEIPT`), verifying BOTH fill
clocks, `episodes`, `assert_cash_custody`, and cold restore at `cut_offset in
(1, 2)` across BOTH `FEEDBACK_POLICIES`. Also distinguishes signed correction
receipt independently from source fixing receipt (`fix_extra in (0, 5)`,
`corr_extra in (0, 20)`) through cold restore at `C4 + 26`.

Hypotheses:
  - H1a [new, ENGINE] (24 cases): feedback in FEEDBACK_POLICIES, fixing_delay in (3, 7),
    pay_offset in (-1, 5, 9), cut_offset in (1, 2).
  - H1b [new, ENGINE] (8 cases): feedback in FEEDBACK_POLICIES, fix_extra in (0, 5),
    corr_extra in (0, 20) — proves correction receipt is independent of source fixing receipt.
  - H2 [regression, ENGINE] (4 cases): `test_same_seal_funding_uses_the_actual_episode_at_fixing`
    (feedback in FEEDBACK_POLICIES, entry_after_entitlement in (False, True)).
  - H3 [new, GUARD] (2 cases): `test_original_episode_holds_signed_correction_until_receipt_through_restore`
    (feedback in FEEDBACK_POLICIES).

Seed: 20261354.
Route: oma_bar1m_intraminute_funding + Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import ACTIVE_MAINTENANCE_CONTRACT, prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_oma_bar1m_active_maintenance import C3, END, ENTRY, RECEIPT, REDUCTION
from tests.q12116.test_oma_bar1m_funding_episode_custody import (
    assert_cash_custody,
    episodes,
    opening_operation,
    with_later_fixing,
)
from tests.q12116.test_oma_bar1m_intraminute_funding import (
    CORRECTION,
    ENTITLEMENT,
    ENTITLEMENT_AT,
    NEXT_ENTITLEMENT,
    NEXT_PAYMENT,
    PAYMENT,
    SCHEMA,
    Actor,
    corrected_funding_inputs,
    endpoint,
    execute,
    market,
    request as funding_request,
)
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_joint_funding_risk import _clock

SEED = 20261354


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("eligible_lots", "amount_count", "last_view", "bill_received_at", "fixing_source_rx"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("fixing_delay", [3, 7])
@pytest.mark.parametrize("pay_offset", [-1, 5, 9])
@pytest.mark.parametrize("cut_offset", [1, 2])
def test_ag354_h1_late_fixing_and_payment_receipt_swap_restore(
    request, feedback: str, fixing_delay: int, pay_offset: int, cut_offset: int
):
    fixing_at = RECEIPT + fixing_delay
    pay_rx = RECEIPT + pay_offset
    last_rx = max(fixing_at, pay_rx)
    cutoff = RECEIPT + cut_offset
    inputs = with_later_fixing(market(payment_received=pay_rx), fixing_at)
    f = inputs.active_maintenance.funding
    assert f.entitlement.event_id == ENTITLEMENT and f.entitlement.economic_at == ENTITLEMENT_AT and f.entitlement.received_at == fixing_at
    assert f.payment.event_id == PAYMENT and f.payment.received_at == pay_rx and f.payment.rate == "0.002"
    prepared = prepare_bar1m_close(funding_request(), inputs, feedback_policy=feedback)
    result, views = execute(inputs, feedback)

    assert [(r["order_id"], _clock(r)) for r in fills(result)] == [
        (ENTRY, (C3, C3, last_rx)), (REDUCTION, (C3, C3, last_rx)),
    ]
    assert [r for r in views if r[0] == RECEIPT + 1] == [[RECEIPT + 1, 0, 200]]
    assert all(r[1] == 0 and r[2] == 200 for r in views if r[0] <= cutoff)
    assert views[-1] == [last_rx, 6, 126]
    funded, = episodes(result)
    assert_cash_custody(result, [funded])
    assert result.metadata[ACTIVE_MAINTENANCE_CONTRACT]["funded_episode_attribution"] == "NATIVE_POSITION_EPISODE"

    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert episodes(warm.result()) == []
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA
    )
    with cold:
        assert episodes(cold.result()) == []
        actor = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert actor.views == views
        assert episodes(cold.result(finalize=True)) == [funded]

    got = {
        "eligible_lots": int(funded["eligible_lots"]),
        "amount_count": int(funded["amount_count"]),
        "last_view": list(views[-1]),
        "bill_received_at": int(funded["settlement"]["received_at"]),
        "fixing_source_rx": int(funded["fixing"]["source_received_at"]),
    }
    exp = {
        "eligible_lots": 10,
        "amount_count": -2,
        "last_view": [last_rx, 6, 126],
        "bill_received_at": last_rx,
        "fixing_source_rx": fixing_at,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["amount_count"] -= 1
    assert _first_diff(bad, exp) == "amount_count"

    _record(
        {
            "round": "AG354",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback,
                "fixing_delay": fixing_delay,
                "pay_offset": pay_offset,
                "cut_offset": cut_offset,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("fix_extra", [0, 5])
@pytest.mark.parametrize("corr_extra", [0, 20])
def test_ag354_h1b_correction_receipt_independent_of_source_fixing(
    request, feedback: str, fix_extra: int, corr_extra: int
):
    from dataclasses import replace

    base_inputs = corrected_funding_inputs()
    base_ent_rx = base_inputs.active_maintenance.funding.entitlement.received_at
    corr0, = base_inputs.active_maintenance.funding.corrections
    base_corr_rx = corr0.received_at
    inputs = with_later_fixing(base_inputs, base_ent_rx + fix_extra)
    active = inputs.active_maintenance
    c_new = replace(corr0, received_at=base_corr_rx + corr_extra)
    inputs = replace(inputs, active_maintenance=replace(active, funding=replace(active.funding, corrections=(c_new,))))
    assert inputs.active_maintenance.funding.entitlement.received_at == base_ent_rx + fix_extra
    assert inputs.active_maintenance.funding.corrections[0].received_at == base_corr_rx + corr_extra

    target = funding_request()
    prepared = prepare_bar1m_close(target, inputs, feedback_policy=feedback)
    result = endpoint().simulate(
        financial_request=target, market_inputs=inputs, strategy=Actor(), feedback_policy=feedback
    )
    rows = episodes(result)
    orig, _, rev = rows
    assert_cash_custody(result, rows)

    cutoff = C4 + 26
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        actor = Actor()
        warm.drain(actor)
        assert episodes(warm.result()) == [orig]
        ckpt = warm.checkpoint(caller_schema=SCHEMA, caller_state=actor.state())
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, caller = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA
    )
    with cold:
        assert episodes(cold.result()) == [orig]
        cold.append(END, expected_generation=0)
        cold.drain(Actor(json.loads(caller)))
        assert episodes(cold.result(finalize=True)) == rows

    got = {
        "orig_fix_rx": int(orig["fixing"]["source_received_at"]),
        "rev_fix_rx": int(rev["fixing"]["source_received_at"]),
        "rev_corr_src_rx": int(rev["settlement"]["source_received_at"]),
        "rev_booked_rx": int(rev["settlement"]["received_at"]),
    }
    exp = {
        "orig_fix_rx": int(base_ent_rx + fix_extra),
        "rev_fix_rx": int(base_ent_rx + fix_extra),
        "rev_corr_src_rx": int(base_corr_rx + corr_extra),
        "rev_booked_rx": int(base_corr_rx + corr_extra),
    }
    assert got == exp

    bad = deepcopy(got)
    bad["rev_booked_rx"] += 1
    assert bad != exp

    _record(
        {
            "round": "AG354",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "fix_extra": fix_extra, "corr_extra": corr_extra},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("entry_after_entitlement", [False, True])
def test_ag354_h2_reg_same_seal_funding_episode(request, feedback: str, entry_after_entitlement: bool):
    result, _ = execute(market(entry_after_entitlement=entry_after_entitlement), feedback)
    funded, = episodes(result)
    assert (funded["eligible_lots"], funded["amount_count"]) == ((0, 0) if entry_after_entitlement else (10, -2))
    assert funded["opening_operation_id"] == (None if entry_after_entitlement else opening_operation(result, ENTRY))
    assert_cash_custody(result, [funded])
    _record(
        {
            "round": "AG354",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "entry_after_entitlement": entry_after_entitlement},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag354_h3_signed_correction_held_until_receipt(request, feedback: str):
    inputs = corrected_funding_inputs()
    target = funding_request()
    result = endpoint().simulate(
        financial_request=target, market_inputs=inputs, strategy=Actor(), feedback_policy=feedback
    )
    rows = episodes(result)
    assert [(r["payment_event_id"], r["revision"], r["eligible_lots"], r["amount_count"]) for r in rows] == [
        (PAYMENT, 0, 10, -2), (NEXT_PAYMENT, 0, 6, -6), (PAYMENT, 1, 10, -2),
    ]
    assert rows[2]["settlement"]["source_event_id"] == CORRECTION
    _record(
        {
            "round": "AG354",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )
