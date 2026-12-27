"""Delayed book receipt must not expose fills as changes to source depth."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run


def inputs(first, second, horizon):
    events = (book_event(1, 1, levels=((-1, 100, 5),), received=first),
              book_event(2, 7, levels=((-1, 102, 3),), received=second, previous=1))
    cmds = (place(10, 2, lots=2, tif="ioc"), place(20, 8, lots=3, tif="fok"))
    raw = request([e for e in events if e.available_at <= horizon],
                  [c for c in cmds if c.available_at <= horizon],
                  decisions=range(1, horizon + 1), feedback_latency=3)
    return replace(raw, as_of=horizon, carry_bundle=CarryBundle(()))


def expect(t, first, second):
    if second < first:
        # Sequence 2 requires its predecessor. No recovery without a new epoch.
        return [], []
    if t >= second:
        return [100, 0, 7, 102, 3, 7], [False, True]
    if t >= first:
        return [100, 5, 1], [True]
    return [], []


def drain(owner):
    rows = []
    while (view := owner.advance_orders()) is not None:
        rows.append((view.received_at, (view.known_liquidity_values.tolist(), view.known_liquidity_valid.tolist())))
        owner.submit_orders(())
    return rows


@pytest.mark.parametrize("first, second", [(4, 9), (5, 11), (6, 12), (10, 10), (12, 9)])
@pytest.mark.parametrize("cut", [3, 4, 5, 6, 8, 9, 10, 11, 12])
def test_source_depth_at_every_cut(first, second, cut):
    rows = []

    class Reader:
        def on_order_event(self, context):
            rows.append((context.received_at, (context.observations.known_liquidity_values.tolist(), context.observations.known_liquidity_valid.tolist())))

    whole = inputs(first, second, 15)
    result = run(whole, Reader())
    assert fills(result) == [(10, 100, 2), (20, 102, 3)]
    assert result.nav == 19994
    assert {t for t, _ in rows} == set(range(1, 16))
    assert rows == [(t, expect(t, first, second)) for t, _ in rows]
    root = FinancialExecutionRequestV1(financial=audited(inputs(first, second, cut)))
    schema = "p0.depth.restore.v1"
    with NativeFinancialStreamSessionV2(root) as owner:
        seen = drain(owner)
        checkpoint = owner.checkpoint(caller_schema=schema, caller_state=b"depth")
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema)
    with restored:
        assert caller == b"depth"
        restored.append(FinancialExecutionRequestV1(financial=audited(whole)), expected_generation=0)
        seen.extend(drain(restored))
        assert seen == rows
        final = restored.result(finalize=True)
        assert fills(final) == fills(result)
        assert final.nav == result.nav
