"""Shared funding fixes before a partial fill. Restore must preserve the stream journal."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.alpha_portfolio.netted_risk_attribution import _audit
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_shared_owned_orders import fills, wallets


def _build_contention(side, *, reverse_splits=False, follow_at=13, follow_size=3, horizon=60):
    cmds = [
        _command(10, 1, 0, -side, 5, 102, reduce_only=True),
        cancel(20, 10, 7),
    ]
    owners = [(10, "a"), (20, "a")]
    quotes = [_quote(1, 6, -side, 2, 102)]
    if horizon >= 20:
        cmds.append(_command(30, follow_at, 0, -side, follow_size, 104, reduce_only=True))
        owners.append((30, "a"))
        quotes.append(_quote(2, 20, -side, 5, 104))

    fee = (OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=3),)
    req = gross(tuple(cmds), tuple(quotes), opening_lots=10 * side, horizon=horizon, fees=fee)
    book = req.financial.order_bundle
    inst, = book.instruments
    book = replace(book, instruments=(replace(inst, upper_price_ticks=200),))

    # The fixing precedes the execution at t6. Payment and cancellation arrive together at t12.
    events = [_event(501, 6, "funding_entitlement", (0, 0, 999), reference="100")]
    if horizon >= 9:
        events.append(_event(502, 9, "funding_payment", (501,), rate="0.01", received=12, causes=(501,)))
    carry = CarryBundle(tuple(events))

    full_req = FinancialExecutionRequestV1(financial=replace(req.financial, order_bundle=book, carry_bundle=carry))
    splits = ((0, 0, "a", 6 * side), (0, 0, "b", 4 * side))
    if reverse_splits:
        splits = splits[::-1]
    return SharedNettingV1.from_orders(
        financial_request=full_req,
        command_owners=tuple(owners),
        opening_splits=splits,
        reduction_policy="received_release_v1",
    )


def _journal(plan, out):
    _, pages, clock = _audit(out.physical, plan.financial_request)
    sections = ("account.operations", "account.fees", "account.cash_postings",
                "account.position_postings", "carry.funding_payments", "account.terminal_balances")
    return {key: list(pages.rows(key)) for key in sections}, list(clock.events())


def _linked_operation(row, events):
    # One-shot replay has no Decision after each feedback. Resolve generated
    # IDs in their own clock before comparing, preserving the actual order ID.
    result = dict(row)
    cause = result.pop("causation_id")
    if cause is not None:
        event, = [e for e in events if e["event_id"] == cause]
        for key in ("economic_at", "available_at"):
            assert event[key] == row[key]
        result["cause"] = tuple(event[k] for k in (
            "actor", "phase", "role", "economic_at", "available_at", "received_at", "at_ns", "microstep",
        ))
        if result["correlation_id"] == cause:
            result["correlation_id"] = "same_as_cause"
    return result


@pytest.mark.parametrize("side", [1, -1])
def test_partial_and_funding_fixing_before_joint_receipt(side):
    plan = _build_contention(side)
    out = plan.simulate()
    reverse = _build_contention(side, reverse_splits=True)
    other = reverse.simulate()
    assert plan.identity == reverse.identity
    assert _journal(plan, out) == _journal(reverse, other)
    assert out.receipts == other.receipts and out.funding == other.funding
    assert [r.signed_lots for r in fills(out)] == [-2 * side, -3 * side]
    assert [r.physical_realized_count for r in fills(out)] == [4 * side, 12 * side]
    assert [dict(f.payment.amount_counts) for f in out.funding] == [{"a": -6 * side, "b": -4 * side}]
    journal, events = _journal(plan, out)
    assert [e["phase"] for e in events if e["at_ns"] == 6 and e["phase"] in (
        "Execution", "FundingBoundary",
    )] == ["FundingBoundary", "Execution"]
    assert [(r["currency"], r["count"]) for r in journal["account.fees"]] == [(1, 3), (1, 3)]
    assert wallets(out) == {(0, 1): (20_000 + 16 * side - 6 - 10 * side, 0)}
    assert out.received_lots(60) == {(0, 0, "net", "a"): side, (0, 0, "net", "b"): 4 * side}
    with pytest.raises(OutcomeInvalid, match="insufficient received"):
        _build_contention(side, follow_at=12).simulate()


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("cutoff", [11, 12, 13])
def test_stream_preserves_every_raw_operation_across_joint_receipt(side, cutoff):
    plan = _build_contention(side, follow_at=14)
    prefix = _build_contention(side, follow_at=14, horizon=cutoff)
    schema = "p0.shared.joint-receipt.v1"
    with NativeFinancialStreamSessionV2(plan.financial_request) as session:
        _advance(session)
        warm = plan.reconcile(session.result(finalize=True), expected_plan_identity=plan.identity)
    with NativeFinancialStreamSessionV2(prefix.financial_request) as session:
        _advance(session)
        packet = session.checkpoint(caller_schema=schema, caller_state=plan.identity.encode())
    restored, saved = NativeFinancialStreamSessionV2.restore(
        prefix.financial_request, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema,
    )
    with restored:
        restored.append(plan.financial_request, expected_generation=0)
        _advance(restored)
        cold = plan.reconcile(restored.result(finalize=True), expected_plan_identity=saved.decode())
    single = plan.simulate()
    assert cold.receipts == warm.receipts == single.receipts
    assert cold.funding == warm.funding == single.funding
    assert _journal(plan, cold) == _journal(plan, warm)
    stream, clock = _journal(plan, cold)
    batch, one_clock = _journal(plan, single)
    assert [_linked_operation(r, clock) for r in stream.pop("account.operations")] == [
        _linked_operation(r, one_clock) for r in batch.pop("account.operations")
    ]
    assert stream == batch
