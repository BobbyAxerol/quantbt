"""Delayed first fixing versus a second seal containing a payment and a correction."""

import json

import pytest

from . import test_oma_bar1m_funding_episode_custody as m
from .test_oma_bar1m_intraminute_funding import ENTITLEMENT_AT

REVISION_RX = m.C4 + 40


def check_final(result, views, first):
    last = max(first, REVISION_RX)
    assert all([qty, cash] == [0, 200] for at, qty, cash in views if at < first)
    assert views[-1] == [last, 6, 118]
    if first < last:
        assert [v for v in views if v[0] < last][-1] == [first, 6, 126]
    assert [
        (f["order_id"], f["fill_delta_lots"], f["fill_price_ticks"], m._clock(f))
        for f in m.fills(result)
    ] == [
        (m.ENTRY, 10, 100, (m.C3, m.C3, first)),
        (m.REDUCTION, 4, 82, (m.C3, m.C3, first)),
    ]
    rows = m.episodes(result)
    assert [
        (
            e["payment_event_id"],
            e["revision"],
            e["eligible_lots"],
            e["amount_count"],
            e["settlement"]["source_event_id"],
            e["settlement"]["booked_at"],
            e["settlement"]["received_at"],
        )
        for e in rows
    ] == [
        (m.PAYMENT, 0, 10, -2, m.PAYMENT, m.C3, first),
        (m.NEXT_PAYMENT, 0, 6, -6, m.NEXT_PAYMENT, m.C4, last),
        (m.PAYMENT, 1, 10, -2, m.CORRECTION, m.C4, last),
    ]
    assert rows[0]["fixing"] == rows[2]["fixing"]
    assert rows[0]["fixing"]["source_received_at"] == first
    assert len({r["cash_operation_id"] for r in rows}) == 3
    m.assert_cash_custody(result, rows)
    assert [
        r["after_count"]
        for r in m._rows(result, "account.cash_postings")
        if r["operation_id"] in {row["cash_operation_id"] for row in rows}
    ] == [198, 120, 118]


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_first_fixing_crosses_next_seal_revision_receipt(feedback, offset):
    first = REVISION_RX + offset
    inputs = m.with_later_fixing(m.corrected_funding_inputs(), first)
    funding = inputs.active_maintenance.funding
    assert (funding.entitlement.event_id, funding.entitlement.economic_at) == (
        m.ENTITLEMENT,
        ENTITLEMENT_AT,
    )
    assert funding.corrections[0].received_at == REVISION_RX
    prepared = m.prepare_bar1m_close(m.request(), inputs, feedback_policy=feedback)
    target = max(first, REVISION_RX)
    cutoff = target - 1
    actor = m.Actor()
    with m.Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        partial = m.episodes(warm.result())
        assert [(e["payment_event_id"], e["revision"]) for e in partial] == (
            [(m.PAYMENT, 0)] if first <= cutoff else []
        )
        assert actor.views[-1][1:] == ([6, 126] if first <= cutoff else [0, 200])
        if offset:
            checkpoint = warm.checkpoint(
                caller_schema=m.SCHEMA, caller_state=actor.state()
            )
        warm.append(m.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        check_final(result, actor.views, first)
        expected = m.episodes(result)
    if not offset:
        return
    packet = m.Bar1MCloseCheckpointV1.from_manifest(
        checkpoint.manifest(), checkpoint.packet
    )
    cold, caller = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=m.SCHEMA
    )
    with cold:
        assert m.episodes(cold.result()) == partial
        other = m.Actor(json.loads(caller))
        cold.append(m.END, expected_generation=0)
        cold.drain(other)
        restored = cold.result(finalize=True)
        check_final(restored, other.views, first)
        assert other.views == actor.views
        assert m.episodes(restored) == expected
