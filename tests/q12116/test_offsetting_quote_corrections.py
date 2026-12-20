"""Equal total fees on one wallet can hide a fee posted to the wrong order."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio.order_feedback import received_order_reports
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from .test_shared_spot_correction_batch import PERMS, scenario, verify_book


def _shift(leg, shift):
    (member,) = leg.members
    operation = member.operation
    (charge,) = operation.replacement.fees
    currency, amount, reason = charge
    # The buy and first sale use the same quote wallet. Charge them
    # opposite adjustments. Leave the independent second market untouched.
    amount += {1200: shift, 1201: -shift, 1202: 0}[operation.operation_id]
    fees = ((currency, amount, reason),) if amount else ()
    revised = replace(operation.replacement, fees=fees)
    return replace(
        leg,
        members=(replace(member, operation=replace(operation, replacement=revised)),),
    )


def _assert_deltas(seen, shift, late, now):
    for oid, currency, delta, qty, held in (
        (10, 0, -1 + shift, 9, 0),
        (11, 0, -1 - shift, 1, 3),
        (12, 2, -1, 1, 2),
    ):
        reports = seen[oid]
        changes = [r for r in reports if r.kind == "Corrected"]
        assert len(changes) == int(now >= 29)
        if changes:
            (row,) = changes
            assert row.received_at == 29
            assert row.fees == (((currency, delta),) if delta else ()), oid
            known = now >= 32 or late != oid
            assert (row.filled, row.working) == ((qty, held) if known else (None, None))


@pytest.mark.parametrize("perm", PERMS)
@pytest.mark.parametrize("shift", [-2, -1, 1, 2])
@pytest.mark.parametrize("late", [10, 11])
def test_net_zero_adjustment_preserves_order_fee_identity(perm, shift, late):
    data = scenario(perm=perm, retry=True, late=late)
    book = data.order_bundle
    *original, batch, retry = book.recorded_reports
    legs = tuple(_shift(leg, shift) for leg in batch.legs)
    reports = (*original, replace(batch, legs=legs), replace(retry, legs=legs))
    root = FinancialExecutionRequestV1(
        financial=replace(data, order_bundle=replace(book, recorded_reports=reports))
    )
    owner = NativeFinancialStreamSessionV2(root, execution_source="recorded_reports")
    cuts = [28, 29, 31]
    visible = []
    checked_swap = False
    try:
        while (view := owner.advance_orders()) is not None:
            now = view.received_at
            if now >= 28:
                seen = received_order_reports(view, (10, 11, 12), include_fees=True)
                _assert_deltas(seen, shift, late, now)
                if now == 29:
                    visible.append(seen)
                if now == 32 and not checked_swap:
                    # Swapping the two adjustments would preserve both wallet
                    # totals and NAV. The independent per-order oracle must fail.
                    wrong = dict(seen)
                    for dst, src in ((10, 11), (11, 10)):
                        (peer,) = [r for r in seen[src] if r.kind == "Corrected"]
                        wrong[dst] = [
                            replace(r, fees=peer.fees) if r.kind == "Corrected" else r
                            for r in seen[dst]
                        ]
                    with pytest.raises(AssertionError, match="10"):
                        _assert_deltas(wrong, shift, late, now)
                    checked_swap = True
            owner.submit_orders(())
            if cuts and now == cuts[0]:
                cuts.pop(0)
                packet = owner.checkpoint(
                    caller_schema="fees.v1", caller_state=bytes([now])
                )
                owner.close()
                owner, caller = NativeFinancialStreamSessionV2.restore(
                    root,
                    packet,
                    execution_source="recorded_reports",
                    caller_schema="fees.v1",
                    expected_sha256=sha256(packet).hexdigest(),
                )
                assert caller == bytes([now])
        result = owner.result(finalize=True)
    finally:
        owner.close()
    assert not cuts and checked_swap
    assert len(visible) == 4 and all(rows == visible[0] for rows in visible)
    verify_book(result, 9, 1, 1, 1)
