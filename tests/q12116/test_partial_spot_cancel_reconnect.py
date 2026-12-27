"""A pending spot cancel must retain quote for the entire unfilled remainder."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state


@pytest.mark.parametrize("cut", [2, 5, 6, 7, 8, 10])
@pytest.mark.parametrize("feedback", [0, 4])
def test_partial_spot_before_cancel(cut, feedback):
    events = [
        book_event(1, 1, levels=((1, 99, 10), (-1, 100, 2))),
        book_event(2, 5, levels=((1, 102, 10), (-1, 103, 5)), previous=1),
    ]
    raw = request(
        events,
        [place(10, 2, lots=5, price=100), place(90, 6, action="cancel", order_id=10)],
        feedback_latency=feedback,
    )
    b = raw.order_bundle
    raw = replace(
        raw, order_bundle=replace(b, profile=replace(b.profile, cancel_latency_ns=2))
    )
    full = _audited(raw, 100)
    prefix = _audited(raw, cut)
    schema = "ag147.prefix.v1"
    with NativeFinancialStreamSessionV2(full) as s:
        expected = _advance(s)
        direct = s.result(finalize=True)

    def resume(s):
        s.append(full, expected_generation=0)
        assert before + _advance(s) == expected
        return s.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as s:
        before = _advance(s)
        snap = s.result()
        assert _order_state(snap, 10)[:2] == (2, 3 if cut < 8 else 0)
        assert balances(snap)[0, 0][:2] == ((19500, 300) if cut < 8 else (19800, 0))
        assert balances(snap)[0, 1][:2] == (2, 0)
        packet = s.checkpoint(caller_schema=schema, caller_state=b"spot")
        warm = resume(s)
    detached, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    with detached:
        assert caller == b"spot"
        cold = resume(detached)
    assert reports(cold) == reports(warm) == reports(direct)
    for x in (direct, warm, cold):
        assert fills(x) == [(10, 100, 2)]
        assert balances(x)[0, 0][:2] == (19800, 0)
        assert balances(x)[0, 1][:2] == (2, 0)
        assert _order_state(x, 10) == (2, 0, "Terminal", "None")
